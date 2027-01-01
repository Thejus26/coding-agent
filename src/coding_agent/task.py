"""Task loader: reads and validates a task folder before calling the model."""

from __future__ import annotations

import json
import stat
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

from coding_agent.errors import TaskError

_SHADOWING_NAMES = frozenset({"pytest.py", "conftest.py", "_pytest.py"})
_MAX_UTF8_BYTES_PER_CHAR = 4
_UTF8_BOM_BYTES = 3

_T = TypeVar("_T")


@dataclass(frozen=True)
class Task:
    """Validated task definition loaded from a task folder."""

    name: str
    root: Path
    description: str
    expected_tests: int
    solution_files: tuple[str, ...]
    test_files: tuple[str, ...]


def _attempt(
    operation: Callable[[], _T],
    message: str,
    errors: tuple[type[Exception], ...] = (OSError,),
) -> _T:
    """Run operation, turning the listed errors into a TaskError with a fixed message.

    The TaskError is raised after the except block, so the original exception (which can
    hold a host path or file contents) is not attached as its cause or context.
    """
    try:
        return operation()
    except errors:
        pass
    raise TaskError(message)


def _is_link(path: Path) -> bool:
    """Return True if path is a symlink or a Windows junction/reparse point."""
    st = _attempt(path.lstat, "Task entry could not be inspected.")
    if stat.S_ISLNK(st.st_mode):
        return True
    attributes = getattr(st, "st_file_attributes", 0)
    return bool(attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def _list_dir(directory: Path, rel: str) -> list[Path]:
    """List a task directory; rel is its task-relative path, "." for the task folder."""
    message = (
        "Task folder could not be read."
        if rel == "."
        else f"Task directory could not be read: {rel}"
    )
    return _attempt(lambda: list(directory.iterdir()), message)


def _is_file(path: Path, rel: str) -> bool:
    """Return True if path is a regular file."""
    return _attempt(path.is_file, f"Task entry could not be inspected: {rel}")


def _is_dir(path: Path, rel: str) -> bool:
    """Return True if path is a directory."""
    return _attempt(path.is_dir, f"Task entry could not be inspected: {rel}")


def _check_no_links(root: Path) -> None:
    """Raise TaskError if root or any entry inside it is a symlink or junction."""
    if _is_link(root):
        raise TaskError("Task folder must not be a symlink or junction.")

    pending: list[Path] = [root]
    while pending:
        current = pending.pop()
        for entry in _list_dir(current, current.relative_to(root).as_posix()):
            rel = entry.relative_to(root).as_posix()
            if _is_link(entry):
                raise TaskError(f"Task contains a symlink or junction: {rel}")
            if _is_dir(entry, rel):
                pending.append(entry)


def _read_text_file(path: Path, rel_path: str, max_file_chars: int) -> str:
    """Read a UTF-8 text file (BOM allowed) with bounded size and no NUL bytes."""
    max_bytes = max_file_chars * _MAX_UTF8_BYTES_PER_CHAR + _UTF8_BOM_BYTES + 1

    def read_bounded() -> bytes:
        with path.open("rb") as fh:
            return fh.read(max_bytes)

    raw = _attempt(read_bounded, f"Task file could not be read: {rel_path}")

    if len(raw) >= max_bytes:
        raise TaskError(f"Task file exceeds maximum size: {rel_path}")

    text = _attempt(
        lambda: raw.decode("utf-8-sig"),
        f"Task file is not valid UTF-8: {rel_path}",
        (UnicodeDecodeError,),
    )

    if len(text) > max_file_chars:
        raise TaskError(f"Task file exceeds maximum size: {rel_path}")

    if "\x00" in text:
        raise TaskError(f"Task file contains a NUL byte: {rel_path}")

    return text


def _parse_expected_tests(raw_json: str) -> int:
    """Parse task.json and validate that expected_tests is a positive integer."""
    # ValueError covers bad JSON and over-long integers; deep nesting raises RecursionError.
    data = _attempt(
        lambda: json.loads(raw_json),
        "Task file is not valid JSON: task.json",
        (ValueError, RecursionError),
    )

    if not isinstance(data, dict):
        raise TaskError("Task metadata must be a JSON object: task.json")

    expected = data.get("expected_tests")
    if isinstance(expected, bool) or not isinstance(expected, int) or expected <= 0:
        raise TaskError("Task expected_tests must be a positive integer: task.json")

    return expected


def load_task(path: Path, *, max_file_chars: int) -> Task:
    """Load and validate a task folder into an immutable Task."""
    if not _attempt(path.exists, "Task folder could not be inspected."):
        raise TaskError("Task folder is missing.")

    if not _attempt(path.is_dir, "Task folder could not be inspected."):
        raise TaskError("Task path is not a directory.")

    # Check links on the path as given: resolving first would follow a linked task folder.
    _check_no_links(path)

    # "." and ".." have no usable folder name until resolved.
    root = _attempt(path.resolve, "Task folder could not be inspected.")

    task_md = root / "task.md"
    if not _is_file(task_md, "task.md"):
        raise TaskError("Missing required file: task.md")

    task_json = root / "task.json"
    if not _is_file(task_json, "task.json"):
        raise TaskError("Missing required file: task.json")

    solution_dir = root / "solution"
    if not _is_dir(solution_dir, "solution"):
        raise TaskError("Missing required directory: solution")

    tests_dir = root / "tests"
    if not _is_dir(tests_dir, "tests"):
        raise TaskError("Missing required directory: tests")

    description = _read_text_file(task_md, "task.md", max_file_chars)
    # The agent rejects a blank prompt with ValueError; report it as a bad task instead.
    if not description.strip():
        raise TaskError("Task description is empty: task.md")
    metadata_text = _read_text_file(task_json, "task.json", max_file_chars)
    expected_tests = _parse_expected_tests(metadata_text)

    solution_files: list[str] = []
    for entry in _list_dir(solution_dir, "solution"):
        rel = f"solution/{entry.name}"
        if entry.suffix == ".py" and _is_file(entry, rel):
            # Casefold because Windows file names are case-insensitive.
            if entry.name.casefold() in _SHADOWING_NAMES:
                raise TaskError(f"Solution file shadows a test tool: {rel}")
            _read_text_file(entry, rel, max_file_chars)
            solution_files.append(rel)

    if not solution_files:
        raise TaskError("No Python starter files found in: solution")

    test_files: list[str] = []
    for entry in _list_dir(tests_dir, "tests"):
        rel = f"tests/{entry.name}"
        if entry.name.startswith("test_") and entry.suffix == ".py" and _is_file(entry, rel):
            _read_text_file(entry, rel, max_file_chars)
            test_files.append(rel)

    if not test_files:
        raise TaskError("No test files found in: tests")

    return Task(
        name=root.name,
        root=root,
        description=description,
        expected_tests=expected_tests,
        solution_files=tuple(sorted(solution_files)),
        test_files=tuple(sorted(test_files)),
    )
