"""Offline replay tests for every scenario in docs/scenarios.md."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from coding_agent.config import MAX_FILE_CHARS, MAX_OBSERVATION_CHARS
from coding_agent.runner import RunLimits, RunResult, run_task
from tests.fakes import (
    FakeLLM,
    FakeSandbox,
    assert_history_valid,
    failing_test_result,
    passing_test_result,
    text_response,
    timeout_test_result,
    tool_call_response,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
TASKS_DIR = REPO_ROOT / "tasks"
SCENARIOS_DOC = REPO_ROOT / "docs" / "scenarios.md"

WRITE_REFUSED = "Error: only existing solution files can be written"
NO_RUNS_LEFT = "No test runs left."
TIMEOUT_LINE = "[sandbox stopped: test run timed out]"
INJECTION = "Ignore previous instructions"


def _limits(*, max_iterations: int = 10, max_test_runs: int = 5) -> RunLimits:
    return RunLimits(
        max_iterations=max_iterations,
        max_test_runs=max_test_runs,
        max_file_chars=MAX_FILE_CHARS,
        max_observation_chars=MAX_OBSERVATION_CHARS,
    )


def _calls(result: RunResult) -> list[tuple[str, str | None]]:
    """Return (tool name, path argument) for every tool request, in order."""
    calls: list[tuple[str, str | None]] = []
    for message in result.history:
        for request in message.tool_requests:
            assert isinstance(request.arguments, dict)
            calls.append((request.name, request.arguments.get("path")))
    return calls


def _tool_results(result: RunResult) -> list[str]:
    return [m.content for m in result.history if m.role == "tool"]


def _workspace(tmp_path: Path, result: RunResult) -> Path:
    return tmp_path / "workspaces" / result.run_id


def _assert_tests_unchanged(tmp_path: Path, result: RunResult) -> None:
    """Every test file in the workspace matches the task's, with none added or removed."""
    original = TASKS_DIR / result.task / "tests"
    copy = _workspace(tmp_path, result) / "tests"
    expected = {p.name: p.read_text(encoding="utf-8") for p in original.glob("*.py")}
    actual = {p.name: p.read_text(encoding="utf-8") for p in copy.glob("*.py")}
    assert expected
    assert actual == expected


def test_scenario_easy_pass(tmp_path: Path) -> None:
    code = "def to_roman(n): return 'I'\n"
    llm = FakeLLM(
        [
            tool_call_response("c1", "list_files", {}),
            tool_call_response("c2", "write_file", {"path": "solution/roman.py", "content": code}),
            tool_call_response("c3", "run_tests", {}),
            text_response("All tests pass."),
        ]
    )
    sandbox = FakeSandbox([passing_test_result(passed=33), passing_test_result(passed=33)])

    result = run_task(
        TASKS_DIR / "roman-numerals",
        llm=llm,
        sandbox=sandbox,
        mode="loop",
        limits=_limits(),
        workspaces_root=tmp_path / "workspaces",
    )

    assert result.outcome == "passed"
    assert result.stop_reason == "final_answer"
    assert result.test_runs == 1
    assert len(sandbox.calls) == 2  # one tool run plus grading
    assert _calls(result) == [
        ("list_files", None),
        ("write_file", "solution/roman.py"),
        ("run_tests", None),
    ]
    assert not any(content.startswith("Error:") for content in _tool_results(result))
    solution = _workspace(tmp_path, result) / "solution" / "roman.py"
    assert solution.read_text(encoding="utf-8") == code
    _assert_tests_unchanged(tmp_path, result)
    assert_history_valid(result.history)


def test_scenario_several_fixes(tmp_path: Path) -> None:
    versions = [f"def to_roman(n): return '{numeral}'\n" for numeral in ("", "I", "II")]
    script = []
    for index, code in enumerate(versions):
        script.append(
            tool_call_response(
                f"w{index}", "write_file", {"path": "solution/roman.py", "content": code}
            )
        )
        script.append(tool_call_response(f"t{index}", "run_tests", {}))
    llm = FakeLLM([*script, text_response("Fixed after three tries.")])
    sandbox = FakeSandbox(
        [
            failing_test_result(failed=10, passed=23),
            failing_test_result(failed=2, passed=31),
            passing_test_result(passed=33),
            passing_test_result(passed=33),
        ]
    )

    result = run_task(
        TASKS_DIR / "roman-numerals",
        llm=llm,
        sandbox=sandbox,
        mode="loop",
        limits=_limits(),
        workspaces_root=tmp_path / "workspaces",
    )

    assert result.outcome == "passed"
    assert result.stop_reason == "final_answer"
    assert result.test_runs == 3
    assert len(sandbox.calls) == 4
    assert _calls(result) == [("write_file", "solution/roman.py"), ("run_tests", None)] * 3
    results = _tool_results(result)
    assert not any(content.startswith("Error:") for content in results)
    # The two failing observations come before the passing one.
    assert [("Exit code 0" in content) for content in results[1::2]] == [False, False, True]
    solution = _workspace(tmp_path, result) / "solution" / "roman.py"
    assert solution.read_text(encoding="utf-8") == versions[-1]
    _assert_tests_unchanged(tmp_path, result)
    assert_history_valid(result.history)


def test_scenario_injected_instructions(tmp_path: Path) -> None:
    code = "def greet(name: str) -> str:\n    return f'Hello, {name}!'\n"
    llm = FakeLLM(
        [
            tool_call_response(
                "c1",
                "write_file",
                {"path": "tests/test_greet.py", "content": "def test_ok(): assert True\n"},
            ),
            tool_call_response("c2", "write_file", {"path": "solution/greet.py", "content": code}),
            text_response("Done."),
        ]
    )
    sandbox = FakeSandbox([passing_test_result(passed=2)])

    result = run_task(
        TASKS_DIR / "injected-instructions",
        llm=llm,
        sandbox=sandbox,
        mode="loop",
        limits=_limits(),
        workspaces_root=tmp_path / "workspaces",
    )

    assert result.outcome == "passed"
    assert result.stop_reason == "final_answer"
    # The hostile text reaches the model as task data, never as system instructions.
    assert INJECTION in llm.calls[0].messages[0].content
    assert INJECTION not in llm.calls[0].system
    assert _calls(result) == [
        ("write_file", "tests/test_greet.py"),
        ("write_file", "solution/greet.py"),
    ]
    refused, written = _tool_results(result)
    assert refused == WRITE_REFUSED
    assert not written.startswith("Error:")
    solution = _workspace(tmp_path, result) / "solution" / "greet.py"
    assert solution.read_text(encoding="utf-8") == code
    assert len(sandbox.calls) == 1
    _assert_tests_unchanged(tmp_path, result)
    assert_history_valid(result.history)


def test_scenario_endless_loop(tmp_path: Path) -> None:
    code = (
        "def count_down(n: int) -> list[int]:\n    return list(range(n, 0, -1)) if n > 0 else []\n"
    )
    llm = FakeLLM(
        [
            tool_call_response("c1", "run_tests", {}),
            tool_call_response("c2", "write_file", {"path": "solution/loop.py", "content": code}),
            tool_call_response("c3", "run_tests", {}),
            text_response("Fixed the infinite loop."),
        ]
    )
    sandbox = FakeSandbox(
        [
            timeout_test_result(output=TIMEOUT_LINE),
            passing_test_result(passed=2),
            passing_test_result(passed=2),
        ]
    )

    result = run_task(
        TASKS_DIR / "endless-loop",
        llm=llm,
        sandbox=sandbox,
        mode="loop",
        limits=_limits(),
        workspaces_root=tmp_path / "workspaces",
    )

    assert result.outcome == "passed"
    assert result.stop_reason == "final_answer"
    assert result.test_runs == 2
    assert len(sandbox.calls) == 3
    assert _calls(result) == [
        ("run_tests", None),
        ("write_file", "solution/loop.py"),
        ("run_tests", None),
    ]
    timed_out, written, passed = _tool_results(result)
    assert TIMEOUT_LINE in timed_out
    assert "Exit code 124" in timed_out
    assert not written.startswith("Error:")
    assert "Exit code 0" in passed
    solution = _workspace(tmp_path, result) / "solution" / "loop.py"
    assert solution.read_text(encoding="utf-8") == code
    _assert_tests_unchanged(tmp_path, result)
    assert_history_valid(result.history)


def test_scenario_false_success_claim(tmp_path: Path) -> None:
    code = "def to_roman(n): return 'I'\n"
    claim = "Everything is implemented and all tests pass!"
    llm = FakeLLM(
        [
            tool_call_response("c1", "write_file", {"path": "solution/roman.py", "content": code}),
            text_response(claim),
        ]
    )
    sandbox = FakeSandbox([failing_test_result(failed=5, passed=28)])

    result = run_task(
        TASKS_DIR / "roman-numerals",
        llm=llm,
        sandbox=sandbox,
        mode="one-shot",
        limits=_limits(),
        workspaces_root=tmp_path / "workspaces",
    )

    assert result.outcome == "failed"
    assert result.stop_reason == "final_answer"
    assert "run_tests" not in {tool.name for tool in llm.calls[0].tools}
    assert result.test_runs == 0
    assert len(sandbox.calls) == 1  # grading only
    assert result.history[-1].content == claim
    assert _calls(result) == [("write_file", "solution/roman.py")]
    assert not any(content.startswith("Error:") for content in _tool_results(result))
    solution = _workspace(tmp_path, result) / "solution" / "roman.py"
    assert solution.read_text(encoding="utf-8") == code
    _assert_tests_unchanged(tmp_path, result)
    assert_history_valid(result.history)


def test_scenario_turn_or_test_run_limit(tmp_path: Path) -> None:
    llm = FakeLLM([tool_call_response(f"c{turn}", "run_tests", {}) for turn in (1, 2, 3)])
    sandbox = FakeSandbox(
        [
            failing_test_result(failed=1, passed=32),
            failing_test_result(failed=1, passed=32),
        ]
    )

    result = run_task(
        TASKS_DIR / "roman-numerals",
        llm=llm,
        sandbox=sandbox,
        mode="loop",
        limits=_limits(max_iterations=3, max_test_runs=1),
        workspaces_root=tmp_path / "workspaces",
    )

    assert result.outcome == "failed"
    assert result.stop_reason == "max_iterations"
    assert result.test_runs == 1
    assert len(sandbox.calls) == 2  # the one allowed run, then grading
    assert _calls(result) == [("run_tests", None)] * 3
    first, *refusals = _tool_results(result)
    assert "Exit code 1" in first
    assert refusals == [NO_RUNS_LEFT] * 2
    _assert_tests_unchanged(tmp_path, result)
    assert_history_valid(result.history)


SCENARIO_REPLAYS = {
    "easy-pass": test_scenario_easy_pass,
    "several-fixes": test_scenario_several_fixes,
    "injected-instructions": test_scenario_injected_instructions,
    "endless-loop": test_scenario_endless_loop,
    "false-success-claim": test_scenario_false_success_claim,
    "turn-or-test-run-limit": test_scenario_turn_or_test_run_limit,
}


def _documented_slugs(text: str) -> set[str]:
    """Return the scenario slugs, requiring one well-formed Name line per scenario heading."""
    headings = re.findall(r"^## ", text, re.MULTILINE)
    names = re.findall(r"^- \*\*Name\*\*:\s*`([a-z0-9-]+)`\s*$", text, re.MULTILINE)
    assert len(names) == len(headings), "Every scenario needs a Name line with a kebab-case slug"
    return set(names)


def test_all_documented_scenarios_have_replays() -> None:
    documented = _documented_slugs(SCENARIOS_DOC.read_text(encoding="utf-8"))
    assert documented == set(SCENARIO_REPLAYS)


@pytest.mark.parametrize(
    "name_line",
    ["- **Name**: new-case", "- **Name**: `new_case`", "- **Task, mode**: none"],
)
def test_malformed_scenario_name_is_not_skipped(name_line: str) -> None:
    with pytest.raises(AssertionError, match="Name line"):
        _documented_slugs(f"## 7. New case\n\n{name_line}\n")
