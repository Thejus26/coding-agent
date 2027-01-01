"""Tests for coding_agent.task."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import FrozenInstanceError
from pathlib import Path
from typing import Any

import pytest

from coding_agent.config import MAX_FILE_CHARS
from coding_agent.errors import TaskError
from coding_agent.task import Task, load_task


def _assert_no_abs_path(exc: TaskError, path: Path) -> None:
    # str(OSError) doubles backslashes on Windows, so normalise before comparing.
    msg = str(exc).replace("\\\\", "\\").replace("\\", "/")
    for candidate in (path, path.resolve(), path.parent):
        assert candidate.as_posix() not in msg


def _make_dir_link(link: Path, target: Path) -> None:
    """Create a junction on Windows (needs no extra rights), else a symlink."""
    if sys.platform == "win32":
        cmd_exe = os.environ.get("COMSPEC", r"C:\Windows\System32\cmd.exe")
        subprocess.run(  # noqa: S603
            [cmd_exe, "/c", "mklink", "/J", str(link), str(target)],
            check=True,
            capture_output=True,
        )
    else:
        os.symlink(target, link)


def test_path_leak_helper_catches_oserror_text(tmp_path: Path) -> None:
    leaked = TaskError(str(PermissionError(13, "denied", str(tmp_path / "task.md"))))
    with pytest.raises(AssertionError):
        _assert_no_abs_path(leaked, tmp_path)


def test_load_sample_task(sample_task_dir: Path) -> None:
    task = load_task(sample_task_dir, max_file_chars=MAX_FILE_CHARS)

    assert isinstance(task, Task)
    assert task.name == sample_task_dir.name
    assert task.root == sample_task_dir
    assert "Add Numbers" in task.description
    assert task.expected_tests == 2
    assert task.solution_files == ("solution/app.py",)
    assert task.test_files == ("tests/test_app.py",)


def test_missing_folder(tmp_path: Path) -> None:
    missing = tmp_path / "does-not-exist"
    with pytest.raises(TaskError) as exc_info:
        load_task(missing, max_file_chars=MAX_FILE_CHARS)
    _assert_no_abs_path(exc_info.value, missing)


def test_path_is_a_file(tmp_path: Path) -> None:
    file_path = tmp_path / "not-a-dir"
    file_path.write_text("hi", encoding="utf-8")
    with pytest.raises(TaskError) as exc_info:
        load_task(file_path, max_file_chars=MAX_FILE_CHARS)
    assert str(exc_info.value) == "Task path is not a directory."
    _assert_no_abs_path(exc_info.value, file_path)


@pytest.mark.parametrize(
    "missing_rel",
    ["task.md", "task.json", "solution", "tests"],
)
def test_missing_required_parts(sample_task_dir: Path, missing_rel: str) -> None:
    target = sample_task_dir / missing_rel
    if target.is_dir():
        for child in target.iterdir():
            child.unlink()
        target.rmdir()
    else:
        target.unlink()

    with pytest.raises(TaskError) as exc_info:
        load_task(sample_task_dir, max_file_chars=MAX_FILE_CHARS)
    assert missing_rel in str(exc_info.value)
    _assert_no_abs_path(exc_info.value, sample_task_dir)


def test_empty_solution_dir(sample_task_dir: Path) -> None:
    (sample_task_dir / "solution" / "app.py").unlink()
    with pytest.raises(TaskError) as exc_info:
        load_task(sample_task_dir, max_file_chars=MAX_FILE_CHARS)
    assert "solution" in str(exc_info.value)
    _assert_no_abs_path(exc_info.value, sample_task_dir)


def test_empty_tests_dir(sample_task_dir: Path) -> None:
    (sample_task_dir / "tests" / "test_app.py").unlink()
    with pytest.raises(TaskError) as exc_info:
        load_task(sample_task_dir, max_file_chars=MAX_FILE_CHARS)
    assert "tests" in str(exc_info.value)
    _assert_no_abs_path(exc_info.value, sample_task_dir)


def test_bad_json(sample_task_dir: Path) -> None:
    (sample_task_dir / "task.json").write_text("{bad json", encoding="utf-8")
    with pytest.raises(TaskError) as exc_info:
        load_task(sample_task_dir, max_file_chars=MAX_FILE_CHARS)
    assert "task.json" in str(exc_info.value)
    _assert_no_abs_path(exc_info.value, sample_task_dir)


def test_non_object_json(sample_task_dir: Path) -> None:
    (sample_task_dir / "task.json").write_text(json.dumps([1, 2, 3]), encoding="utf-8")
    with pytest.raises(TaskError) as exc_info:
        load_task(sample_task_dir, max_file_chars=MAX_FILE_CHARS)
    assert "task.json" in str(exc_info.value)
    _assert_no_abs_path(exc_info.value, sample_task_dir)


@pytest.mark.parametrize("bad_value", [0, -1, "3", 2.5, True, None])
def test_invalid_expected_tests(sample_task_dir: Path, bad_value: Any) -> None:
    (sample_task_dir / "task.json").write_text(
        json.dumps({"expected_tests": bad_value}),
        encoding="utf-8",
    )
    with pytest.raises(TaskError) as exc_info:
        load_task(sample_task_dir, max_file_chars=MAX_FILE_CHARS)
    assert "task.json" in str(exc_info.value)
    _assert_no_abs_path(exc_info.value, sample_task_dir)


def test_oversized_task_md(sample_task_dir: Path) -> None:
    (sample_task_dir / "task.md").write_text("x" * 200, encoding="utf-8")
    with pytest.raises(TaskError) as exc_info:
        load_task(sample_task_dir, max_file_chars=100)
    assert "task.md" in str(exc_info.value)
    _assert_no_abs_path(exc_info.value, sample_task_dir)


@pytest.mark.parametrize("text", ["", "  \n\t\n"])
def test_blank_task_md_rejected(sample_task_dir: Path, text: str) -> None:
    (sample_task_dir / "task.md").write_text(text, encoding="utf-8")
    with pytest.raises(TaskError) as exc_info:
        load_task(sample_task_dir, max_file_chars=MAX_FILE_CHARS)
    assert "task.md" in str(exc_info.value)
    _assert_no_abs_path(exc_info.value, sample_task_dir)


def test_binary_file_rejected(sample_task_dir: Path) -> None:
    (sample_task_dir / "solution" / "app.py").write_bytes(b"\xff\xfe\xfd")
    with pytest.raises(TaskError) as exc_info:
        load_task(sample_task_dir, max_file_chars=MAX_FILE_CHARS)
    assert "solution/app.py" in str(exc_info.value)
    _assert_no_abs_path(exc_info.value, sample_task_dir)


def test_nul_byte_rejected(sample_task_dir: Path) -> None:
    (sample_task_dir / "solution" / "app.py").write_bytes(b"def f():\x00 pass\n")
    with pytest.raises(TaskError) as exc_info:
        load_task(sample_task_dir, max_file_chars=MAX_FILE_CHARS)
    assert "solution/app.py" in str(exc_info.value)
    _assert_no_abs_path(exc_info.value, sample_task_dir)


def test_utf8_bom_accepted_and_removed(sample_task_dir: Path) -> None:
    (sample_task_dir / "task.md").write_bytes(b"\xef\xbb\xbf# Title\n")
    task = load_task(sample_task_dir, max_file_chars=MAX_FILE_CHARS)
    assert task.description == "# Title\n"
    assert not task.description.startswith("\ufeff")


@pytest.mark.parametrize("shadow_name", ["pytest.py", "conftest.py", "_pytest.py"])
def test_shadowing_solution_file_rejected(sample_task_dir: Path, shadow_name: str) -> None:
    (sample_task_dir / "solution" / shadow_name).write_text("", encoding="utf-8")
    with pytest.raises(TaskError) as exc_info:
        load_task(sample_task_dir, max_file_chars=MAX_FILE_CHARS)
    assert f"solution/{shadow_name}" in str(exc_info.value)
    _assert_no_abs_path(exc_info.value, sample_task_dir)


def test_stray_files_ignored(sample_task_dir: Path) -> None:
    (sample_task_dir / "__pycache__").mkdir()
    (sample_task_dir / "__pycache__" / "junk.pyc").write_bytes(b"pyc")
    (sample_task_dir / "tests" / "conftest.py").write_text("", encoding="utf-8")
    (sample_task_dir / "tests" / "__init__.py").write_text("", encoding="utf-8")
    (sample_task_dir / "solution" / "sub").mkdir()
    (sample_task_dir / "solution" / "sub" / "nested.py").write_text("", encoding="utf-8")

    task = load_task(sample_task_dir, max_file_chars=MAX_FILE_CHARS)
    assert task.solution_files == ("solution/app.py",)
    assert task.test_files == ("tests/test_app.py",)


@pytest.mark.parametrize("parent", [".", "solution/sub"])
def test_link_inside_task_rejected(sample_task_dir: Path, tmp_path: Path, parent: str) -> None:
    target = tmp_path / "linked_dir"
    target.mkdir()
    (sample_task_dir / parent).mkdir(exist_ok=True)
    _make_dir_link(sample_task_dir / parent / "extra_link", target)

    with pytest.raises(TaskError) as exc_info:
        load_task(sample_task_dir, max_file_chars=MAX_FILE_CHARS)
    assert "extra_link" in str(exc_info.value)
    _assert_no_abs_path(exc_info.value, sample_task_dir)


def test_linked_task_folder_rejected(sample_task_dir: Path, tmp_path: Path) -> None:
    link = tmp_path / "linked_task"
    _make_dir_link(link, sample_task_dir)

    with pytest.raises(TaskError) as exc_info:
        load_task(link, max_file_chars=MAX_FILE_CHARS)
    assert str(exc_info.value) == "Task folder must not be a symlink or junction."


@pytest.mark.parametrize(
    "metadata",
    ['{"expected_tests": ' + "9" * 5000 + "}", "[" * MAX_FILE_CHARS],
    ids=["huge-integer", "deep-nesting"],
)
def test_json_parser_limits(sample_task_dir: Path, metadata: str) -> None:
    (sample_task_dir / "task.json").write_text(metadata, encoding="utf-8")
    with pytest.raises(TaskError) as exc_info:
        load_task(sample_task_dir, max_file_chars=MAX_FILE_CHARS)
    assert str(exc_info.value) == "Task file is not valid JSON: task.json"


@pytest.mark.parametrize("shadow_name", ["Conftest.py", "PyTest.py", "_PYTEST.py"])
def test_shadowing_name_ignores_case(sample_task_dir: Path, shadow_name: str) -> None:
    (sample_task_dir / "solution" / shadow_name).write_text("", encoding="utf-8")
    with pytest.raises(TaskError) as exc_info:
        load_task(sample_task_dir, max_file_chars=MAX_FILE_CHARS)
    assert f"solution/{shadow_name}" in str(exc_info.value)


def test_dot_path_gets_folder_name(sample_task_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(sample_task_dir)
    task = load_task(Path("."), max_file_chars=MAX_FILE_CHARS)
    assert task.name == sample_task_dir.name
    assert task.root.is_absolute()


@pytest.mark.parametrize("rel", ["task.md", "task.json", "solution/app.py", "tests/test_app.py"])
@pytest.mark.parametrize(
    ("content", "message"),
    [
        (b"x" * (MAX_FILE_CHARS + 1), "Task file exceeds maximum size"),
        (b"\xff\xfe\xfd", "Task file is not valid UTF-8"),
        (b"a\x00b", "Task file contains a NUL byte"),
    ],
    ids=["oversized", "binary", "nul"],
)
def test_every_task_file_is_checked(
    sample_task_dir: Path, rel: str, content: bytes, message: str
) -> None:
    (sample_task_dir / rel).write_bytes(content)
    with pytest.raises(TaskError) as exc_info:
        load_task(sample_task_dir, max_file_chars=MAX_FILE_CHARS)
    assert str(exc_info.value) == f"{message}: {rel}"
    assert exc_info.value.__cause__ is None
    assert exc_info.value.__context__ is None


def test_size_limit_is_inclusive(sample_task_dir: Path) -> None:
    limit = 200
    bom = b"\xef\xbb\xbf"
    widest = "\U0001f600"  # four bytes in UTF-8
    (sample_task_dir / "task.md").write_bytes(bom + (widest * limit).encode())
    assert load_task(sample_task_dir, max_file_chars=limit).description == widest * limit

    (sample_task_dir / "task.md").write_bytes((widest * (limit + 1)).encode())
    with pytest.raises(TaskError):
        load_task(sample_task_dir, max_file_chars=limit)


def test_reads_are_bounded(sample_task_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sizes: list[int] = []
    original_open = Path.open

    class SpyFile:
        def __init__(self, path: Path) -> None:
            self._file = original_open(path, "rb")

        def __enter__(self) -> SpyFile:
            return self

        def __exit__(self, *exc: object) -> None:
            self._file.close()

        def read(self, size: int = -1) -> bytes:
            sizes.append(size)
            return self._file.read(size)

    monkeypatch.setattr(Path, "open", lambda self, *a, **k: SpyFile(self))
    load_task(sample_task_dir, max_file_chars=MAX_FILE_CHARS)

    assert len(sizes) == 4
    assert all(0 < size <= MAX_FILE_CHARS * 4 + 4 for size in sizes)


def test_non_python_files_do_not_count(sample_task_dir: Path) -> None:
    (sample_task_dir / "solution" / "app.py").unlink()
    (sample_task_dir / "solution" / "notes.txt").write_text("", encoding="utf-8")
    with pytest.raises(TaskError) as exc_info:
        load_task(sample_task_dir, max_file_chars=MAX_FILE_CHARS)
    assert str(exc_info.value) == "No Python starter files found in: solution"


# (Path method, entry that fails, which call on it fails, expected message)
_OS_FAILURES = [
    ("exists", ".", 1, "Task folder could not be inspected."),
    ("lstat", ".", 1, "Task entry could not be inspected."),
    ("resolve", ".", 1, "Task folder could not be inspected."),
    ("iterdir", ".", 1, "Task folder could not be read."),
    ("iterdir", "solution", 1, "Task directory could not be read: solution"),
    ("iterdir", "solution", 2, "Task directory could not be read: solution"),
    ("iterdir", "tests", 2, "Task directory could not be read: tests"),
    ("is_dir", "solution", 1, "Task entry could not be inspected: solution"),
    ("is_file", "task.md", 1, "Task entry could not be inspected: task.md"),
    ("is_file", "solution/app.py", 1, "Task entry could not be inspected: solution/app.py"),
    ("open", "task.md", 1, "Task file could not be read: task.md"),
]


@pytest.mark.parametrize(("method", "rel", "failing_call", "message"), _OS_FAILURES)
def test_os_errors_become_task_errors(
    sample_task_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    method: str,
    rel: str,
    failing_call: int,
    message: str,
) -> None:
    target = sample_task_dir / rel
    original = getattr(Path, method)
    calls = 0

    def fail(self: Path, *args: Any, **kwargs: Any) -> Any:
        nonlocal calls
        if self == target:
            calls += 1
            if calls == failing_call:
                raise PermissionError(13, "denied", str(self))
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, method, fail)
    with pytest.raises(TaskError) as exc_info:
        load_task(sample_task_dir, max_file_chars=MAX_FILE_CHARS)
    monkeypatch.undo()

    assert str(exc_info.value) == message
    assert exc_info.value.__cause__ is None
    assert exc_info.value.__context__ is None
    _assert_no_abs_path(exc_info.value, sample_task_dir)


def test_file_lists_are_sorted(sample_task_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (sample_task_dir / "solution" / "zeta.py").write_text("", encoding="utf-8")
    (sample_task_dir / "tests" / "test_zeta.py").write_text("", encoding="utf-8")
    original = Path.iterdir
    monkeypatch.setattr(Path, "iterdir", lambda self: iter(sorted(original(self), reverse=True)))

    task = load_task(sample_task_dir, max_file_chars=MAX_FILE_CHARS)

    assert task.solution_files == ("solution/app.py", "solution/zeta.py")
    assert task.test_files == ("tests/test_app.py", "tests/test_zeta.py")


def test_task_is_frozen(sample_task_dir: Path) -> None:
    task = load_task(sample_task_dir, max_file_chars=MAX_FILE_CHARS)
    with pytest.raises(FrozenInstanceError):
        task.expected_tests = 5  # type: ignore[misc]


def test_task_code_is_never_run(sample_task_dir: Path, tmp_path: Path) -> None:
    marker = tmp_path / "ran"
    code = f"open({str(marker)!r}, 'w').close()\n"
    (sample_task_dir / "solution" / "app.py").write_text(code, encoding="utf-8")
    (sample_task_dir / "tests" / "test_app.py").write_text(code, encoding="utf-8")

    load_task(sample_task_dir, max_file_chars=MAX_FILE_CHARS)

    assert not marker.exists()
