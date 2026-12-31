"""Offline unit tests for coding_agent.llm."""

from __future__ import annotations

import gzip
import itertools
import json
import logging
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from coding_agent.config import Settings
from coding_agent.errors import APIError, LLMTimeoutError, RateLimitError
from coding_agent.llm import (
    LLMClient,
    _GeminiLLMClient,
    build_llm_client,
    quiet_http_client_loggers,
)
from coding_agent.models import LLMResponse, Message, ToolRequest, ToolSchema
from tests.fakes import FakeLLM

_API_KEY = "test-secret-api-key-12345"
_BASE_URL = "https://example.test/v1beta/openai/"
_SYSTEM = "You are a concise Python coding assistant."
_USER_PROMPT = "Write a function that adds two numbers."
_SENTINEL = "reply-body-sentinel"

# mypy checks that the fake still satisfies the protocol (requirement 2).
_FAKE_IS_A_CLIENT: LLMClient = FakeLLM([])


def _settings(**overrides: Any) -> Settings:
    """Build test Settings with predictable defaults."""
    data: dict[str, Any] = {
        "llm_api_key": _API_KEY,
        "llm_base_url": _BASE_URL,
        "model_name": "gemini-3.5-flash-lite",
        "llm_timeout_seconds": 5.0,
        "llm_max_retries": 2,
    }
    data.update(overrides)
    return Settings(**data)


def _json_response(payload: dict[str, Any], status: int = 200) -> httpx.Response:
    return httpx.Response(
        status_code=status,
        headers={"content-type": "application/json"},
        content=json.dumps(payload).encode("utf-8"),
    )


def _tool_schema() -> ToolSchema:
    return ToolSchema(
        name="read_file",
        description="Read a file.",
        parameters={"type": "object", "properties": {"path": {"type": "string"}}},
    )


def test_text_reply_and_usage_present() -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return _json_response(
            {
                "choices": [{"message": {"content": "def add(a, b): return a + b"}}],
                "usage": {"prompt_tokens": 42, "completion_tokens": 11},
            }
        )

    client = build_llm_client(
        _settings(), http_client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    resp = client.send([Message(role="user", content=_USER_PROMPT)], [], _SYSTEM)

    assert resp.text == "def add(a, b): return a + b"
    assert resp.tool_requests == ()
    assert resp.prompt_tokens == 42
    assert resp.completion_tokens == 11

    assert len(captured) == 1
    req = captured[0]
    assert str(req.url) == "https://example.test/v1beta/openai/chat/completions"
    body = json.loads(req.content.decode("utf-8"))
    assert body["messages"][0] == {"role": "system", "content": _SYSTEM}
    assert body["messages"][1] == {"role": "user", "content": _USER_PROMPT}
    assert "tools" not in body


def test_tool_reply_and_multiple_calls() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return _json_response(
            {
                "choices": [
                    {
                        "message": {
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call-1",
                                    "type": "function",
                                    "function": {"name": "list_files", "arguments": "{}"},
                                    "extra_content": {"google": {"thought_signature": "sig-1"}},
                                },
                                {
                                    "id": "call-2",
                                    "type": "function",
                                    "function": {
                                        "name": "read_file",
                                        "arguments": json.dumps({"path": "a.py"}),
                                    },
                                },
                            ],
                        }
                    }
                ]
            }
        )

    client = build_llm_client(
        _settings(), http_client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    resp = client.send([Message(role="user", content=_USER_PROMPT)], [_tool_schema()], _SYSTEM)

    assert resp.text == ""
    assert len(resp.tool_requests) == 2
    assert resp.tool_requests[0] == ToolRequest(
        id="call-1", name="list_files", arguments={}, thought_signature="sig-1"
    )
    assert resp.tool_requests[1] == ToolRequest(
        id="call-2", name="read_file", arguments={"path": "a.py"}, thought_signature=None
    )
    assert resp.prompt_tokens is None
    assert resp.completion_tokens is None


def test_two_turns_replays_thought_signature_unchanged() -> None:
    captured_bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_bodies.append(json.loads(request.content.decode("utf-8")))
        if len(captured_bodies) == 1:
            return _json_response(
                {
                    "choices": [
                        {
                            "message": {
                                "content": "",
                                "tool_calls": [
                                    {
                                        "id": "c1",
                                        "type": "function",
                                        "function": {
                                            "name": "read_file",
                                            "arguments": '{"path": "x.py"}',
                                        },
                                        "extra_content": {
                                            "google": {"thought_signature": "sig-abc+/="}
                                        },
                                    }
                                ],
                            }
                        }
                    ]
                }
            )
        return _json_response({"choices": [{"message": {"content": "done"}}]})

    client = build_llm_client(
        _settings(), http_client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    first = client.send([Message(role="user", content=_USER_PROMPT)], [_tool_schema()], _SYSTEM)
    history = [
        Message(role="user", content=_USER_PROMPT),
        Message(role="assistant", content=first.text, tool_requests=first.tool_requests),
        Message(role="tool", content="print(1)", tool_call_id="c1"),
    ]
    second = client.send(history, [_tool_schema()], _SYSTEM)

    assert second.text == "done"
    replayed = captured_bodies[1]["messages"][2]["tool_calls"][0]
    assert replayed["extra_content"] == {"google": {"thought_signature": "sig-abc+/="}}


@pytest.mark.parametrize(
    "usage",
    [
        None,
        "invalid",
        {"prompt_tokens": -1, "completion_tokens": 5},
        {"prompt_tokens": True, "completion_tokens": 1.5},
    ],
)
def test_usage_absent_or_invalid_gives_none(usage: Any) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        payload: dict[str, Any] = {"choices": [{"message": {"content": "ok"}}]}
        if usage is not None:
            payload["usage"] = usage
        return _json_response(payload)

    client = build_llm_client(
        _settings(), http_client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    resp = client.send([Message(role="user", content=_USER_PROMPT)], [], _SYSTEM)
    assert resp.text == "ok"
    assert resp.prompt_tokens is None
    if isinstance(usage, dict) and usage.get("completion_tokens") == 5:
        assert resp.completion_tokens == 5
    else:
        assert resp.completion_tokens is None


@pytest.mark.parametrize("status", [401, 403, 400, 404])
def test_non_retryable_statuses_raise_api_error_without_retry(status: int) -> None:
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(status_code=status, content=b"error body")

    sleeps: list[float] = []
    client = build_llm_client(
        _settings(),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        sleep=sleeps.append,
    )
    with pytest.raises(APIError):
        client.send([Message(role="user", content=_USER_PROMPT)], [], _SYSTEM)
    assert calls == 1
    assert sleeps == []


def test_429_retries_twice_then_raises_rate_limit_error() -> None:
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(status_code=429, headers={"retry-after": "25"}, content=b"slow down")

    sleeps: list[float] = []
    client = build_llm_client(
        _settings(llm_max_retries=2),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        sleep=sleeps.append,
    )
    with pytest.raises(RateLimitError):
        client.send([Message(role="user", content=_USER_PROMPT)], [], _SYSTEM)
    assert calls == 3
    assert sleeps == [10.0, 10.0]


def test_5xx_retries_and_succeeds() -> None:
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(status_code=503, content=b"unavailable")
        return _json_response({"choices": [{"message": {"content": "recovered"}}]})

    sleeps: list[float] = []
    client = build_llm_client(
        _settings(llm_max_retries=2),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        sleep=sleeps.append,
    )
    resp = client.send([Message(role="user", content=_USER_PROMPT)], [], _SYSTEM)
    assert resp.text == "recovered"
    assert calls == 2
    assert sleeps == [1.0]


def test_timeout_retries_and_does_not_chain_httpx_exception(
    caplog: pytest.LogCaptureFixture,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout(f"timeout for {_API_KEY}", request=request)

    sleeps: list[float] = []
    client = build_llm_client(
        _settings(llm_max_retries=1),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        sleep=sleeps.append,
    )
    with caplog.at_level(logging.DEBUG):
        with pytest.raises(LLMTimeoutError) as exc_info:
            client.send([Message(role="user", content=_USER_PROMPT)], [], _SYSTEM)

    assert exc_info.value.__cause__ is None
    assert exc_info.value.__context__ is None
    assert _API_KEY not in caplog.text
    assert _USER_PROMPT not in caplog.text
    assert sleeps == [1.0]


def test_oversized_and_malformed_and_duplicate_ids_raise_api_error() -> None:
    # Oversized
    def oversized(_request: httpx.Request) -> httpx.Response:
        return _json_response({"choices": [{"message": {"content": "x" * 100}}]})

    small_client = _GeminiLLMClient(
        _settings(),
        http_client=httpx.Client(transport=httpx.MockTransport(oversized)),
        max_response_bytes=50,
    )
    with pytest.raises(APIError, match="maximum allowed size"):
        small_client.send([Message(role="user", content=_USER_PROMPT)], [], _SYSTEM)

    # Malformed
    def malformed(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=200, content=b"{not json")

    client = build_llm_client(
        _settings(), http_client=httpx.Client(transport=httpx.MockTransport(malformed))
    )
    with pytest.raises(APIError):
        client.send([Message(role="user", content=_USER_PROMPT)], [], _SYSTEM)

    # Duplicate IDs
    def dup(_request: httpx.Request) -> httpx.Response:
        return _json_response(
            {
                "choices": [
                    {
                        "message": {
                            "tool_calls": [
                                {
                                    "id": "dup",
                                    "function": {"name": "list_files", "arguments": "{}"},
                                },
                                {
                                    "id": "dup",
                                    "function": {"name": "list_files", "arguments": "{}"},
                                },
                            ]
                        }
                    }
                ]
            }
        )

    dup_client = build_llm_client(
        _settings(), http_client=httpx.Client(transport=httpx.MockTransport(dup))
    )
    with pytest.raises(APIError):
        dup_client.send([Message(role="user", content=_USER_PROMPT)], [], _SYSTEM)


def test_invalid_arguments_kept_as_raw_string_and_lone_surrogate_replaced() -> None:
    captured: list[bytes] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request.content)
        return _json_response(
            {
                "choices": [
                    {
                        "message": {
                            "tool_calls": [
                                {
                                    "id": "bad-args",
                                    "function": {"name": "write_file", "arguments": "{bad"},
                                }
                            ]
                        }
                    }
                ]
            }
        )

    client = build_llm_client(
        _settings(), http_client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    resp = client.send([Message(role="user", content="hi \ud800")], [], _SYSTEM)
    assert resp.tool_requests[0].arguments == "{bad"
    assert b"hi ?" in captured[0]


def test_quiet_http_client_loggers() -> None:
    quiet_http_client_loggers()
    assert logging.getLogger("httpx").level == logging.WARNING
    assert logging.getLogger("httpcore").level == logging.WARNING


def _client(
    handler: Callable[[httpx.Request], httpx.Response],
    sleeps: list[float] | None = None,
    **overrides: Any,
) -> LLMClient:
    """Build a client over a mock transport that records sleeps instead of sleeping."""
    record = sleeps if sleeps is not None else []
    return build_llm_client(
        _settings(**overrides),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        sleep=record.append,
    )


def _send(client: LLMClient) -> LLMResponse:
    return client.send([Message(role="user", content=_USER_PROMPT)], [], _SYSTEM)


def _call(call_id: str, name: str, arguments: str) -> dict[str, Any]:
    return {"id": call_id, "type": "function", "function": {"name": name, "arguments": arguments}}


def _assert_no_leak(error: BaseException, log_text: str) -> None:
    assert error.__cause__ is None
    assert error.__context__ is None
    for secret in (_API_KEY, "example.test", _USER_PROMPT, _SENTINEL):
        assert secret not in str(error)
        assert secret not in log_text


def test_request_carries_model_tools_and_headers() -> None:
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return _json_response({"choices": [{"message": {"content": "ok"}}]})

    _client(handler, llm_timeout_seconds=7.0).send(
        [Message(role="user", content=_USER_PROMPT)], [_tool_schema()], _SYSTEM
    )

    request = captured[0]
    body = json.loads(request.content)
    assert body["model"] == "gemini-3.5-flash-lite"
    assert body["tools"] == [
        {
            "type": "function",
            "function": {
                "name": "read_file",
                "description": "Read a file.",
                "parameters": {"type": "object", "properties": {"path": {"type": "string"}}},
            },
        }
    ]
    assert request.method == "POST"
    assert request.headers["authorization"] == f"Bearer {_API_KEY}"
    assert request.headers["accept-encoding"] == "identity"
    assert request.extensions["timeout"]["read"] == 7.0


def test_history_is_replayed_in_full_over_three_turns() -> None:
    bodies: list[dict[str, Any]] = []
    signed = _call("c1", "read_file", '{"path": "x.py"}')
    signed["extra_content"] = {"google": {"thought_signature": "sig-abc+/="}}
    unsigned = _call("c2", "list_files", "{}")
    replies: list[dict[str, Any]] = [
        {"content": None, "tool_calls": [signed, unsigned]},
        {"content": None, "tool_calls": [_call("c3", "run_tests", "{}")]},
        {"content": "done"},
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        return _json_response({"choices": [{"message": replies[len(bodies) - 1]}]})

    client = _client(handler)
    history = [Message(role="user", content=_USER_PROMPT)]
    for results in ([("c1", "print(1)"), ("c2", "x.py")], [("c3", "1 passed")]):
        reply = client.send(history, [_tool_schema()], _SYSTEM)
        history.append(
            Message(role="assistant", content=reply.text, tool_requests=reply.tool_requests)
        )
        history += [Message(role="tool", content=text, tool_call_id=i) for i, text in results]
    client.send(history, [_tool_schema()], _SYSTEM)

    first_turn = [
        {"role": "assistant", "content": "", "tool_calls": [signed, unsigned]},
        {"role": "tool", "tool_call_id": "c1", "content": "print(1)"},
        {"role": "tool", "tool_call_id": "c2", "content": "x.py"},
    ]
    assert bodies[1]["messages"][2:] == first_turn
    assert bodies[2]["messages"][2:5] == first_turn
    assert bodies[2]["messages"][-1] == {
        "role": "tool",
        "tool_call_id": "c3",
        "content": "1 passed",
    }


@pytest.mark.parametrize(
    ("status", "content", "error_type"),
    [
        (400, _SENTINEL.encode(), APIError),
        (401, _SENTINEL.encode(), APIError),
        (429, _SENTINEL.encode(), RateLimitError),
        (500, _SENTINEL.encode(), APIError),
        (200, f"{{not json {_SENTINEL}".encode(), APIError),
    ],
)
def test_errors_and_logs_hold_no_secrets(
    status: int,
    content: bytes,
    error_type: type[Exception],
    caplog: pytest.LogCaptureFixture,
) -> None:
    client = _client(lambda _request: httpx.Response(status, content=content))
    with caplog.at_level(logging.DEBUG, logger="coding_agent"):
        with pytest.raises(error_type) as exc_info:
            _send(client)
    _assert_no_leak(exc_info.value, caplog.text)


def test_network_error_is_not_retried_and_leaks_nothing(
    caplog: pytest.LogCaptureFixture,
) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ConnectError(f"{_API_KEY} {_BASE_URL} {_SENTINEL}", request=request)

    sleeps: list[float] = []
    with caplog.at_level(logging.DEBUG, logger="coding_agent"):
        with pytest.raises(APIError, match="network error") as exc_info:
            _send(_client(handler, sleeps))
    assert calls == 1
    assert sleeps == []
    _assert_no_leak(exc_info.value, caplog.text)


def test_redirect_is_not_followed() -> None:
    urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        urls.append(str(request.url))
        return httpx.Response(307, headers={"location": "https://other.test/x"})

    # The injected client would follow redirects on its own; send() must override that.
    client = build_llm_client(
        _settings(),
        http_client=httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True),
    )
    with pytest.raises(APIError, match="HTTP 307"):
        _send(client)
    assert len(urls) == 1


def test_5xx_every_time_exhausts_retries_with_backoff() -> None:
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(500)

    sleeps: list[float] = []
    with pytest.raises(APIError, match="HTTP 500"):
        _send(_client(handler, sleeps))
    assert calls == 3
    assert sleeps == [1.0, 2.0]


def test_short_retry_after_is_honored() -> None:
    sleeps: list[float] = []
    client = _client(lambda _r: httpx.Response(429, headers={"retry-after": "3"}), sleeps)
    with pytest.raises(RateLimitError):
        _send(client)
    assert sleeps == [3.0, 3.0]


@pytest.mark.parametrize("content", ["  ", None])
def test_empty_reply_is_refused(content: str | None) -> None:
    client = _client(lambda _r: _json_response({"choices": [{"message": {"content": content}}]}))
    with pytest.raises(APIError, match="Empty"):
        _send(client)


def test_compressed_reply_is_refused() -> None:
    packed = gzip.compress(json.dumps({"choices": [{"message": {"content": "ok"}}]}).encode())
    client = _client(
        lambda _r: httpx.Response(200, headers={"content-encoding": "gzip"}, content=packed)
    )
    with pytest.raises(APIError, match="unsupported encoding"):
        _send(client)


def test_slow_body_hits_the_deadline(monkeypatch: pytest.MonkeyPatch) -> None:
    ticks = itertools.count(step=100.0)
    monkeypatch.setattr("coding_agent.llm.time.monotonic", lambda: next(ticks))
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return _json_response({"choices": [{"message": {"content": "ok"}}]})

    with pytest.raises(LLMTimeoutError, match="reading response"):
        _send(_client(handler))
    assert calls == 3


@pytest.mark.parametrize(
    "arguments",
    [
        "[1]",
        '{"a": NaN}',
        '{"a": 1e400}',
        '{"a": ' + "[" * 32 + "]" * 32 + "}",
        '{"a": "' + "x" * 65_536 + '"}',
    ],
    ids=["not-object", "nan", "overflow", "too-deep", "too-large"],
)
def test_unsafe_arguments_stay_a_raw_string(arguments: str) -> None:
    reply = {"content": None, "tool_calls": [_call("c1", "write_file", arguments)]}
    client = _client(lambda _r: _json_response({"choices": [{"message": reply}]}))
    assert _send(client).tool_requests[0].arguments == arguments
