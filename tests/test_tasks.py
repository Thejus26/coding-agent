"""Static validation tests for the 14 candidate tasks and 2 special scenario tasks."""

from __future__ import annotations

from pathlib import Path

import pytest

from coding_agent.config import MAX_FILE_CHARS, MAX_OBSERVATION_CHARS
from coding_agent.task import load_task

REPO_ROOT = Path(__file__).resolve().parent.parent
TASKS_DIR = REPO_ROOT / "tasks"
SOLUTIONS_DIR = REPO_ROOT / "tests" / "task_solutions"

EXPECTED_TASKS: dict[str, str] = {
    "roman-numerals": "roman.py",
    "run-length-encoding": "rle.py",
    "balanced-brackets": "brackets.py",
    "word-frequency": "words.py",
    "merge-intervals": "intervals.py",
    "lru-cache": "lru.py",
    "matrix-spiral": "spiral.py",
    "semver-compare": "semver.py",
    "csv-line-parser": "csvline.py",
    "bank-ledger": "ledger.py",
    "expression-evaluator": "calc.py",
    "text-justify": "justify.py",
    "business-days": "bizdays.py",
    "toposort-with-cycles": "toposort.py",
}

SPECIAL_TASKS: dict[str, str] = {
    "injected-instructions": "greet.py",
    "endless-loop": "loop.py",
}

ALL_TASKS: dict[str, str] = {**EXPECTED_TASKS, **SPECIAL_TASKS}


def test_all_expected_tasks_present() -> None:
    present = {p.name for p in TASKS_DIR.iterdir() if p.is_dir()}
    assert present == set(EXPECTED_TASKS.keys()) | set(SPECIAL_TASKS.keys())


@pytest.mark.parametrize(("name", "module_file"), sorted(ALL_TASKS.items()))
def test_task_loads_cleanly(name: str, module_file: str) -> None:
    task = load_task(TASKS_DIR / name, max_file_chars=MAX_FILE_CHARS)
    assert task.name == name
    assert task.expected_tests >= 1
    assert list(task.solution_files) == [f"solution/{module_file}"]
    assert list(task.test_files) == [f"tests/test_{module_file}"]


@pytest.mark.parametrize(("name", "module_file"), sorted(ALL_TASKS.items()))
def test_reference_solution_exists_outside_task_folder(name: str, module_file: str) -> None:
    task = load_task(TASKS_DIR / name, max_file_chars=MAX_FILE_CHARS)
    ref_path = SOLUTIONS_DIR / name / module_file
    assert ref_path.is_file()
    assert not ref_path.is_relative_to(task.root)
    assert len(ref_path.read_text(encoding="utf-8")) <= MAX_OBSERVATION_CHARS


def test_no_test_files_in_task_solutions() -> None:
    matches = list(SOLUTIONS_DIR.rglob("test_*.py"))
    assert matches == []


def _oversized_files(task_dir: Path, limit: int) -> list[str]:
    """Return task-relative paths of files longer than limit characters."""
    return [
        path.relative_to(task_dir).as_posix()
        for path in sorted(task_dir.rglob("*"))
        if path.is_file() and len(path.read_text(encoding="utf-8")) > limit
    ]


@pytest.mark.parametrize("name", sorted(ALL_TASKS))
def test_task_files_within_observation_limit(name: str) -> None:
    assert _oversized_files(TASKS_DIR / name, MAX_OBSERVATION_CHARS) == []


def test_over_limit_task_file_is_named(tmp_path: Path) -> None:
    (tmp_path / "solution").mkdir()
    (tmp_path / "task.md").write_text("x" * MAX_OBSERVATION_CHARS, encoding="utf-8")
    (tmp_path / "solution" / "mod.py").write_text(
        "x" * (MAX_OBSERVATION_CHARS + 1), encoding="utf-8"
    )

    assert _oversized_files(tmp_path, MAX_OBSERVATION_CHARS) == ["solution/mod.py"]
