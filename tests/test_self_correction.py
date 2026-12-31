"""Offline end-to-end tests of the bounded self-correction loop.

These tests wire the real ``Agent``, tool registry, tools, and workspace together
with ``FakeLLM`` and ``FakeSandbox``. They prove the loop's control flow, message
history, run-limit enforcement, and workspace isolation—not that real model outputs
or real code inside Docker pass.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from coding_agent.agent import Agent
from coding_agent.models import LLMResponse, Message, TestResult, ToolRequest
from coding_agent.tools import RunCounter, ToolLimits, build_default_registry
from coding_agent.workspace import Workspace, create_workspace
from tests.fakes import (
    FakeLLM,
    FakeSandbox,
    assert_history_valid,
    failing_test_result,
    passing_test_result,
    text_response,
    tool_call_response,
    tool_calls_response,
)

MAX_TEST_RUNS = 5
MAX_FILE_CHARS = 20_000
MAX_OBSERVATION_CHARS = 8_000
MAX_ITERATIONS = 15
SYSTEM_PROMPT = "You are a coding agent."
TASK_TEXT = "Implement add(a, b) in solution/app.py."


class _RecordingSandbox(FakeSandbox):
    """FakeSandbox that also records the solution file seen by each run."""

    def __init__(self, script: list[TestResult]) -> None:
        super().__init__(script)
        self.seen: list[str] = []

    def run_tests(self, workspace: Path) -> TestResult:
        """Record the current solution file, then return the next scripted result."""
        self.seen.append((workspace / "solution" / "app.py").read_text(encoding="utf-8"))
        return super().run_tests(workspace)


def _original_entries(snapshot: dict[str, bytes], task_dir_name: str) -> dict[str, bytes]:
    """Keep only outside.txt and the original task directory from a tmp_path snapshot."""
    prefix = f"{task_dir_name}/"
    return {
        key: value
        for key, value in snapshot.items()
        if key == "outside.txt" or key.startswith(prefix)
    }


def _make_harness(
    sample_task_dir: Path,
    tmp_path: Path,
    llm_script: list[LLMResponse],
    sandbox_script: list[TestResult],
) -> tuple[Agent, FakeLLM, _RecordingSandbox, Workspace, RunCounter]:
    """Build a real Agent + registry + workspace with a fake LLM and sandbox."""
    workspace = create_workspace(
        source=sample_task_dir,
        files=("solution/app.py", "tests/test_app.py"),
        workspaces_root=tmp_path / "workspaces",
    )
    limits = ToolLimits(
        max_file_chars=MAX_FILE_CHARS,
        max_observation_chars=MAX_OBSERVATION_CHARS,
        max_test_runs=MAX_TEST_RUNS,
    )
    counter = RunCounter()
    sandbox = _RecordingSandbox(sandbox_script)
    llm = FakeLLM(llm_script)
    registry = build_default_registry(
        workspace=workspace,
        sandbox=sandbox,
        mode="loop",
        limits=limits,
        counter=counter,
    )
    agent = Agent(
        llm,
        registry,
        system_prompt=SYSTEM_PROMPT,
        max_iterations=MAX_ITERATIONS,
        max_observation_chars=MAX_OBSERVATION_CHARS,
    )
    return agent, llm, sandbox, workspace, counter


def _tool_messages(history: tuple[Message, ...]) -> list[Message]:
    return [msg for msg in history if msg.role == "tool"]


def test_write_fail_fix_pass(
    sample_task_dir: Path,
    tmp_path: Path,
    snapshot_tmp: Callable[[], dict[str, bytes]],
) -> None:
    """M1: write, run_tests (fail), write fix, run_tests (pass), final answer."""
    before = _original_entries(snapshot_tmp(), sample_task_dir.name)
    first_code = "def add(a: int, b: int) -> int:\n    return a - b\n"
    second_code = "def add(a: int, b: int) -> int:\n    return a + b\n"
    marker = "UNIQUE_ASSERTION_MARKER_add_2_3"

    agent, llm, sandbox, workspace, counter = _make_harness(
        sample_task_dir,
        tmp_path,
        llm_script=[
            tool_call_response(
                "call-1", "write_file", {"path": "solution/app.py", "content": first_code}
            ),
            tool_call_response("call-2", "run_tests", {}),
            tool_call_response(
                "call-3", "write_file", {"path": "solution/app.py", "content": second_code}
            ),
            tool_call_response("call-4", "run_tests", {}),
            text_response("Fixed add(a, b); all tests pass."),
        ],
        sandbox_script=[
            failing_test_result(output=f"FAILED test_add_positive: {marker}"),
            passing_test_result(passed=2, output="2 passed in 0.03s"),
        ],
    )

    answer = agent.run(TASK_TEXT)

    assert answer == "Fixed add(a, b); all tests pass."
    assert (workspace.root / "solution" / "app.py").read_text(encoding="utf-8") == second_code
    assert counter.used == 2
    # Each run used the workspace copy and saw the code written just before it.
    assert sandbox.calls == [workspace.root] * 2
    assert sandbox.seen == [first_code, second_code]
    assert agent.turns == 5
    # Failing test output must reach the LLM before the second write (call index 2).
    assert any(marker in msg.content for msg in llm.calls[2].messages if msg.role == "tool")
    # The passing result of the second run must reach the LLM before the final answer.
    assert (
        llm.calls[4]
        .messages[-1]
        .content.startswith(
            "2 passed, 0 failed, 0 errors, 0 skipped. Exit code 0. Test runs left: 3."
        )
    )
    assert_history_valid(agent.history)
    assert _original_entries(snapshot_tmp(), sample_task_dir.name) == before


def test_out_of_runs(
    sample_task_dir: Path,
    tmp_path: Path,
    snapshot_tmp: Callable[[], dict[str, bytes]],
) -> None:
    """M2: six run_tests requests stop invoking the sandbox after five runs."""
    before = _original_entries(snapshot_tmp(), sample_task_dir.name)
    llm_script = [tool_call_response(f"run-{i}", "run_tests", {}) for i in range(1, 7)]
    llm_script.append(text_response("No test runs left; stopping."))
    sandbox_script = [failing_test_result(output=f"fail #{i}") for i in range(1, 6)]

    agent, _llm, sandbox, _workspace, counter = _make_harness(
        sample_task_dir,
        tmp_path,
        llm_script=llm_script,
        sandbox_script=sandbox_script,
    )

    answer = agent.run(TASK_TEXT)

    assert answer == "No test runs left; stopping."
    # The registry would turn an exhausted fake into a tool error, so count the calls here.
    assert len(sandbox.calls) == 5
    assert counter.used == 5
    assert agent.turns == 7
    tool_msgs = _tool_messages(agent.history)
    assert len(tool_msgs) == 6
    for run_number, msg in enumerate(tool_msgs[:5], start=1):
        assert f"Test runs left: {5 - run_number}." in msg.content
        assert f"fail #{run_number}" in msg.content
    assert tool_msgs[5].content == "No test runs left."
    assert_history_valid(agent.history)
    assert _original_entries(snapshot_tmp(), sample_task_dir.name) == before


def test_repeated_calls(
    sample_task_dir: Path,
    tmp_path: Path,
    snapshot_tmp: Callable[[], dict[str, bytes]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """M3: repeated identical writes and refused test writes each get their own result."""
    before = _original_entries(snapshot_tmp(), sample_task_dir.name)
    same_code = "def add(a: int, b: int) -> int:\n    return a + b\n"

    attempts: list[str] = []
    real_write = Workspace.write_text

    def _spy(self: Workspace, path: str, content: str, *, max_chars: int) -> int:
        attempts.append(path)
        return real_write(self, path, content, max_chars=max_chars)

    monkeypatch.setattr(Workspace, "write_text", _spy)

    agent, _llm, sandbox, workspace, _counter = _make_harness(
        sample_task_dir,
        tmp_path,
        llm_script=[
            tool_calls_response(
                [
                    ToolRequest(
                        id="w-1",
                        name="write_file",
                        arguments={"path": "solution/app.py", "content": same_code},
                    ),
                    ToolRequest(
                        id="w-2",
                        name="write_file",
                        arguments={"path": "solution/app.py", "content": same_code},
                    ),
                ]
            ),
            tool_calls_response(
                [
                    ToolRequest(
                        id="r-1",
                        name="write_file",
                        arguments={"path": "tests/test_app.py", "content": "# nope\n"},
                    ),
                    ToolRequest(
                        id="r-2",
                        name="write_file",
                        arguments={"path": "tests/test_app.py", "content": "# nope\n"},
                    ),
                ]
            ),
            text_response("Done."),
        ],
        sandbox_script=[],
    )

    answer = agent.run(TASK_TEXT)

    assert answer == "Done."
    assert len(sandbox.calls) == 0
    # Every repeat reached the workspace exactly once: none skipped, none retried.
    assert attempts == ["solution/app.py"] * 2 + ["tests/test_app.py"] * 2
    assert (workspace.root / "solution" / "app.py").read_text(encoding="utf-8") == same_code
    tool_msgs = _tool_messages(agent.history)
    assert [msg.tool_call_id for msg in tool_msgs] == ["w-1", "w-2", "r-1", "r-2"]
    assert not tool_msgs[0].content.startswith("Error:")
    assert not tool_msgs[1].content.startswith("Error:")
    refusal = "Error: only existing solution files can be written"
    assert tool_msgs[2].content == refusal
    assert tool_msgs[3].content == refusal
    test_file = Path("tests") / "test_app.py"
    assert (workspace.root / test_file).read_bytes() == (sample_task_dir / test_file).read_bytes()
    assert_history_valid(agent.history)
    assert _original_entries(snapshot_tmp(), sample_task_dir.name) == before
