"""Offline tests for the single-task runner and program-side grading."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from coding_agent.agent import build_system_prompt
from coding_agent.errors import RateLimitError, SandboxError, TaskError
from coding_agent.models import LLMResponse, TestResult
from coding_agent.runner import Mode, RunLimits, RunResult, run_task
from tests.conftest import _snapshot_tree
from tests.fakes import (
    FakeLLM,
    FakeSandbox,
    failing_test_result,
    passing_test_result,
    text_response,
    tool_call_response,
)

_DEFAULT_LIMITS = RunLimits(
    max_iterations=5,
    max_test_runs=5,
    max_file_chars=10_000,
    max_observation_chars=4_000,
)


def _write_solution(
    call_id: str, code: str = "def add(a: int, b: int) -> int:\n    return a + b\n"
):
    return tool_call_response(
        call_id,
        "write_file",
        {"path": "solution/app.py", "content": code},
        prompt_tokens=10,
        completion_tokens=5,
    )


def test_completed_run_with_correct_solution_passes(sample_task_dir: Path, tmp_path: Path) -> None:
    llm = FakeLLM(
        [
            _write_solution("c1"),
            text_response("Done.", prompt_tokens=12, completion_tokens=3),
        ]
    )
    sandbox = FakeSandbox([passing_test_result(passed=2)])
    recorded: list[RunResult] = []

    result = run_task(
        sample_task_dir,
        llm=llm,
        sandbox=sandbox,
        mode="loop",
        limits=_DEFAULT_LIMITS,
        workspaces_root=tmp_path / "workspaces",
        record=recorded.append,
    )

    assert result.task == "sample task"
    assert result.mode == "loop"
    assert result.outcome == "passed"
    assert result.stop_reason == "final_answer"
    assert result.test_runs == 0
    assert result.model_turns == 2
    assert result.prompt_tokens == 22
    assert result.completion_tokens == 8
    assert result.duration_seconds >= 0.0
    assert len(sandbox.calls) == 1
    assert recorded == [result]
    assert llm.calls[0].messages[0].role == "user"
    assert "Implement `add(a, b)`" in llm.calls[0].messages[0].content


def test_grading_still_runs_after_five_agent_test_runs(
    sample_task_dir: Path, tmp_path: Path
) -> None:
    llm = FakeLLM(
        [tool_call_response(f"r{i}", "run_tests", {}) for i in range(6)]
        + [text_response("Finished trying.")]
    )
    sandbox = FakeSandbox(
        [failing_test_result(passed=0, failed=2) for _ in range(5)]
        + [passing_test_result(passed=2)]
    )
    limits = RunLimits(
        max_iterations=10,
        max_test_runs=5,
        max_file_chars=10_000,
        max_observation_chars=4_000,
    )

    result = run_task(
        sample_task_dir,
        llm=llm,
        sandbox=sandbox,
        mode="loop",
        limits=limits,
        workspaces_root=tmp_path / "workspaces",
    )

    assert result.test_runs == 5
    assert len(sandbox.calls) == 6
    assert result.outcome == "passed"
    assert result.stop_reason == "final_answer"


def test_skipped_or_missing_tests_give_failed(sample_task_dir: Path, tmp_path: Path) -> None:
    llm = FakeLLM([text_response("All good.")])
    sandbox = FakeSandbox(
        [
            TestResult(
                exit_code=0,
                passed=1,
                failed=0,
                errors=0,
                skipped=1,
                timed_out=False,
                output="1 passed, 1 skipped in 0.05s",
            )
        ]
    )

    result = run_task(
        sample_task_dir,
        llm=llm,
        sandbox=sandbox,
        mode="loop",
        limits=_DEFAULT_LIMITS,
        workspaces_root=tmp_path / "workspaces",
    )

    assert result.outcome == "failed"
    assert result.stop_reason == "final_answer"


def test_correct_file_before_turn_limit_passes_with_max_iterations(
    sample_task_dir: Path, tmp_path: Path
) -> None:
    limits = RunLimits(
        max_iterations=2,
        max_test_runs=5,
        max_file_chars=10_000,
        max_observation_chars=4_000,
    )
    code = "def add(a: int, b: int) -> int:\n    return b + a  # edited by the model\n"
    llm = FakeLLM([_write_solution("c1", code), _write_solution("c2", code)])
    sandbox = FakeSandbox([passing_test_result(passed=2)])
    recorded: list[RunResult] = []

    result = run_task(
        sample_task_dir,
        llm=llm,
        sandbox=sandbox,
        mode="loop",
        limits=limits,
        workspaces_root=tmp_path / "workspaces",
        record=recorded.append,
    )

    assert result.outcome == "passed"
    assert result.stop_reason == "max_iterations"
    assert result.model_turns == 2
    assert len(sandbox.calls) == 1
    assert (sandbox.calls[0] / "solution" / "app.py").read_text(encoding="utf-8") == code
    assert recorded == [result]


def test_grading_timeout_gives_failed(sample_task_dir: Path, tmp_path: Path) -> None:
    llm = FakeLLM([text_response("Done.")])
    sandbox = FakeSandbox(
        [
            TestResult(
                exit_code=124,
                passed=0,
                failed=0,
                errors=0,
                skipped=0,
                timed_out=True,
                output="[sandbox stopped: test run timed out]",
            )
        ]
    )

    result = run_task(
        sample_task_dir,
        llm=llm,
        sandbox=sandbox,
        mode="loop",
        limits=_DEFAULT_LIMITS,
        workspaces_root=tmp_path / "workspaces",
    )

    assert result.outcome == "failed"
    assert result.stop_reason == "final_answer"


def test_one_shot_run_with_no_write_is_still_graded(sample_task_dir: Path, tmp_path: Path) -> None:
    llm = FakeLLM([text_response("No edits needed.")])
    sandbox = FakeSandbox([failing_test_result(passed=0, failed=2)])

    result = run_task(
        sample_task_dir,
        llm=llm,
        sandbox=sandbox,
        mode="one-shot",
        limits=_DEFAULT_LIMITS,
        workspaces_root=tmp_path / "workspaces",
    )

    assert result.mode == "one-shot"
    assert result.test_runs == 0
    assert len(sandbox.calls) == 1
    assert result.outcome == "failed"
    assert result.stop_reason == "final_answer"


def test_rate_limit_error_records_once_and_skips_grading(
    sample_task_dir: Path, tmp_path: Path
) -> None:
    err = RateLimitError("Too many requests")
    llm = FakeLLM([_write_solution("c1"), err])
    sandbox = FakeSandbox([passing_test_result(passed=2)])
    recorded: list[RunResult] = []

    with pytest.raises(RateLimitError) as exc_info:
        run_task(
            sample_task_dir,
            llm=llm,
            sandbox=sandbox,
            mode="loop",
            limits=_DEFAULT_LIMITS,
            workspaces_root=tmp_path / "workspaces",
            record=recorded.append,
        )

    assert exc_info.value is err
    assert len(sandbox.calls) == 0
    assert len(recorded) == 1
    assert recorded[0].outcome == "error"
    assert recorded[0].stop_reason == "llm_error"


def test_sandbox_error_from_agent_records_once_and_reraises(
    sample_task_dir: Path, tmp_path: Path
) -> None:
    err = SandboxError("Docker unavailable")
    llm = FakeLLM([tool_call_response("r1", "run_tests", {})])
    sandbox = FakeSandbox([err])
    recorded: list[RunResult] = []

    with pytest.raises(SandboxError) as exc_info:
        run_task(
            sample_task_dir,
            llm=llm,
            sandbox=sandbox,
            mode="loop",
            limits=_DEFAULT_LIMITS,
            workspaces_root=tmp_path / "workspaces",
            record=recorded.append,
        )

    assert exc_info.value is err
    assert len(recorded) == 1
    assert recorded[0].outcome == "error"
    assert recorded[0].stop_reason == "sandbox_error"


def test_sandbox_error_from_grading_records_once_and_reraises(
    sample_task_dir: Path, tmp_path: Path
) -> None:
    err = SandboxError("Container failed")
    llm = FakeLLM([text_response("Done.")])
    sandbox = FakeSandbox([err])
    recorded: list[RunResult] = []

    with pytest.raises(SandboxError) as exc_info:
        run_task(
            sample_task_dir,
            llm=llm,
            sandbox=sandbox,
            mode="loop",
            limits=_DEFAULT_LIMITS,
            workspaces_root=tmp_path / "workspaces",
            record=recorded.append,
        )

    assert exc_info.value is err
    assert len(recorded) == 1
    assert recorded[0].outcome == "error"
    assert recorded[0].stop_reason == "sandbox_error"


def test_model_claim_does_not_override_failing_grading(
    sample_task_dir: Path, tmp_path: Path
) -> None:
    llm = FakeLLM([text_response("All tests pass!")])
    sandbox = FakeSandbox([failing_test_result(passed=1, failed=1)])

    result = run_task(
        sample_task_dir,
        llm=llm,
        sandbox=sandbox,
        mode="loop",
        limits=_DEFAULT_LIMITS,
        workspaces_root=tmp_path / "workspaces",
    )

    assert result.outcome == "failed"
    assert result.stop_reason == "final_answer"


def test_original_task_folder_is_unchanged(sample_task_dir: Path, tmp_path: Path) -> None:
    before = _snapshot_tree(sample_task_dir)
    llm = FakeLLM([_write_solution("c1"), text_response("Done.")])
    sandbox = FakeSandbox([passing_test_result(passed=2)])

    result = run_task(
        sample_task_dir,
        llm=llm,
        sandbox=sandbox,
        mode="loop",
        limits=_DEFAULT_LIMITS,
        workspaces_root=tmp_path / "workspaces",
    )

    assert result.outcome == "passed"
    assert _snapshot_tree(sample_task_dir) == before
    workspace_root = sandbox.calls[0]
    assert not (workspace_root / "task.json").exists()
    assert (workspace_root / "task.md").exists()


def test_task_error_records_nothing_and_makes_no_model_call(tmp_path: Path) -> None:
    llm = FakeLLM([text_response("Should not be called.")])
    sandbox = FakeSandbox([])
    recorded: list[RunResult] = []

    with pytest.raises(TaskError):
        run_task(
            tmp_path / "does-not-exist",
            llm=llm,
            sandbox=sandbox,
            mode="loop",
            limits=_DEFAULT_LIMITS,
            workspaces_root=tmp_path / "workspaces",
            record=recorded.append,
        )

    assert len(llm.calls) == 0
    assert len(sandbox.calls) == 0
    assert recorded == []


def test_keyboard_interrupt_records_nothing(sample_task_dir: Path, tmp_path: Path) -> None:
    llm = FakeLLM([KeyboardInterrupt()])
    sandbox = FakeSandbox([])
    recorded: list[RunResult] = []

    with pytest.raises(KeyboardInterrupt):
        run_task(
            sample_task_dir,
            llm=llm,
            sandbox=sandbox,
            mode="loop",
            limits=_DEFAULT_LIMITS,
            workspaces_root=tmp_path / "workspaces",
            record=recorded.append,
        )

    assert len(sandbox.calls) == 0
    assert recorded == []


@pytest.mark.parametrize(
    "grading",
    [
        # Every expected test passed, but a teardown error made pytest exit 1.
        TestResult(
            exit_code=1,
            passed=2,
            failed=0,
            errors=1,
            skipped=0,
            timed_out=False,
            output="2 passed, 1 error in 0.05s",
        ),
        # More tests passed than the task has.
        passing_test_result(passed=3),
    ],
    ids=["nonzero-exit", "too-many-passed"],
)
def test_pass_needs_exit_zero_and_exact_count(
    sample_task_dir: Path, tmp_path: Path, grading: TestResult
) -> None:
    result = run_task(
        sample_task_dir,
        llm=FakeLLM([text_response("Done.")]),
        sandbox=FakeSandbox([grading]),
        mode="loop",
        limits=_DEFAULT_LIMITS,
        workspaces_root=tmp_path / "workspaces",
    )

    assert result.outcome == "failed"


@pytest.mark.parametrize("mode", ["loop", "one-shot"])
def test_mode_selects_tools_and_system_prompt(
    sample_task_dir: Path, tmp_path: Path, mode: Mode
) -> None:
    llm = FakeLLM([text_response("Done.")])
    limits = RunLimits(
        max_iterations=7,
        max_test_runs=3,
        max_file_chars=10_000,
        max_observation_chars=4_000,
    )

    run_task(
        sample_task_dir,
        llm=llm,
        sandbox=FakeSandbox([passing_test_result(passed=2)]),
        mode=mode,
        limits=limits,
        workspaces_root=tmp_path / "workspaces",
    )

    expected_tools = {"list_files", "read_file", "write_file"}
    if mode == "loop":
        expected_tools.add("run_tests")
    assert {tool.name for tool in llm.calls[0].tools} == expected_tools
    assert llm.calls[0].system == build_system_prompt(mode, max_iterations=7, max_test_runs=3)


@pytest.mark.parametrize(
    ("llm_script", "sandbox_script"),
    [
        ([RateLimitError("Too many requests")], []),
        ([tool_call_response("r1", "run_tests", {})], [SandboxError("Docker unavailable")]),
        ([text_response("Done.")], [SandboxError("Container failed")]),
    ],
    ids=["llm", "sandbox-in-agent", "sandbox-in-grading"],
)
def test_failing_record_does_not_replace_run_error(
    sample_task_dir: Path,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    llm_script: list[LLMResponse | BaseException],
    sandbox_script: list[TestResult | BaseException],
) -> None:
    run_error = next(
        item for item in [*llm_script, *sandbox_script] if isinstance(item, BaseException)
    )
    attempts: list[RunResult] = []

    def record(result: RunResult) -> None:
        attempts.append(result)
        raise PermissionError("C:/private/records.jsonl")

    with pytest.raises(type(run_error)) as exc_info:
        run_task(
            sample_task_dir,
            llm=FakeLLM(llm_script),
            sandbox=FakeSandbox(sandbox_script),
            mode="loop",
            limits=_DEFAULT_LIMITS,
            workspaces_root=tmp_path / "workspaces",
            record=record,
        )

    assert exc_info.value is run_error
    assert len(attempts) == 1
    assert "PermissionError" in caplog.text
    assert "private" not in caplog.text


def test_task_name_is_sanitized_in_log(
    sample_task_dir: Path, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    task_dir = sample_task_dir.rename(tmp_path / "bad\u202ename")
    caplog.set_level(logging.INFO, logger="coding_agent.runner")

    run_task(
        task_dir,
        llm=FakeLLM([text_response("Done.")]),
        sandbox=FakeSandbox([passing_test_result(passed=2)]),
        mode="loop",
        limits=_DEFAULT_LIMITS,
        workspaces_root=tmp_path / "workspaces",
    )

    assert "task=badname " in caplog.text
    assert "\u202e" not in caplog.text


def test_unexpected_error_records_nothing(sample_task_dir: Path, tmp_path: Path) -> None:
    error = RuntimeError("boom")
    recorded: list[RunResult] = []

    with pytest.raises(RuntimeError) as exc_info:
        run_task(
            sample_task_dir,
            llm=FakeLLM([error]),
            sandbox=FakeSandbox([]),
            mode="loop",
            limits=_DEFAULT_LIMITS,
            workspaces_root=tmp_path / "workspaces",
            record=recorded.append,
        )

    assert exc_info.value is error
    assert recorded == []
