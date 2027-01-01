"""Offline tests for the coding_agent CLI."""

from __future__ import annotations

import io
import json
import logging
import runpy
from collections.abc import Iterator
from contextlib import redirect_stderr
from pathlib import Path
from typing import Any

import pytest

from coding_agent import cli
from coding_agent.config import (
    MAX_FILE_CHARS,
    MAX_OBSERVATION_CHARS,
    SANDBOX_CPUS,
    SANDBOX_MEMORY,
    SANDBOX_OUTPUT_LIMIT_BYTES,
    SANDBOX_PIDS_LIMIT,
    Settings,
)
from coding_agent.errors import ConfigError, LLMError, SandboxError, TaskError
from coding_agent.runner import Mode, Outcome, RunLimits, RunResult, StopReason

FAKE_KEY = "sk-fake-secret-key-12345"
SECRET_PATH = "/abs/secret/path/that/must/not/appear"
FAKE_LLM = object()


def _make_settings() -> Settings:
    # Distinct values, so a swapped or dropped setting is visible in the assertions.
    return Settings(
        llm_api_key=FAKE_KEY,
        llm_base_url="https://example.invalid/v1",
        model_name="gemini-test",
        max_iterations=11,
        max_test_runs=4,
        test_timeout_seconds=37,
        sandbox_image="test-image:1",
    )


def _make_result(
    *,
    outcome: Outcome = "passed",
    stop_reason: StopReason = "final_answer",
    mode: Mode = "loop",
    test_runs: int = 2,
    model_turns: int = 3,
) -> RunResult:
    return RunResult(
        task="roman-numerals",
        mode=mode,
        run_id="run-001",
        outcome=outcome,
        stop_reason=stop_reason,
        test_runs=test_runs,
        model_turns=model_turns,
        duration_seconds=1.25,
        prompt_tokens=100,
        completion_tokens=50,
        history=(),
    )


class _FakeSandbox:
    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs


def _patch_setup(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fake everything that needs a key, the network, or Docker."""
    monkeypatch.setattr(cli, "load_settings", _make_settings)
    monkeypatch.setattr(cli, "build_llm_client", lambda settings: FAKE_LLM)
    monkeypatch.setattr(cli, "DockerSandbox", _FakeSandbox)


def _patch_happy_path(
    monkeypatch: pytest.MonkeyPatch, *, result: RunResult | None = None
) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []
    chosen_result = result or _make_result()
    _patch_setup(monkeypatch)

    def _fake_run_task(task_dir: Path, **kwargs: Any) -> RunResult:
        calls.append({"task_dir": task_dir, **kwargs})
        logging.getLogger("coding_agent.fake").info("info-line")
        logging.getLogger("coding_agent.fake").debug("debug-line")
        kwargs["record"](chosen_result)
        return chosen_result

    monkeypatch.setattr(cli, "run_task", _fake_run_task)
    return calls


@pytest.fixture(autouse=True)
def _isolate(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    """Run each test in its own folder and restore the logger levels it changes."""
    monkeypatch.chdir(tmp_path)
    loggers = [logging.getLogger(name) for name in ("coding_agent", "httpx", "httpcore")]
    old_levels = [logger.level for logger in loggers]
    for logger in loggers:
        logger.setLevel(logging.NOTSET)
    yield
    for logger, level in zip(loggers, old_levels, strict=True):
        logger.setLevel(level)


@pytest.mark.parametrize("mode", ["loop", "one-shot"])
def test_cli_runs_both_modes_and_prints_summary(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    mode: Mode,
) -> None:
    project_dir = tmp_path / "project with spaces"
    project_dir.mkdir()
    monkeypatch.chdir(project_dir)
    calls = _patch_happy_path(
        monkeypatch, result=_make_result(mode=mode, test_runs=1, model_turns=2)
    )

    code = cli.main(["tasks/roman-numerals", "--mode", mode])
    captured = capsys.readouterr()

    assert code == 0
    assert calls[0]["mode"] == mode
    assert captured.out == (
        "Outcome: passed\n"
        "Test runs: 1\n"
        "Model turns: 2\n"
        f"Workspace: {Path('data/workspaces/run-001')}\n"
    )
    assert captured.err == ""
    assert FAKE_KEY not in captured.out
    assert str(project_dir) not in captured.out


def test_cli_wires_settings_and_defaults(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    calls = _patch_happy_path(monkeypatch)

    assert cli.main(["tasks/roman-numerals"]) == 0

    call = calls[0]
    assert call["task_dir"] == Path("tasks/roman-numerals")
    assert call["mode"] == "loop"
    assert call["llm"] is FAKE_LLM
    assert call["workspaces_root"] == Path("data/workspaces")
    assert call["limits"] == RunLimits(
        max_iterations=11,
        max_test_runs=4,
        max_file_chars=MAX_FILE_CHARS,
        max_observation_chars=MAX_OBSERVATION_CHARS,
    )
    assert call["sandbox"].kwargs == {
        "image": "test-image:1",
        "timeout_seconds": 37,
        "memory": SANDBOX_MEMORY,
        "cpus": SANDBOX_CPUS,
        "pids_limit": SANDBOX_PIDS_LIMIT,
        "output_limit_bytes": SANDBOX_OUTPUT_LIMIT_BYTES,
    }
    assert (tmp_path / "data" / "results" / "runs.jsonl").is_file()


def test_workspace_outside_project_shows_only_run_id(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    project_dir = tmp_path / "project"
    project_dir.mkdir()
    monkeypatch.chdir(project_dir)

    assert cli._workspace_display(tmp_path / "outside", "run-001") == "run-001"


@pytest.mark.parametrize(
    ("outcome", "stop_reason", "expected_code"),
    [
        ("passed", "max_iterations", 0),
        ("failed", "final_answer", 4),
        ("failed", "max_iterations", 4),
    ],
)
def test_cli_exit_code_follows_grading(
    monkeypatch: pytest.MonkeyPatch,
    outcome: Outcome,
    stop_reason: StopReason,
    expected_code: int,
) -> None:
    _patch_happy_path(monkeypatch, result=_make_result(outcome=outcome, stop_reason=stop_reason))

    assert cli.main(["tasks/roman-numerals"]) == expected_code


def test_cli_custom_results_path_does_not_write_default(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _patch_happy_path(monkeypatch)
    custom_results = tmp_path / "custom" / "out.jsonl"

    code = cli.main(["tasks/roman-numerals", "--results", str(custom_results)])

    assert code == 0
    assert not (tmp_path / "data" / "results" / "runs.jsonl").exists()
    record = json.loads(custom_results.read_text(encoding="utf-8"))
    assert record["model"] == "gemini-test"
    assert record["outcome"] == "passed"


def test_cli_unwritable_results_path_stops_before_the_run(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    calls = _patch_happy_path(monkeypatch)
    folder = tmp_path / "results-folder"
    folder.mkdir()

    assert cli.main(["tasks/roman-numerals", "--results", str(folder)]) == 3
    assert calls == []


def test_cli_failed_record_write_returns_three(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_happy_path(monkeypatch)

    def _raise_write(*args: Any, **kwargs: Any) -> None:
        raise ConfigError("cannot write")

    monkeypatch.setattr(cli, "append_record", _raise_write)

    assert cli.main(["tasks/roman-numerals"]) == 3


@pytest.mark.parametrize(
    ("verbosity_flags", "shows_info", "shows_debug"),
    [([], False, False), (["-v"], True, False), (["-vv"], True, True)],
)
def test_cli_verbosity_controls_stderr_and_quiets_http_loggers(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    verbosity_flags: list[str],
    shows_info: bool,
    shows_debug: bool,
) -> None:
    _patch_happy_path(monkeypatch)

    assert cli.main(["tasks/roman-numerals", *verbosity_flags]) == 0
    captured = capsys.readouterr()

    assert ("info-line" in captured.err) is shows_info
    assert ("debug-line" in captured.err) is shows_debug
    assert "-line" not in captured.out
    assert logging.getLogger("httpx").level == logging.WARNING
    assert logging.getLogger("httpcore").level == logging.WARNING


def test_cli_each_call_logs_to_the_current_stderr(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_happy_path(monkeypatch)
    first, second = io.StringIO(), io.StringIO()

    for stream in (first, second):
        with redirect_stderr(stream):
            assert cli.main(["tasks/roman-numerals", "-v"]) == 0

    assert first.getvalue().count("info-line") == 1
    assert second.getvalue().count("info-line") == 1


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["tasks/x", SECRET_PATH],
        ["tasks/x", "--mode", SECRET_PATH],
        ["tasks/x", f"--unknown={SECRET_PATH}"],
    ],
)
def test_cli_usage_errors_return_two_without_echoing_arguments(
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
) -> None:
    code = cli.main(argv)
    captured = capsys.readouterr()

    assert code == 2
    assert captured.err == "Error: invalid arguments.\n"
    assert captured.out == ""


def test_cli_help_returns_zero() -> None:
    assert cli.main(["--help"]) == 0


@pytest.mark.parametrize(
    ("error", "expected_code", "expected_line"),
    [
        (ConfigError, 3, "Error: configuration or results file error."),
        (SandboxError, 5, "Error: Docker sandbox error."),
        (TaskError, 6, "Error: invalid task folder."),
        (LLMError, 1, "Error: LLM request failed."),
        (KeyboardInterrupt, 130, "Error: interrupted."),
        (RuntimeError, 1, "Error: unexpected RuntimeError."),
    ],
)
def test_cli_run_errors_print_one_fixed_line(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    error: type[BaseException],
    expected_code: int,
    expected_line: str,
) -> None:
    _patch_setup(monkeypatch)

    def _raise(*args: Any, **kwargs: Any) -> RunResult:
        raise error(f"{SECRET_PATH} {FAKE_KEY}")

    monkeypatch.setattr(cli, "run_task", _raise)

    code = cli.main(["tasks/roman-numerals"])
    captured = capsys.readouterr()

    assert code == expected_code
    assert captured.err == f"{expected_line}\n"
    assert captured.out == ""


@pytest.mark.parametrize(
    ("target", "error", "expected_code"),
    [("load_settings", ConfigError, 3), ("DockerSandbox", SandboxError, 5)],
)
def test_cli_setup_errors_come_before_the_task_is_read(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    target: str,
    error: type[Exception],
    expected_code: int,
) -> None:
    _patch_setup(monkeypatch)

    def _raise(*args: Any, **kwargs: Any) -> Any:
        raise error(f"{SECRET_PATH} {FAKE_KEY}")

    monkeypatch.setattr(cli, target, _raise)

    # The task folder does not exist, so reaching load_task would give 6 instead.
    code = cli.main(["tasks/does-not-exist"])
    captured = capsys.readouterr()

    assert code == expected_code
    assert SECRET_PATH not in captured.err
    assert FAKE_KEY not in captured.err


def test_cli_blank_task_description_returns_six(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _patch_setup(monkeypatch)
    task = tmp_path / "blank-task"
    (task / "solution").mkdir(parents=True)
    (task / "tests").mkdir()
    (task / "task.md").write_text(" \n", encoding="utf-8")
    (task / "task.json").write_text('{"expected_tests": 1}', encoding="utf-8")
    (task / "solution" / "answer.py").write_text("x = 0\n", encoding="utf-8")
    (task / "tests" / "test_answer.py").write_text("def test_x(): pass\n", encoding="utf-8")

    assert cli.main([str(task)]) == 6


def test_module_entry_point_exits_with_main_result(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "main", lambda: 4)

    with pytest.raises(SystemExit) as exit_info:
        runpy.run_module("coding_agent", run_name="__main__")

    assert exit_info.value.code == 4
