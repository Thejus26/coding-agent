"""Unit tests for Agent answers, tool dispatch, counts, and argument checks."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from coding_agent.agent import MIN_OBSERVATION_CHARS, Agent
from coding_agent.errors import MaxIterationsError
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
    system_prompt: str = DEFAULT_SYSTEM,
    max_iterations: int = 10,
    max_observation_chars: int = 2_000,
) -> Agent:
    return Agent(
        llm,
        registry,
        system_prompt=system_prompt,
        max_iterations=max_iterations,
        max_observation_chars=max_observation_chars,
    )


def test_direct_answer_returns_text_and_one_turn() -> None:
    llm = FakeLLM([text_response("Done.")])
    agent = _make_agent(llm, ToolRegistry())

    result = agent.run("Say done.")

    assert result == "Done."
    assert agent.turns == 1
    assert [(m.role, m.content) for m in agent.history] == [
        ("user", "Say done."),
        ("assistant", "Done."),
    ]
    assert_history_valid(agent.history)


def test_single_tool_call_and_answer() -> None:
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
        lambda text: f"echo:{text}",
    )
    llm = FakeLLM(
        [
            tool_call_response("c1", "echo", {"text": "hi"}),
            text_response("All done."),
        ]
    )
    agent = _make_agent(llm, registry)

    result = agent.run("Echo hi.")

    assert result == "All done."
    first_call = llm.calls[0]
    assert first_call.system == DEFAULT_SYSTEM
    assert [(m.role, m.content) for m in first_call.messages] == [("user", "Echo hi.")]
    assert [t.name for t in first_call.tools] == ["echo"]
    assert agent.turns == 2
    assert agent.history[2].role == "tool"
    assert agent.history[2].tool_call_id == "c1"
    assert agent.history[2].content == "echo:hi"
    assert_history_valid(agent.history)


def test_full_workflow_list_read_write_run_answer(tmp_path: Path) -> None:
    solution_dir = tmp_path / "solution"
    solution_dir.mkdir()
    (solution_dir / "solution.py").write_text("def add(a, b):\n    return 0\n", encoding="utf-8")
    workspace = Workspace(
        root=tmp_path,
        run_id="test-run",
        files=frozenset({"solution/solution.py"}),
    )
    sandbox = FakeSandbox([passing_test_result(passed=2)])
    registry = build_default_registry(workspace, sandbox, "loop", DEFAULT_LIMITS)

    llm = FakeLLM(
        [
            tool_call_response("1", "list_files", {}),
            tool_call_response("2", "read_file", {"path": "solution/solution.py"}),
            tool_call_response(
                "3",
                "write_file",
                {
                    "path": "solution/solution.py",
                    "content": "def add(a, b):\n    return a + b\n",
                },
            ),
            tool_call_response("4", "run_tests", {}),
            text_response("Fixed and tests pass."),
        ]
    )
    agent = _make_agent(llm, registry)

    result = agent.run("Fix add in solution.py.")

    assert result == "Fixed and tests pass."
    assert agent.turns == 5
    assert "solution/solution.py" in agent.history[2].content
    assert "return 0" in agent.history[4].content
    assert "Wrote" in agent.history[6].content
    assert "2 passed" in agent.history[8].content
    assert_history_valid(agent.history)


def test_same_tool_call_repeated_runs_twice() -> None:
    calls: list[str] = []

    def handler(x: str) -> str:
        calls.append(x)
        return f"count={len(calls)}"

    registry = ToolRegistry()
    _register(
        registry,
        "ping",
        "Ping.",
        {
            "type": "object",
            "properties": {"x": {"type": "string"}},
            "required": ["x"],
            "additionalProperties": False,
        },
        handler,
    )
    llm = FakeLLM(
        [
            tool_calls_response(
                [
                    ToolRequest(id="c1", name="ping", arguments={"x": "a"}),
                    ToolRequest(id="c2", name="ping", arguments={"x": "a"}),
                ]
            ),
            text_response("Done."),
        ]
    )
    agent = _make_agent(llm, registry)

    agent.run("Ping twice.")

    assert calls == ["a", "a"]
    assert agent.history[2].content == "count=1"
    assert agent.history[3].content == "count=2"
    assert_history_valid(agent.history)


def test_run_tests_in_one_shot_mode_returns_unknown_tool_error(tmp_path: Path) -> None:
    workspace = Workspace(root=tmp_path, run_id="test-run", files=frozenset())
    sandbox = FakeSandbox([])
    registry = build_default_registry(workspace, sandbox, "one-shot", DEFAULT_LIMITS)

    llm = FakeLLM(
        [
            tool_call_response("c1", "run_tests", {}),
            text_response("Cannot run tests."),
        ]
    )
    agent = _make_agent(llm, registry)

    result = agent.run("Run tests.")

    assert result == "Cannot run tests."
    assert agent.history[2].role == "tool"
    assert agent.history[2].content == "Error: Unknown tool: run_tests"
    assert sandbox.calls == []
    assert "run_tests" not in [t.name for t in llm.calls[0].tools]
    assert_history_valid(agent.history)


def test_max_iterations_error_when_last_reply_requests_tools() -> None:
    registry = ToolRegistry()
    _register(
        registry,
        "noop",
        "No-op.",
        {"type": "object", "properties": {}, "additionalProperties": False},
        lambda: "ok",
    )
    llm = FakeLLM(
        [
            tool_call_response("c1", "noop", {}),
            tool_call_response("c2", "noop", {}),
        ]
    )
    agent = _make_agent(llm, registry, max_iterations=2)

    with pytest.raises(MaxIterationsError) as exc_info:
        agent.run("Loop forever.")

    assert exc_info.value.iterations == 2
    assert agent.turns == 2
    assert_history_valid(agent.history)


@pytest.mark.parametrize(
    ("prompt_list", "completion_list", "expected_prompt", "expected_completion"),
    [
        ([10, 20], [5, 7], 30, 12),
        ([10, None], [None, 7], 10, 7),
        ([None, None], [None, None], None, None),
    ],
)
def test_token_sums(
    prompt_list: list[int | None],
    completion_list: list[int | None],
    expected_prompt: int | None,
    expected_completion: int | None,
) -> None:
    registry = ToolRegistry()
    _register(
        registry,
        "noop",
        "No-op.",
        {"type": "object", "properties": {}, "additionalProperties": False},
        lambda: "ok",
    )
    llm = FakeLLM(
        [
            tool_call_response(
                "c1",
                "noop",
                {},
                prompt_tokens=prompt_list[0],
                completion_tokens=completion_list[0],
            ),
            text_response(
                "Done.",
                prompt_tokens=prompt_list[1],
                completion_tokens=completion_list[1],
            ),
        ]
    )
    agent = _make_agent(llm, registry)

    agent.run("Count tokens.")

    assert agent.prompt_tokens == expected_prompt
    assert agent.completion_tokens == expected_completion
    assert_history_valid(agent.history)


def test_constructor_and_run_value_errors() -> None:
    llm = FakeLLM([text_response("ok")])
    registry = ToolRegistry()

    with pytest.raises(ValueError, match="system_prompt"):
        _make_agent(llm, registry, system_prompt="   ")

    with pytest.raises(ValueError, match="max_iterations"):
        _make_agent(llm, registry, max_iterations=0)

    with pytest.raises(ValueError, match="max_observation_chars"):
        _make_agent(llm, registry, max_observation_chars=MIN_OBSERVATION_CHARS - 1)
    _make_agent(llm, registry, max_observation_chars=MIN_OBSERVATION_CHARS)

    agent = _make_agent(llm, registry)
    with pytest.raises(ValueError, match="task_text"):
        agent.run("   ")

    agent.run("First task.")
    assert_history_valid(agent.history)
    with pytest.raises(ValueError, match="once"):
        agent.run("Second task.")
