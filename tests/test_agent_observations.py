"""Offline unit tests for bounded observations in coding_agent.agent."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from coding_agent.agent import MIN_OBSERVATION_CHARS, Agent
from coding_agent.config import MAX_OBSERVATION_CHARS
from coding_agent.errors import ToolError
from coding_agent.models import LLMResponse, Message, TestResult, ToolRequest, ToolSchema
from coding_agent.tools.read_file import read_file_tool
from coding_agent.tools.registry import ToolFunction, ToolRegistry
from coding_agent.tools.run_tests import RunCounter, run_tests_tool
from coding_agent.workspace import Workspace
from tests.fakes import FakeSandbox

_SYSTEM_PROMPT = "You are a coding assistant."
_DEFAULT_LIMIT = MAX_OBSERVATION_CHARS


class _RecordingFakeLLM:
    """Fake LLM that returns scripted responses and records sent message snapshots."""

    def __init__(self, responses: list[LLMResponse]) -> None:
        self._responses = list(responses)
        self.calls: list[list[Message]] = []

    def send(
        self,
        messages: list[Message],
        tools: list[ToolSchema],
        system_prompt: str,
    ) -> LLMResponse:
        self.calls.append(list(messages))
        return self._responses.pop(0)


def _make_echo_registry(tool_name: str = "echo") -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(
        ToolFunction(
            schema=ToolSchema(
                name=tool_name,
                description="Return the provided text.",
                parameters={
                    "type": "object",
                    "properties": {"text": {"type": "string"}},
                    "required": ["text"],
                    "additionalProperties": False,
                },
            ),
            handler=lambda text: text,
        )
    )
    return registry


def _make_error_registry(message: str) -> ToolRegistry:
    def _fail() -> str:
        raise ToolError(message)

    registry = ToolRegistry()
    registry.register(
        ToolFunction(
            schema=ToolSchema(
                name="boom",
                description="Always raises ToolError.",
                parameters={"type": "object", "properties": {}, "additionalProperties": False},
            ),
            handler=_fail,
        )
    )
    return registry


def _tool_messages(agent: Agent) -> list[Message]:
    return [msg for msg in agent.history if msg.role == "tool"]


def test_under_limit_unchanged_and_no_warning(caplog: pytest.LogCaptureFixture) -> None:
    text = "a" * (_DEFAULT_LIMIT - 1)
    llm = _RecordingFakeLLM(
        [
            LLMResponse(
                text="",
                tool_requests=[ToolRequest(id="call-1", name="echo", arguments={"text": text})],
            ),
            LLMResponse(text="done"),
        ]
    )
    agent = Agent(
        llm,
        _make_echo_registry(),
        system_prompt=_SYSTEM_PROMPT,
        max_iterations=5,
        max_observation_chars=_DEFAULT_LIMIT,
    )

    with caplog.at_level(logging.WARNING, logger="coding_agent.agent"):
        assert agent.run("task") == "done"

    assert _tool_messages(agent)[0].content == text
    assert not [r for r in caplog.records if r.name == "coding_agent.agent"]


def test_at_limit_unchanged_and_no_warning(caplog: pytest.LogCaptureFixture) -> None:
    text = "b" * _DEFAULT_LIMIT
    llm = _RecordingFakeLLM(
        [
            LLMResponse(
                text="",
                tool_requests=[ToolRequest(id="call-1", name="echo", arguments={"text": text})],
            ),
            LLMResponse(text="done"),
        ]
    )
    agent = Agent(
        llm,
        _make_echo_registry(),
        system_prompt=_SYSTEM_PROMPT,
        max_iterations=5,
        max_observation_chars=_DEFAULT_LIMIT,
    )

    with caplog.at_level(logging.WARNING, logger="coding_agent.agent"):
        assert agent.run("task") == "done"

    assert _tool_messages(agent)[0].content == text
    assert not [r for r in caplog.records if r.name == "coding_agent.agent"]


def test_one_over_limit_truncated_with_exact_dropped_count(
    caplog: pytest.LogCaptureFixture,
) -> None:
    text = "x" * (_DEFAULT_LIMIT + 1)
    llm = _RecordingFakeLLM(
        [
            LLMResponse(
                text="",
                tool_requests=[ToolRequest(id="call-1", name="echo", arguments={"text": text})],
            ),
            LLMResponse(text="done"),
        ]
    )
    agent = Agent(
        llm,
        _make_echo_registry(),
        system_prompt=_SYSTEM_PROMPT,
        max_iterations=5,
        max_observation_chars=_DEFAULT_LIMIT,
    )

    with caplog.at_level(logging.WARNING, logger="coding_agent.agent"):
        assert agent.run("task") == "done"

    content = _tool_messages(agent)[0].content
    assert len(content) == _DEFAULT_LIMIT
    # 1 character over, plus the 35 the marker itself takes.
    expected_dropped = 36
    expected_marker = "... [truncated, 36 more characters]"
    assert content.endswith(expected_marker)
    assert content == text[: _DEFAULT_LIMIT - len(expected_marker)] + expected_marker
    assert len(caplog.records) == 1
    assert "echo" in caplog.records[0].message
    assert str(expected_dropped) in caplog.records[0].message


def test_huge_result_capped_and_warning_omits_result_text(
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret_payload = "SECRET_SENTINEL_" + ("z" * 50_000)
    llm = _RecordingFakeLLM(
        [
            LLMResponse(
                text="",
                tool_requests=[
                    ToolRequest(id="call-1", name="echo", arguments={"text": secret_payload})
                ],
            ),
            LLMResponse(text="done"),
        ]
    )
    agent = Agent(
        llm,
        _make_echo_registry(),
        system_prompt=_SYSTEM_PROMPT,
        max_iterations=5,
        max_observation_chars=_DEFAULT_LIMIT,
    )

    with caplog.at_level(logging.WARNING, logger="coding_agent.agent"):
        assert agent.run("task") == "done"

    content = _tool_messages(agent)[0].content
    assert len(content) == _DEFAULT_LIMIT
    assert "... [truncated, " in content
    assert content.endswith(" more characters]")
    assert len(caplog.records) == 1
    warning_text = caplog.records[0].message
    assert "echo" in warning_text
    assert "SECRET_SENTINEL_" not in warning_text
    assert "zzzz" not in warning_text


def test_long_tool_error_message_is_capped(caplog: pytest.LogCaptureFixture) -> None:
    long_error = "ERR_" + ("e" * (_DEFAULT_LIMIT + 500))
    llm = _RecordingFakeLLM(
        [
            LLMResponse(
                text="",
                tool_requests=[ToolRequest(id="call-1", name="boom", arguments={})],
            ),
            LLMResponse(text="done"),
        ]
    )
    agent = Agent(
        llm,
        _make_error_registry(long_error),
        system_prompt=_SYSTEM_PROMPT,
        max_iterations=5,
        max_observation_chars=_DEFAULT_LIMIT,
    )

    with caplog.at_level(logging.WARNING, logger="coding_agent.agent"):
        assert agent.run("task") == "done"

    content = _tool_messages(agent)[0].content
    assert content.startswith("Error: ERR_")
    assert len(content) == _DEFAULT_LIMIT
    assert content.endswith(" more characters]")
    truncation_warnings = [r for r in caplog.records if "Truncated observation" in r.message]
    assert len(truncation_warnings) == 1
    assert "boom" in truncation_warnings[0].message


def test_truncation_warning_sanitizes_tool_name(caplog: pytest.LogCaptureFixture) -> None:
    llm = _RecordingFakeLLM(
        [
            LLMResponse(
                text="",
                tool_requests=[
                    ToolRequest(id="call-1", name="x\nWARNING forged" + "y" * 60, arguments={})
                ],
            ),
            LLMResponse(text="done"),
        ]
    )
    # The smallest limit, so the unknown-tool error message is itself cut.
    agent = Agent(
        llm,
        ToolRegistry(),
        system_prompt=_SYSTEM_PROMPT,
        max_iterations=5,
        max_observation_chars=MIN_OBSERVATION_CHARS,
    )

    with caplog.at_level(logging.WARNING, logger="coding_agent.agent"):
        assert agent.run("task") == "done"

    warnings = [r.message for r in caplog.records if "Truncated observation" in r.message]
    assert len(warnings) == 1
    assert "\n" not in warnings[0]


def test_already_capped_run_tests_and_read_file_pass_unchanged(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    last_line_test = "FINAL_TEST_LINE_MARKER"
    test_stdout = ("line\n" * 3000) + last_line_test
    solution_dir = tmp_path / "solution"
    solution_dir.mkdir()
    sample_file = solution_dir / "solution.py"
    # Bytes, not text: CRLF would be stripped after capping and leave it under the limit.
    sample_file.write_bytes(b"val = 1\n" * 2000)

    registry = ToolRegistry()
    registry.register(
        run_tests_tool(
            FakeSandbox(
                [
                    TestResult(
                        exit_code=0,
                        output=test_stdout,
                        timed_out=False,
                        passed=1,
                        failed=0,
                        errors=0,
                        skipped=0,
                    )
                ]
            ),
            tmp_path,
            RunCounter(),
            max_runs=5,
            max_chars=_DEFAULT_LIMIT,
        )
    )
    workspace = Workspace(tmp_path, "test-run", ("solution/solution.py",))
    registry.register(read_file_tool(workspace, max_chars=_DEFAULT_LIMIT))

    llm = _RecordingFakeLLM(
        [
            LLMResponse(
                text="",
                tool_requests=[
                    ToolRequest(id="call-1", name="run_tests", arguments={}),
                    ToolRequest(
                        id="call-2",
                        name="read_file",
                        arguments={"path": "solution/solution.py"},
                    ),
                ],
            ),
            LLMResponse(text="done"),
        ]
    )
    agent = Agent(
        llm,
        registry,
        system_prompt=_SYSTEM_PROMPT,
        max_iterations=5,
        max_observation_chars=_DEFAULT_LIMIT,
    )

    with caplog.at_level(logging.WARNING, logger="coding_agent.agent"):
        assert agent.run("task") == "done"

    tool_msgs = _tool_messages(agent)
    assert len(tool_msgs) == 2
    test_out, file_out = (msg.content for msg in tool_msgs)
    # Both tools really capped their output, and the agent left it alone.
    assert len(test_out) == _DEFAULT_LIMIT
    assert "... [truncated, " in test_out
    assert test_out.endswith(last_line_test)
    assert len(file_out) == _DEFAULT_LIMIT
    assert file_out.endswith("\n... (truncated)")
    assert not [r for r in caplog.records if r.name == "coding_agent.agent"]


def test_history_and_next_llm_call_both_hold_truncated_text() -> None:
    text = "m" * (_DEFAULT_LIMIT + 1000)
    llm = _RecordingFakeLLM(
        [
            LLMResponse(
                text="",
                tool_requests=[ToolRequest(id="call-1", name="echo", arguments={"text": text})],
            ),
            LLMResponse(text="done"),
        ]
    )
    agent = Agent(
        llm,
        _make_echo_registry(),
        system_prompt=_SYSTEM_PROMPT,
        max_iterations=5,
        max_observation_chars=_DEFAULT_LIMIT,
    )

    assert agent.run("task") == "done"

    history_content = _tool_messages(agent)[0].content
    next_call_tool_content = [m for m in llm.calls[1] if m.role == "tool"][0].content
    assert len(history_content) == _DEFAULT_LIMIT
    assert next_call_tool_content == history_content


def test_two_large_results_in_one_turn_capped_separately(
    caplog: pytest.LogCaptureFixture,
) -> None:
    text_a = "a" * (_DEFAULT_LIMIT + 200)
    text_b = "b" * (_DEFAULT_LIMIT + 500)
    llm = _RecordingFakeLLM(
        [
            LLMResponse(
                text="",
                tool_requests=[
                    ToolRequest(id="call-1", name="echo", arguments={"text": text_a}),
                    ToolRequest(id="call-2", name="echo", arguments={"text": text_b}),
                ],
            ),
            LLMResponse(text="done"),
        ]
    )
    agent = Agent(
        llm,
        _make_echo_registry(),
        system_prompt=_SYSTEM_PROMPT,
        max_iterations=5,
        max_observation_chars=_DEFAULT_LIMIT,
    )

    with caplog.at_level(logging.WARNING, logger="coding_agent.agent"):
        assert agent.run("task") == "done"

    tool_msgs = _tool_messages(agent)
    assert len(tool_msgs) == 2
    assert len(tool_msgs[0].content) == _DEFAULT_LIMIT
    assert len(tool_msgs[1].content) == _DEFAULT_LIMIT
    assert tool_msgs[0].content.startswith("aaaa")
    assert tool_msgs[1].content.startswith("bbbb")
    assert len(caplog.records) == 2
