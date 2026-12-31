"""Unit tests for Agent loop guards, tool errors, turn limits, and fatal escapes."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from coding_agent.agent import Agent
from coding_agent.config import DEFAULT_MAX_ITERATIONS
from coding_agent.errors import (
    APIError,
    CodingAgentError,
    ConfigError,
    LLMError,
    LLMTimeoutError,
    MaxIterationsError,
    SandboxError,
    TaskError,
)
from coding_agent.models import ToolRequest, ToolSchema
from coding_agent.tools import ToolLimits, build_default_registry
from coding_agent.tools.registry import ToolFunction, ToolRegistry
from coding_agent.workspace import Workspace
from tests.fakes import (
    FakeLLM,
    FakeSandbox,
    assert_history_valid,
    passing_test_result,
    text_response,
    tool_call_response,
    tool_calls_response,
)

DEFAULT_SYSTEM = "You are a coding agent."
DEFAULT_LIMITS = ToolLimits(
    max_file_chars=10_000,
    max_observation_chars=2_000,
    max_test_runs=5,
)


def _register(
    registry: ToolRegistry,
    name: str,
    description: str,
    parameters: dict[str, Any],
    handler: Callable[..., str],
) -> None:
    registry.register(
        ToolFunction(
            schema=ToolSchema(name=name, description=description, parameters=parameters),
            handler=handler,
        )
    )


def _make_agent(
    llm: FakeLLM,
    registry: ToolRegistry,
    *,
    max_iterations: int = DEFAULT_MAX_ITERATIONS,
    max_observation_chars: int = 2_000,
) -> Agent:
    return Agent(
        llm,
        registry,
        system_prompt=DEFAULT_SYSTEM,
        max_iterations=max_iterations,
        max_observation_chars=max_observation_chars,
    )


def _echo_registry(handler: Callable[..., str]) -> ToolRegistry:
    registry = ToolRegistry()
    _register(
        registry,
        "echo",
        "Echo input text.",
        {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
            "additionalProperties": False,
        },
        handler,
    )
    return registry


def test_tool_handler_exception_becomes_error_observation_and_continues() -> None:
    def boom(text: str) -> str:
        raise RuntimeError(f"secret detail for {text}")

    llm = FakeLLM(
        [
            tool_call_response("c1", "echo", {"text": "hello"}),
            text_response("Recovered."),
        ]
    )
    agent = _make_agent(llm, _echo_registry(boom))

    result = agent.run("Call echo.")

    assert result == "Recovered."
    assert agent.turns == 2
    tool_messages = [m for m in agent.history if m.role == "tool"]
    assert len(tool_messages) == 1
    assert tool_messages[0].content == "Error: Tool execution failed."
    assert "secret detail" not in tool_messages[0].content
    sent = llm.calls[1].messages[-1]
    assert (sent.role, sent.tool_call_id) == ("tool", "c1")
    assert sent.content == "Error: Tool execution failed."
    assert_history_valid(agent.history)


def test_unknown_tool_returns_error_observation_and_continues() -> None:
    llm = FakeLLM(
        [
            tool_call_response("c1", "no_such_tool", {}),
            text_response("Handled."),
        ]
    )
    agent = _make_agent(llm, ToolRegistry())

    result = agent.run("Try unknown tool.")

    assert result == "Handled."
    tool_messages = [m for m in agent.history if m.role == "tool"]
    assert len(tool_messages) == 1
    assert tool_messages[0].content.startswith("Error: Unknown tool: no_such_tool")
    sent = llm.calls[1].messages[-1]
    assert (sent.role, sent.tool_call_id) == ("tool", "c1")
    assert sent.content.startswith("Error: Unknown tool: no_such_tool")
    assert_history_valid(agent.history)


@pytest.mark.parametrize(
    "bad_arguments",
    [
        {},
        {"text": 123},
        {"text": "ok", "extra": True},
        "not json",
        '["a", "list"]',
    ],
)
def test_invalid_or_non_object_arguments_return_error_without_calling_handler(
    bad_arguments: dict[str, Any] | str,
) -> None:
    calls = 0

    def handler(text: str) -> str:
        nonlocal calls
        calls += 1
        return text

    llm = FakeLLM(
        [
            tool_call_response("c1", "echo", bad_arguments),
            text_response("Done."),
        ]
    )
    agent = _make_agent(llm, _echo_registry(handler))

    result = agent.run("Call echo with bad args.")

    assert result == "Done."
    assert calls == 0
    tool_messages = [m for m in agent.history if m.role == "tool"]
    assert len(tool_messages) == 1
    assert tool_messages[0].content.startswith("Error: Invalid arguments")
    sent = llm.calls[1].messages[-1]
    assert (sent.role, sent.tool_call_id) == ("tool", "c1")
    assert sent.content.startswith("Error: Invalid arguments")
    assert_history_valid(agent.history)


def test_write_to_test_file_refused_and_model_can_retry(tmp_path: Path) -> None:
    ws_root = tmp_path / "workspace"
    original = "def test_ok() -> None:\n    assert True\n"
    files = {
        "task.md": "# Task\nFix solution.",
        "solution/solution.py": "VALUE = 0\n",
        "tests/test_sample.py": original,
    }
    for rel_path, content in files.items():
        target = ws_root / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    workspace = Workspace(root=ws_root, run_id="run-1", files=frozenset(files))
    registry = build_default_registry(
        workspace, FakeSandbox([passing_test_result()]), "loop", DEFAULT_LIMITS
    )
    llm = FakeLLM(
        [
            tool_call_response(
                "c1", "write_file", {"path": "tests/test_sample.py", "content": "x = 1\n"}
            ),
            tool_call_response(
                "c2", "write_file", {"path": "solution/solution.py", "content": "VALUE = 1\n"}
            ),
            text_response("Fixed."),
        ]
    )
    agent = _make_agent(llm, registry)

    result = agent.run("Fix solution.")

    assert result == "Fixed."
    assert (ws_root / "tests/test_sample.py").read_text(encoding="utf-8") == original
    assert (ws_root / "solution/solution.py").read_text(encoding="utf-8") == "VALUE = 1\n"
    tool_messages = [m for m in agent.history if m.role == "tool"]
    assert len(tool_messages) == 2
    assert tool_messages[0].content == "Error: only existing solution files can be written"
    assert tool_messages[1].content.startswith("Wrote ")
    assert_history_valid(agent.history)


def test_failing_tool_call_runs_exactly_once_per_request() -> None:
    calls = 0

    def fail_once(text: str) -> str:
        nonlocal calls
        calls += 1
        raise RuntimeError(f"boom {text}")

    llm = FakeLLM(
        [
            tool_call_response("c1", "echo", {"text": "x"}),
            text_response("Done."),
        ]
    )
    agent = _make_agent(llm, _echo_registry(fail_once))

    agent.run("Call echo once.")

    assert calls == 1
    assert len(llm.calls) == 2


def test_max_iterations_raises_after_15_model_calls_with_valid_history() -> None:
    responses = [
        tool_call_response(f"c{i}", "echo", {"text": str(i)})
        for i in range(1, DEFAULT_MAX_ITERATIONS + 1)
    ]
    llm = FakeLLM(responses)
    agent = _make_agent(llm, _echo_registry(lambda text: f"ok:{text}"))

    with pytest.raises(MaxIterationsError) as exc_info:
        agent.run("Loop forever.")

    assert exc_info.value.iterations == DEFAULT_MAX_ITERATIONS
    assert len(llm.calls) == DEFAULT_MAX_ITERATIONS
    assert agent.turns == DEFAULT_MAX_ITERATIONS
    tool_messages = [m for m in agent.history if m.role == "tool"]
    assert len(tool_messages) == DEFAULT_MAX_ITERATIONS
    assert [m.content for m in tool_messages] == [
        f"ok:{i}" for i in range(1, DEFAULT_MAX_ITERATIONS + 1)
    ]
    assert_history_valid(agent.history)


def test_final_answer_on_turn_15_returns_normally() -> None:
    responses = [
        tool_call_response(f"c{i}", "echo", {"text": str(i)})
        for i in range(1, DEFAULT_MAX_ITERATIONS)
    ]
    responses.append(text_response("Finished on final turn."))
    llm = FakeLLM(responses)
    agent = _make_agent(llm, _echo_registry(lambda text: text))

    result = agent.run("Finish on turn 15.")

    assert result == "Finished on final turn."
    assert len(llm.calls) == DEFAULT_MAX_ITERATIONS
    assert agent.turns == DEFAULT_MAX_ITERATIONS
    assert_history_valid(agent.history)


def test_multiple_tool_requests_in_one_turn_count_as_one_turn_and_all_run() -> None:
    seen: list[str] = []

    def handler(text: str) -> str:
        seen.append(text)
        return f"ran:{text}"

    llm = FakeLLM(
        [
            tool_calls_response(
                [
                    ToolRequest(id="c1", name="echo", arguments={"text": "a"}),
                    ToolRequest(id="c2", name="echo", arguments={"text": "b"}),
                    ToolRequest(id="c3", name="echo", arguments={"text": "c"}),
                ]
            ),
            text_response("All three done."),
        ]
    )
    # A limit of 2 fails if each request, not each reply, used up a turn.
    agent = _make_agent(llm, _echo_registry(handler), max_iterations=2)

    result = agent.run("Run three echoes.")

    assert result == "All three done."
    assert seen == ["a", "b", "c"]
    assert agent.turns == 2
    tool_messages = [m for m in agent.history if m.role == "tool"]
    assert [m.content for m in tool_messages] == ["ran:a", "ran:b", "ran:c"]
    assert_history_valid(agent.history)


@pytest.mark.parametrize(
    "exc",
    [
        APIError("upstream 500"),
        LLMTimeoutError("request timed out"),
    ],
)
def test_client_errors_reach_caller_unchanged(exc: LLMError) -> None:
    llm = FakeLLM([exc])
    agent = _make_agent(llm, ToolRegistry())

    with pytest.raises(type(exc)) as exc_info:
        agent.run("Trigger LLM error.")

    assert exc_info.value is exc


@pytest.mark.parametrize(
    "exc",
    [
        LLMError("llm failed"),
        SandboxError("sandbox failed"),
        ConfigError("bad config"),
        TaskError("bad task"),
    ],
)
def test_fatal_coding_agent_errors_from_tool_leave_run_unchanged(
    exc: CodingAgentError,
) -> None:
    def raise_fatal(text: str) -> str:
        raise exc

    llm = FakeLLM([tool_call_response("c1", "echo", {"text": "x"})])
    agent = _make_agent(llm, _echo_registry(raise_fatal))

    with pytest.raises(type(exc)) as exc_info:
        agent.run("Trigger fatal tool error.")

    assert exc_info.value is exc


def test_unexpected_exception_from_client_is_not_caught() -> None:
    err = RuntimeError("bug")
    agent = _make_agent(FakeLLM([err]), ToolRegistry())

    with pytest.raises(RuntimeError) as exc_info:
        agent.run("Trigger bug.")

    assert exc_info.value is err


def test_unexpected_exception_from_dispatch_is_not_caught(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The real registry wraps handler exceptions, so replace execute to reach the loop.
    err = RuntimeError("bug")
    registry = ToolRegistry()

    def broken_execute(name: str, arguments: dict[str, Any] | str) -> str:
        raise err

    monkeypatch.setattr(registry, "execute", broken_execute)
    agent = _make_agent(FakeLLM([tool_call_response("c1", "echo", {})]), registry)

    with pytest.raises(RuntimeError) as exc_info:
        agent.run("Trigger bug.")

    assert exc_info.value is err


def test_keyboard_interrupt_is_not_caught() -> None:
    def interrupt(text: str) -> str:
        raise KeyboardInterrupt()

    llm = FakeLLM([tool_call_response("c1", "echo", {"text": "x"})])
    agent = _make_agent(llm, _echo_registry(interrupt))

    with pytest.raises(KeyboardInterrupt):
        agent.run("Interrupt me.")


def test_sandbox_error_on_second_request_stops_run_without_half_turn() -> None:
    err = SandboxError("container crashed")
    calls: list[str] = []

    def handler(text: str) -> str:
        calls.append(text)
        if text == "second":
            raise err
        return "first-ok"

    llm = FakeLLM(
        [
            tool_calls_response(
                [
                    ToolRequest(id="c1", name="echo", arguments={"text": "first"}),
                    ToolRequest(id="c2", name="echo", arguments={"text": "second"}),
                ]
            ),
            text_response("Should never be reached."),
        ]
    )
    agent = _make_agent(llm, _echo_registry(handler))

    with pytest.raises(SandboxError) as exc_info:
        agent.run("Run two calls.")

    assert exc_info.value is err
    assert calls == ["first", "second"]
    assert len(llm.calls) == 1
    assert [(m.role, m.content) for m in agent.history] == [
        ("user", "Run two calls."),
    ]
    assert_history_valid(agent.history)
