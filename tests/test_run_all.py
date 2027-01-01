"""Offline tests for scripts/run_all.py."""

from __future__ import annotations

import importlib.util
import json
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from coding_agent.config import Settings
from coding_agent.errors import ConfigError, LLMError, RateLimitError, SandboxError, TaskError
from coding_agent.runner import RunResult
from tests.fakes import FakeLLM, text_response

FAKE_KEY = "sk-batch-fake-key-123"
SCRIPT_PATH = Path(__file__).resolve().parent.parent / "scripts" / "run_all.py"
RESULTS = Path("data/results/exp.jsonl")
MODEL = "gemini-test"


def _load_run_all() -> ModuleType:
    spec = importlib.util.spec_from_file_location("run_all", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _make_settings() -> Settings:
    return Settings(llm_api_key=FAKE_KEY, llm_base_url="https://example.invalid/v1",
                    model_name=MODEL)  # fmt: skip


def _setup_tasks(tmp_path: Path, names: tuple[str, ...]) -> None:
    for name in names:
        task_dir = tmp_path / "tasks" / name
        (task_dir / "solution").mkdir(parents=True)
        (task_dir / "tests").mkdir(parents=True)
        (task_dir / "task.md").write_text("# Task\n", encoding="utf-8")
        (task_dir / "task.json").write_text('{"expected_tests": 1}', encoding="utf-8")
        (task_dir / "solution" / "sol.py").write_text("x = 1\n", encoding="utf-8")
        (task_dir / "tests" / "test_sol.py").write_text("def test_ok(): pass\n", encoding="utf-8")


def _record_line(task: str, mode: str, *, model: str = MODEL, outcome: str = "passed") -> bytes:
    record = {"task": task, "mode": mode, "model": model, "outcome": outcome}
    return json.dumps(record).encode("utf-8") + b"\n"


def _seed(*lines: bytes) -> None:
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    RESULTS.write_bytes(b"".join(lines))


class Batch:
    """The loaded script with fake settings, client, sandbox and run_task."""

    def __init__(self, module: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
        self.module = module
        self.ran: list[tuple[str, str]] = []
        self.clients_built = 0
        # One entry per run: an outcome to record, or an exception to raise.
        self.script: list[str | BaseException] = []
        monkeypatch.setattr(module, "load_settings", _make_settings)
        monkeypatch.setattr(module, "build_llm_client", self._build_client)
        monkeypatch.setattr(module, "DockerSandbox", lambda **kw: object())
        monkeypatch.setattr(module, "run_task", self._run_task)

    def _build_client(self, settings: Settings) -> FakeLLM:
        self.clients_built += 1
        return FakeLLM([])

    def _run_task(
        self, task_dir: Path, *, mode: str, record: Callable[[RunResult], None], **kw: Any
    ) -> RunResult:
        self.ran.append((task_dir.name, mode))
        step = self.script.pop(0) if self.script else "passed"
        if isinstance(step, BaseException):
            raise step
        result = RunResult(
            task=task_dir.name, mode=mode, run_id="r1", outcome=step,
            stop_reason="final_answer", test_runs=0, model_turns=1, duration_seconds=0.1,
            prompt_tokens=1, completion_tokens=1, history=(),
        )  # fmt: skip
        record(result)
        return result

    def main(self, *args: str) -> int:
        return int(self.module.main([*args, "--results", str(RESULTS)]))


@pytest.fixture
def batch(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Batch:
    _setup_tasks(tmp_path, ("task-a", "task-b"))
    monkeypatch.chdir(tmp_path)
    return Batch(_load_run_all(), monkeypatch)


def test_dry_run_calls_nothing(
    batch: Batch, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def _forbidden(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("dry run reached setup")

    for name in ("load_settings", "build_llm_client", "DockerSandbox", "run_task"):
        monkeypatch.setattr(batch.module, name, _forbidden)

    assert batch.main("task-a", "task-b", "--runs", "2", "--dry-run") == 0
    assert "Planned: 8" in capsys.readouterr().out
    assert not RESULTS.exists()


def test_help_says_dry_run_ignores_finished_runs(
    batch: Batch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert batch.main("--help") == 0
    assert "ignoring finished runs" in " ".join(capsys.readouterr().out.split())


def test_resume_counts_only_this_models_finished_runs(
    batch: Batch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _seed(
        b"\xef\xbb\xbf" + _record_line("task-a", "loop", outcome="failed"),
        _record_line("task-a", "loop", outcome="error"),
        _record_line("task-a", "loop", model="other-model"),
        b"{broken json\n",
        b"\xff\n",
        b"[1]\n",
        b"[" * 100_000 + b"\n",
    )

    assert batch.main("task-a", "--runs", "2") == 0
    captured = capsys.readouterr()

    assert batch.ran == [("task-a", "loop"), ("task-a", "one-shot"), ("task-a", "one-shot")]
    for line_no in (4, 5, 6, 7):
        assert f"skipped broken record on line {line_no}." in captured.err
    assert "Done: 3, Remaining: 0, Errors: 0" in captured.out
    assert FAKE_KEY not in captured.out + captured.err
    assert str(tmp_path) not in captured.out + captured.err


def test_repeated_names_are_planned_once(batch: Batch) -> None:
    assert batch.main("task-a", "task-a/", "--runs", "1") == 0
    assert batch.ran == [("task-a", "loop"), ("task-a", "one-shot")]


def test_trailing_separator_and_repeated_names_do_not_repeat_runs(batch: Batch) -> None:
    _seed(_record_line("task-a", "loop"), _record_line("task-a", "one-shot"))

    assert batch.main("task-a/", "task-a", "task-a\\", "--runs", "1") == 0
    assert batch.ran == []


@pytest.mark.parametrize("make_name", [str, lambda p: "..", lambda p: "tasks/task-a"])
def test_paths_are_refused_without_echo(
    batch: Batch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    make_name: Callable[[Path], str],
) -> None:
    assert batch.main(make_name(tmp_path / "tasks" / "task-a")) == 6
    assert str(tmp_path) not in capsys.readouterr().err
    assert batch.ran == []


def test_invalid_task_is_named_before_any_setup(
    batch: Batch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert batch.main("task-a", "no-such-task") == 6
    assert "no-such-task" in capsys.readouterr().err
    assert batch.clients_built == 0


@pytest.mark.parametrize("blocker", ["directory", "parent-is-a-file"])
def test_unusable_results_file_stops_before_the_client(
    batch: Batch, tmp_path: Path, capsys: pytest.CaptureFixture[str], blocker: str
) -> None:
    if blocker == "directory":
        RESULTS.mkdir(parents=True)
    else:
        RESULTS.parent.parent.mkdir()
        RESULTS.parent.write_text("not a folder", encoding="utf-8")

    assert batch.main("task-a") == 3
    assert batch.clients_built == 0
    assert batch.ran == []
    assert str(tmp_path) not in capsys.readouterr().err


_SECRET = f"C:\\secret {FAKE_KEY}"


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (RateLimitError(_SECRET), "Rate limit reached. Re-run the same command to resume."),
        (SandboxError(_SECRET), "Docker sandbox error."),
        (ConfigError(_SECRET), "failed to write results."),
        (TaskError(_SECRET), "invalid task folder: task-a"),
        (RuntimeError(_SECRET), "unexpected RuntimeError."),
    ],
)
def test_stop_rules_stop_after_one_run(
    batch: Batch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    error: BaseException,
    message: str,
) -> None:
    batch.script = [error]

    assert batch.main("task-a", "task-b", "--runs", "2") == 1
    captured = capsys.readouterr()

    assert len(batch.ran) == 1
    assert message in captured.err
    assert "Done: 0, Remaining: 8, Errors: 1" in captured.out
    output = captured.out + captured.err
    assert "secret" not in output
    assert FAKE_KEY not in output
    assert str(tmp_path) not in output


def test_three_llm_errors_in_a_row_stop_the_batch(
    batch: Batch, capsys: pytest.CaptureFixture[str]
) -> None:
    batch.script = [LLMError("500")] * 8

    assert batch.main("task-a", "task-b", "--runs", "2") == 1
    assert len(batch.ran) == 3
    assert "Done: 0, Remaining: 8, Errors: 3" in capsys.readouterr().out


def test_a_finished_run_resets_the_error_count(
    batch: Batch, capsys: pytest.CaptureFixture[str]
) -> None:
    error = LLMError("500")
    batch.script = [error, error, "passed", error, error, "failed"]

    assert batch.main("task-a", "--runs", "3") == 1
    assert len(batch.ran) == 6
    assert "Done: 2, Remaining: 4, Errors: 4" in capsys.readouterr().out


def test_ctrl_c_keeps_finished_records_and_resume_runs_the_rest(
    batch: Batch, capsys: pytest.CaptureFixture[str]
) -> None:
    batch.script = ["passed", KeyboardInterrupt()]

    assert batch.main("task-a", "--runs", "2") == 130
    assert "Done: 1, Remaining: 3, Errors: 0" in capsys.readouterr().out

    batch.ran.clear()
    assert batch.main("task-a", "--runs", "2") == 0
    assert batch.ran == [("task-a", "loop"), ("task-a", "one-shot"), ("task-a", "one-shot")]


def test_ctrl_c_during_setup_exits_cleanly(
    batch: Batch, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def _interrupt() -> Settings:
        raise KeyboardInterrupt

    monkeypatch.setattr(batch.module, "load_settings", _interrupt)

    assert batch.main("task-a") == 130
    assert "Re-run the same command to resume." in capsys.readouterr().err


def test_unknown_argument_is_not_echoed(
    batch: Batch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert batch.main(f"--runs={tmp_path}") == 2
    assert str(tmp_path) not in capsys.readouterr().err


class _FakeTime:
    def __init__(self) -> None:
        self.now = 100.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def test_pacing_with_fake_sleep() -> None:
    run_all = _load_run_all()
    time = _FakeTime()
    inner = FakeLLM([text_response("1"), text_response("2"), text_response("3")])
    paced = run_all.PacedLLMClient(inner, min_interval=4.5, sleep=time.sleep, clock=time.clock)

    paced.send([], [], "sys")
    time.now += 1.0
    paced.send([], [], "sys")
    time.now += 5.0
    paced.send([], [], "sys")

    assert time.sleeps == [3.5]


@pytest.mark.parametrize("first_reply", [text_response("1"), RateLimitError("429")])
def test_pacing_is_timed_from_the_end_of_a_slow_send(first_reply: Any) -> None:
    run_all = _load_run_all()
    time = _FakeTime()

    class _SlowLLM(FakeLLM):
        def send(self, *args: Any) -> Any:
            time.now += 10.0
            return super().send(*args)

    inner = _SlowLLM([first_reply, text_response("2")])
    paced = run_all.PacedLLMClient(inner, min_interval=4.5, sleep=time.sleep, clock=time.clock)

    if isinstance(first_reply, BaseException):
        with pytest.raises(RateLimitError):
            paced.send([], [], "sys")
    else:
        paced.send([], [], "sys")
    paced.send([], [], "sys")

    assert time.sleeps == [4.5]


def test_main_paces_the_client_it_hands_to_run_task(
    batch: Batch, monkeypatch: pytest.MonkeyPatch
) -> None:
    time = _FakeTime()
    replies = [text_response(str(i)) for i in range(4)]
    monkeypatch.setattr(batch.module, "build_llm_client", lambda s: FakeLLM(replies))

    def _run_task(task_dir: Path, *, llm: Any, **kw: Any) -> None:
        llm.send([], [], "sys")
        llm.send([], [], "sys")

    monkeypatch.setattr(batch.module, "run_task", _run_task)

    assert batch.module.main(["task-a", "--runs", "1"], sleep=time.sleep, clock=time.clock) == 0
    assert time.sleeps == [4.5] * 3
