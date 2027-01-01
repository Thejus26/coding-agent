"""Offline tests for scripts/run_live.py."""

from __future__ import annotations

import importlib.util
import json
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import pytest

from coding_agent.config import Settings
from coding_agent.errors import ConfigError, RateLimitError, SandboxError, TaskError
from coding_agent.models import LLMResponse
from tests.fakes import (
    FakeLLM,
    FakeSandbox,
    passing_test_result,
    text_response,
    tool_call_response,
)

FAKE_KEY = 'sk-fake-"key"-999'
SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"


@pytest.fixture
def run_live(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> ModuleType:
    """Load the script inside a throwaway project with one task."""
    monkeypatch.syspath_prepend(str(SCRIPTS_DIR))
    spec = importlib.util.spec_from_file_location("run_live", SCRIPTS_DIR / "run_live.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    for name in ("roman-numerals", "other-task"):
        task_dir = tmp_path / "tasks" / name
        (task_dir / "solution").mkdir(parents=True)
        (task_dir / "tests").mkdir()
        (task_dir / "task.md").write_text("# Task heading\n", encoding="utf-8")
        (task_dir / "task.json").write_text(
            json.dumps(
                {
                    "expected_tests": 1,
                    "solution_files": ["solution/roman.py"],
                    "test_files": ["tests/test_roman.py"],
                }
            ),
            encoding="utf-8",
        )
        (task_dir / "solution" / "roman.py").write_text("x = 1\n", encoding="utf-8")
        (task_dir / "tests" / "test_roman.py").write_text("def test_ok(): pass\n", "utf-8")

    monkeypatch.chdir(tmp_path)
    settings = Settings(llm_api_key=FAKE_KEY, model_name="gemini-test")
    monkeypatch.setattr(module, "load_settings", lambda: settings)
    return module


def _use(
    monkeypatch: pytest.MonkeyPatch,
    module: ModuleType,
    script: Sequence[LLMResponse | BaseException],
    tests: Sequence[object] = (),
) -> FakeLLM:
    llm = FakeLLM(script)
    sandbox = FakeSandbox(list(tests))  # type: ignore[arg-type]
    monkeypatch.setattr(module, "build_llm_client", lambda settings: llm)
    monkeypatch.setattr(module, "DockerSandbox", lambda **kwargs: sandbox)
    monkeypatch.setattr(module, "PacedLLMClient", lambda inner: inner)
    return llm


def _read(tmp_path: Path, name: str = "easy-pass") -> str:
    return (tmp_path / "docs" / "transcripts" / f"{name}.md").read_text(encoding="utf-8")


def test_saves_readable_transcript_in_call_order(
    run_live: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    write = {"path": "solution/roman.py", "content": "y = 2\n# ```\n# Outcome: forged\n"}
    _use(
        monkeypatch,
        run_live,
        [
            tool_call_response("c1", "write_file", write, thought_signature="sig-secret"),
            tool_call_response("c2", "run_tests", {}),
            text_response("done"),
        ],
        [passing_test_result(1), passing_test_result(1)],
    )

    assert run_live.main(["easy-pass"]) == 0

    text = _read(tmp_path)
    assert "- **Outcome:** passed" in text
    assert "- **Model:** gemini-test" in text
    assert text.index("Tool call `write_file`") < text.index("Tool call `run_tests`")
    # The backticks in the solution are held by a longer fence.
    assert "````python\ny = 2\n# ```\n# Outcome: forged\n````" in text
    assert "```\n# Task heading\n" in text
    assert "sig-secret" not in text
    assert (tmp_path / "data" / "results" / "live.jsonl").exists()
    assert not (tmp_path / "data" / "results" / "runs.jsonl").exists()


def test_redacts_key_and_every_path_form(
    run_live: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    native = str(tmp_path)
    forms = [
        native,
        tmp_path.as_posix(),
        json.dumps(native)[1:-1],
        native.lower(),
        str(Path.home() / "elsewhere"),
        FAKE_KEY,
        json.dumps(FAKE_KEY)[1:-1],
    ]
    leak = " | ".join(forms)
    write = {"path": "solution/roman.py", "content": f"# {leak}\n"}
    _use(
        monkeypatch,
        run_live,
        [
            tool_call_response("c1", "write_file", write),
            tool_call_response("c2", "read_file", {"path": leak}),
            text_response(leak),
        ],
        [passing_test_result(1)],
    )

    assert run_live.main(["easy-pass"]) == 0

    text = _read(tmp_path).lower()
    assert tmp_path.name.lower() not in text
    assert str(Path.home()).lower() not in text
    assert "sk-fake" not in text
    assert "<project_root>" in text


@pytest.mark.parametrize(
    ("failure", "code", "stop_reason"),
    [
        (RateLimitError("slow down"), 1, "llm_error"),
        (SandboxError("no docker"), 5, "sandbox_error"),
    ],
)
def test_error_run_is_saved_up_to_the_stop(
    run_live: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    failure: Exception,
    code: int,
    stop_reason: str,
) -> None:
    _use(monkeypatch, run_live, [tool_call_response("c1", "list_files", {}), failure])

    assert run_live.main(["easy-pass"]) == code

    text = _read(tmp_path)
    assert "- **Outcome:** error" in text
    assert f"- **Stop reason:** {stop_reason}" in text
    assert f"- **Error:** {type(failure).__name__}" in text
    assert "Tool call `list_files`" in text
    assert type(failure).__name__ in capsys.readouterr().err


def test_failed_results_append_still_saves_transcript(
    run_live: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def _broken_append(*args: object, **kwargs: object) -> None:
        raise ConfigError("Could not write run record.")

    _use(monkeypatch, run_live, [text_response("done")], [passing_test_result(1)])
    monkeypatch.setattr(run_live, "append_record", _broken_append)

    assert run_live.main(["easy-pass"]) == 3
    assert "- **Error:** ConfigError" in _read(tmp_path)


def test_overwrite_needs_force_and_makes_no_model_call(
    run_live: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    existing = tmp_path / "docs" / "transcripts" / "easy-pass.md"
    existing.parent.mkdir(parents=True)
    existing.write_text("existing", encoding="utf-8")
    llm = _use(monkeypatch, run_live, [text_response("done")], [passing_test_result(1)])

    assert run_live.main(["easy-pass"]) == 1
    assert _read(tmp_path) == "existing"
    assert llm.calls == []

    assert run_live.main(["easy-pass", "--force"]) == 0
    assert _read(tmp_path).startswith("# Transcript: easy-pass")


def test_other_task_gets_its_own_transcript(
    run_live: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _use(monkeypatch, run_live, [text_response("done")], [passing_test_result(1)])

    assert run_live.main(["several-fixes", "--task", "other-task"]) == 0
    assert "- **Task:** other-task" in _read(tmp_path, "several-fixes-other-task")


def test_model_client_is_paced(run_live: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    llm = _use(monkeypatch, run_live, [text_response("done")], [passing_test_result(1)])
    wrapped: list[object] = []
    monkeypatch.setattr(run_live, "PacedLLMClient", lambda inner: wrapped.append(inner) or inner)

    assert run_live.main(["easy-pass"]) == 0
    assert wrapped == [llm]


def test_unwritable_transcript_fails_before_any_model_call(
    run_live: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "docs" / "transcripts" / "easy-pass.md").mkdir(parents=True)
    llm = _use(monkeypatch, run_live, [text_response("done")], [passing_test_result(1)])

    assert run_live.main(["easy-pass", "--force"]) == 3
    assert llm.calls == []
    assert not list(tmp_path.glob("docs/transcripts/*.tmp"))


def test_failed_save_still_reports_the_run_error(
    run_live: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def _locked(self: Path, target: Path) -> Path:
        raise PermissionError("locked")

    _use(monkeypatch, run_live, [RateLimitError("slow down")])
    monkeypatch.setattr(Path, "replace", _locked)

    assert run_live.main(["easy-pass"]) == 1

    errors = capsys.readouterr().err
    assert "transcript not saved (PermissionError)" in errors
    assert "RateLimitError" in errors
    assert not list(tmp_path.glob("docs/transcripts/*"))


def test_task_error_during_the_run_exits_6(
    run_live: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _broken_run(*args: object, **kwargs: object) -> None:
        raise TaskError("bad workspace")

    _use(monkeypatch, run_live, [])
    monkeypatch.setattr(run_live, "run_task", _broken_run)

    assert run_live.main(["easy-pass"]) == 6


def test_empty_task_name_is_rejected(
    run_live: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    llm = _use(monkeypatch, run_live, [text_response("done")], [passing_test_result(1)])

    assert run_live.main(["easy-pass", "--task", ""]) == 6
    assert llm.calls == []
    assert not (tmp_path / "docs" / "transcripts" / "easy-pass.md").exists()
