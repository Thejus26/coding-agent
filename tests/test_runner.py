"""Offline tests for the single-task runner and program-side grading."""

from __future__ import annotations

import functools
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

from coding_agent.agent import build_system_prompt
from coding_agent.errors import ConfigError, RateLimitError, SandboxError, TaskError
from coding_agent.models import LLMResponse, TestResult
from coding_agent.runner import Mode, RunLimits, RunResult, append_record, run_task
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


_EXPECTED_RECORD_KEYS = {
    "timestamp",
    "run_id",
    "task",
    "mode",
    "model",
    "outcome",
    "stop_reason",
    "test_runs",
    "model_turns",
    "duration_seconds",
    "prompt_tokens",
    "completion_tokens",
}


def test_append_record_writes_exact_keys_and_creates_parent(
    sample_task_dir: Path, tmp_path: Path
) -> None:
    out_path = tmp_path / "nested" / "results" / "runs.jsonl"
    before = datetime.now(timezone.utc).replace(microsecond=0)
    result = run_task(
        sample_task_dir,
        llm=FakeLLM(
            [
                _write_solution("c1"),
                text_response("Done.", prompt_tokens=12, completion_tokens=3),
            ]
        ),
        sandbox=FakeSandbox([passing_test_result(passed=2)]),
        mode="loop",
        limits=_DEFAULT_LIMITS,
        workspaces_root=tmp_path / "workspaces",
        record=functools.partial(append_record, path=out_path, model="gemini-test"),
    )

    after = datetime.now(timezone.utc)
    lines = out_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    data = json.loads(lines[0])
    assert set(data.keys()) == _EXPECTED_RECORD_KEYS
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", data["timestamp"])
    assert data["run_id"] == result.run_id
    assert data["task"] == "sample task"
    assert data["mode"] == "loop"
    assert data["model"] == "gemini-test"
    assert data["outcome"] == "passed"
    assert data["stop_reason"] == "final_answer"
    assert data["test_runs"] == 0
    assert data["model_turns"] == 2
    assert data["prompt_tokens"] == 22
    assert data["completion_tokens"] == 8
    assert data["duration_seconds"] == result.duration_seconds
    stamp = datetime.strptime(data["timestamp"], "%Y-%m-%dT%H:%M:%SZ")
    assert before <= stamp.replace(tzinfo=timezone.utc) <= after


def test_append_record_missing_tokens_are_null(sample_task_dir: Path, tmp_path: Path) -> None:
    out_path = tmp_path / "runs.jsonl"
    run_task(
        sample_task_dir,
        llm=FakeLLM([text_response("Done.")]),
        sandbox=FakeSandbox([passing_test_result(passed=2)]),
        mode="one-shot",
        limits=_DEFAULT_LIMITS,
        workspaces_root=tmp_path / "workspaces",
        record=functools.partial(append_record, path=out_path, model="gemini-test"),
    )

    data = json.loads(out_path.read_text(encoding="utf-8").strip())
    assert data["prompt_tokens"] is None
    assert data["completion_tokens"] is None


def test_append_record_preserves_earlier_lines_byte_for_byte(
    sample_task_dir: Path, tmp_path: Path
) -> None:
    out_path = tmp_path / "runs.jsonl"
    recorder = functools.partial(append_record, path=out_path, model="gemini-test")

    run_task(
        sample_task_dir,
        llm=FakeLLM([text_response("First.")]),
        sandbox=FakeSandbox([passing_test_result(passed=2)]),
        mode="loop",
        limits=_DEFAULT_LIMITS,
        workspaces_root=tmp_path / "workspaces",
        record=recorder,
    )
    first_bytes = out_path.read_bytes()

    run_task(
        sample_task_dir,
        llm=FakeLLM([text_response("Second.")]),
        sandbox=FakeSandbox([failing_test_result(passed=0, failed=2)]),
        mode="loop",
        limits=_DEFAULT_LIMITS,
        workspaces_root=tmp_path / "workspaces",
        record=recorder,
    )
    all_bytes = out_path.read_bytes()
    assert all_bytes.startswith(first_bytes)
    assert len(all_bytes.splitlines()) == 2
    assert b"\r" not in all_bytes
    assert all_bytes.endswith(b"\n")


def test_append_record_covers_outcomes_and_max_iterations(
    sample_task_dir: Path, tmp_path: Path
) -> None:
    out_path = tmp_path / "runs.jsonl"
    recorder = functools.partial(append_record, path=out_path, model="gemini-test")

    # passed
    run_task(
        sample_task_dir,
        llm=FakeLLM([text_response("ok")]),
        sandbox=FakeSandbox([passing_test_result(passed=2)]),
        mode="loop",
        limits=_DEFAULT_LIMITS,
        workspaces_root=tmp_path / "workspaces",
        record=recorder,
    )
    # failed
    run_task(
        sample_task_dir,
        llm=FakeLLM([text_response("nope")]),
        sandbox=FakeSandbox([failing_test_result(passed=0, failed=2)]),
        mode="loop",
        limits=_DEFAULT_LIMITS,
        workspaces_root=tmp_path / "workspaces",
        record=recorder,
    )
    # error
    with pytest.raises(RateLimitError):
        run_task(
            sample_task_dir,
            llm=FakeLLM([RateLimitError("429")]),
            sandbox=FakeSandbox([]),
            mode="loop",
            limits=_DEFAULT_LIMITS,
            workspaces_root=tmp_path / "workspaces",
            record=recorder,
        )
    # max_iterations
    run_task(
        sample_task_dir,
        llm=FakeLLM([tool_call_response("c1", "list_files", {})]),
        sandbox=FakeSandbox([failing_test_result(passed=0, failed=2)]),
        mode="loop",
        limits=RunLimits(
            max_iterations=1,
            max_test_runs=5,
            max_file_chars=10_000,
            max_observation_chars=4_000,
        ),
        workspaces_root=tmp_path / "workspaces",
        record=recorder,
    )

    records = [json.loads(line) for line in out_path.read_text(encoding="utf-8").splitlines()]
    assert [(r["outcome"], r["stop_reason"]) for r in records] == [
        ("passed", "final_answer"),
        ("failed", "final_answer"),
        ("error", "llm_error"),
        ("failed", "max_iterations"),
    ]


def test_append_record_directory_path_raises_config_error_without_host_path(
    sample_task_dir: Path, tmp_path: Path
) -> None:
    folder = tmp_path / "is_a_folder"
    folder.mkdir()

    with pytest.raises(ConfigError) as exc_info:
        run_task(
            sample_task_dir,
            llm=FakeLLM([text_response("ok")]),
            sandbox=FakeSandbox([passing_test_result(passed=2)]),
            mode="loop",
            limits=_DEFAULT_LIMITS,
            workspaces_root=tmp_path / "workspaces",
            record=functools.partial(append_record, path=folder, model="gemini-test"),
        )

    # An exact message and a suppressed cause keep the OSError, and its path, out.
    assert str(exc_info.value) == "Could not write run record."
    assert exc_info.value.__cause__ is None
    assert exc_info.value.__suppress_context__


def _finished_result() -> RunResult:
    return RunResult(
        task="sample task",
        mode="loop",
        run_id="run-1",
        outcome="passed",
        stop_reason="final_answer",
        test_runs=1,
        model_turns=2,
        duration_seconds=1.5,
        prompt_tokens=None,
        completion_tokens=None,
        history=(),
    )


def test_append_record_parent_is_a_file_raises_config_error(tmp_path: Path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("x", encoding="utf-8")

    with pytest.raises(ConfigError) as exc_info:
        append_record(_finished_result(), blocker / "runs.jsonl", model="gemini-test")

    assert str(exc_info.value) == "Could not write run record."


def test_append_record_starts_new_line_after_a_partial_one(tmp_path: Path) -> None:
    out_path = tmp_path / "runs.jsonl"
    out_path.write_bytes(b'{"task":')

    append_record(_finished_result(), out_path, model="gemini-test")

    partial, last = out_path.read_bytes().splitlines()
    assert partial == b'{"task":'
    data = json.loads(last)
    assert data["run_id"] == "run-1"
    # A fixed non-zero value: a fake run can be too quick for the clock to measure.
    assert data["duration_seconds"] == 1.5


def test_append_record_excludes_history_file_contents_and_host_paths(
    sample_task_dir: Path, tmp_path: Path
) -> None:
    out_path = tmp_path / "runs.jsonl"
    secret_code = "def add(a: int, b: int) -> int:\n    return a + b  # UNIQUE_SECRET_MARKER\n"

    run_task(
        sample_task_dir,
        llm=FakeLLM(
            [
                _write_solution("c1", code=secret_code),
                text_response("UNIQUE_ASSISTANT_MARKER"),
            ]
        ),
        sandbox=FakeSandbox([passing_test_result(passed=2)]),
        mode="loop",
        limits=_DEFAULT_LIMITS,
        workspaces_root=tmp_path / "workspaces",
        record=functools.partial(append_record, path=out_path, model="gemini-test"),
    )

    raw = out_path.read_text(encoding="utf-8")
    assert "history" not in raw
    assert "UNIQUE_SECRET_MARKER" not in raw
    assert "UNIQUE_ASSISTANT_MARKER" not in raw
    # JSON doubles backslashes, so search for the escaped form of each host path.
    for host_path in (tmp_path, sample_task_dir):
        assert json.dumps(str(host_path))[1:-1] not in raw
