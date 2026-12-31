"""Unit tests for coding_agent.workspace."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from coding_agent.errors import TaskError
from coding_agent.workspace import create_workspace
from tests.conftest import _snapshot_tree


def _listed_files() -> list[str]:
    return [
        "task.md",
        "task.json",
        "solution/app.py",
        "tests/test_app.py",
    ]


def _make_symlink_or_skip(link: Path, target: Path, *, is_dir: bool = False) -> None:
    try:
        os.symlink(target, link, target_is_directory=is_dir)
    except OSError:
        pytest.skip("OS does not permit creating symlinks in this environment")


def _make_dir_link(link: Path, target: Path) -> None:
    """Create a junction on Windows (no privilege needed), a symlink elsewhere."""
    if sys.platform == "win32":
        import _winapi

        _winapi.CreateJunction(str(target), str(link))
    else:
        os.symlink(target, link, target_is_directory=True)


def test_copies_only_listed_files_byte_for_byte(sample_task_dir: Path, tmp_path: Path) -> None:
    # Add CRLF + BOM content and stray files
    bom_crlf = b"\xef\xbb\xbfline1\r\nline2\r\n"
    (sample_task_dir / "solution" / "app.py").write_bytes(bom_crlf)
    (sample_task_dir / "notes.txt").write_text("stray", encoding="utf-8")
    (sample_task_dir / "conftest.py").write_text("stray", encoding="utf-8")
    pycache = sample_task_dir / "__pycache__"
    pycache.mkdir()
    (pycache / "mod.pyc").write_bytes(b"\x00\x01")

    ws_root = tmp_path / "workspaces"
    ws = create_workspace(sample_task_dir, _listed_files(), ws_root, run_id="run-1")

    assert ws.run_id == "run-1"
    assert ws.root == (ws_root / "run-1").resolve()
    assert ws.files == frozenset(_listed_files())
    assert (ws.root / "solution" / "app.py").read_bytes() == bom_crlf
    assert not (ws.root / "notes.txt").exists()
    assert not (ws.root / "conftest.py").exists()
    assert not (ws.root / "__pycache__").exists()


def test_generated_run_ids_differ_and_missing_root_created(
    sample_task_dir: Path, tmp_path: Path
) -> None:
    ws_root = tmp_path / "nested" / "workspaces"
    ws1 = create_workspace(sample_task_dir, _listed_files(), ws_root)
    ws2 = create_workspace(sample_task_dir, _listed_files(), ws_root)

    assert ws_root.is_dir()
    assert ws1.run_id != ws2.run_id
    assert ws1.root != ws2.root


def test_duplicate_run_id_raises_and_leaves_existing_unchanged(
    sample_task_dir: Path, tmp_path: Path
) -> None:
    ws_root = tmp_path / "workspaces"
    ws = create_workspace(sample_task_dir, _listed_files(), ws_root, run_id="dup")
    # A silent overwrite would undo this edit.
    (ws.root / "solution" / "app.py").write_text("edited", encoding="utf-8")
    before = _snapshot_tree(ws.root)

    with pytest.raises(TaskError, match="already exists"):
        create_workspace(sample_task_dir, _listed_files(), ws_root, run_id="dup")

    assert _snapshot_tree(ws.root) == before


@pytest.mark.parametrize(
    ("bad_path", "message"),
    [
        ("../outside.txt", "relative path inside"),
        ("solution/../../outside.txt", "relative path inside"),
        ("solution/../task.md", "relative path inside"),
        (".", "relative path inside"),
        ("./", "relative path inside"),
        ("/task.md", "relative path inside"),
        ("missing.py", "does not exist"),
        ("solution\\app.py", "Invalid listed path"),
        ("solution/C:app.py", "colon"),
        ("solution/app.py::$DATA", "colon"),
        ("solution/app.py.", "dot or a space"),
        ("solution/app.py ", "dot or a space"),
        ("solution./app.py", "dot or a space"),
        ("solution", "not a regular file"),
    ],
)
def test_bad_listed_path_raises_before_creating_anything(
    sample_task_dir: Path, tmp_path: Path, bad_path: str, message: str
) -> None:
    ws_root = tmp_path / "workspaces"
    with pytest.raises(TaskError, match=message):
        create_workspace(sample_task_dir, ["task.md", bad_path], ws_root, run_id="bad")

    assert not ws_root.exists()


def test_absolute_listed_path_refused(sample_task_dir: Path, tmp_path: Path) -> None:
    ws_root = tmp_path / "workspaces"
    absolute = (sample_task_dir / "task.md").as_posix()
    with pytest.raises(TaskError, match="relative path inside|colon"):
        create_workspace(sample_task_dir, [absolute], ws_root, run_id="abs")
    assert not ws_root.exists()


def test_paths_differing_only_in_case_refused(sample_task_dir: Path, tmp_path: Path) -> None:
    # On a case-sensitive file system the second spelling does not exist.
    ws_root = tmp_path / "workspaces"
    with pytest.raises(TaskError, match="differ only in case|does not exist"):
        create_workspace(
            sample_task_dir, ["solution/app.py", "solution/APP.py"], ws_root, run_id="case"
        )
    assert not ws_root.exists()


def test_linked_parent_refused(sample_task_dir: Path, tmp_path: Path) -> None:
    # The link points inside the source, so only the link check can refuse it.
    _make_dir_link(sample_task_dir / "linked", sample_task_dir / "solution")

    ws_root = tmp_path / "workspaces"
    with pytest.raises(TaskError, match="symlink or junction"):
        create_workspace(sample_task_dir, ["linked/app.py"], ws_root, run_id="link-dir")
    assert not ws_root.exists()


def test_linked_source_folder_refused(sample_task_dir: Path, tmp_path: Path) -> None:
    linked_source = tmp_path / "linked source"
    _make_dir_link(linked_source, sample_task_dir)

    ws_root = tmp_path / "workspaces"
    with pytest.raises(TaskError, match="symlink or junction"):
        create_workspace(linked_source, _listed_files(), ws_root, run_id="link-src")
    assert not ws_root.exists()


def test_linked_file_refused(sample_task_dir: Path, tmp_path: Path) -> None:
    link = sample_task_dir / "solution" / "link.py"
    _make_symlink_or_skip(link, sample_task_dir / "solution" / "app.py")

    ws_root = tmp_path / "workspaces"
    with pytest.raises(TaskError, match="symlink or junction"):
        create_workspace(sample_task_dir, ["solution/link.py"], ws_root, run_id="link-file")
    assert not ws_root.exists()


def test_hard_linked_file_refused(sample_task_dir: Path, tmp_path: Path) -> None:
    os.link(tmp_path / "outside.txt", sample_task_dir / "solution" / "hard.py")

    ws_root = tmp_path / "workspaces"
    with pytest.raises(TaskError, match="hard link"):
        create_workspace(sample_task_dir, ["solution/hard.py"], ws_root, run_id="hard")
    assert not ws_root.exists()


@pytest.mark.parametrize(
    "bad_run_id",
    ["", ".", "..", "a/b", "a\\b", "bad name", "trail.", "run\n", "-a", "C:x"]
    + ["NUL", "con", "COM1", "lpt9.txt"],
)
def test_invalid_run_id_refused(sample_task_dir: Path, tmp_path: Path, bad_run_id: str) -> None:
    ws_root = tmp_path / "workspaces"
    with pytest.raises(TaskError, match="Invalid run_id"):
        create_workspace(sample_task_dir, _listed_files(), ws_root, run_id=bad_run_id)
    assert not ws_root.exists()


def test_unresolvable_workspaces_root_raises_task_error(sample_task_dir: Path) -> None:
    with pytest.raises(TaskError):
        create_workspace(sample_task_dir, _listed_files(), Path("a\x00b"), run_id="nul")


def test_workspaces_root_inside_source_refused(sample_task_dir: Path) -> None:
    ws_root = sample_task_dir / "inside_workspaces"
    with pytest.raises(TaskError):
        create_workspace(sample_task_dir, _listed_files(), ws_root, run_id="nested")
    assert not ws_root.exists()


def test_writing_to_copy_leaves_source_unchanged(sample_task_dir: Path, tmp_path: Path) -> None:
    before = _snapshot_tree(sample_task_dir)
    ws = create_workspace(sample_task_dir, _listed_files(), tmp_path / "workspaces", run_id="w1")
    (ws.root / "solution" / "app.py").write_text("modified", encoding="utf-8")
    assert _snapshot_tree(sample_task_dir) == before


def test_copy_failure_raises_task_error_without_host_path(
    sample_task_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws_root = tmp_path / "workspaces"
    original_write_bytes: Callable[[Path, bytes], int] = Path.write_bytes

    def fail_write(self: Path, data: bytes) -> int:
        if self.name == "app.py":
            raise OSError(f"Disk full at {tmp_path}")
        return original_write_bytes(self, data)

    monkeypatch.setattr(Path, "write_bytes", fail_write)

    with pytest.raises(TaskError) as exc_info:
        create_workspace(sample_task_dir, _listed_files(), ws_root, run_id="fail-1")

    err = exc_info.value
    assert str(tmp_path) not in str(err)
    assert "Disk full" not in str(err)
    assert err.__cause__ is None
    assert err.__context__ is None

    # The partly made folder stays and its run_id is never reused.
    monkeypatch.undo()
    assert (ws_root / "fail-1" / "task.md").is_file()
    with pytest.raises(TaskError, match="already exists"):
        create_workspace(sample_task_dir, _listed_files(), ws_root, run_id="fail-1")


@pytest.mark.parametrize(
    ("method", "name"), [("read_bytes", "app.py"), ("mkdir", "solution"), ("mkdir", "read-1")]
)
def test_read_and_mkdir_failures_raise_task_error(
    sample_task_dir: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    method: str,
    name: str,
) -> None:
    original = getattr(Path, method)

    def fail(self: Path, *args: object, **kwargs: object) -> object:
        if self.name == name:
            raise PermissionError(f"Denied at {tmp_path}")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, method, fail)

    with pytest.raises(TaskError) as exc_info:
        create_workspace(sample_task_dir, _listed_files(), tmp_path / "ws", run_id="read-1")

    assert str(tmp_path) not in str(exc_info.value)
    assert exc_info.value.__context__ is None


def test_paths_with_spaces_work(sample_task_dir: Path, tmp_path: Path) -> None:
    spaced = sample_task_dir / "solution" / "my solver.py"
    spaced.write_text("x = 1\n", encoding="utf-8")
    ws_root = tmp_path / "my workspaces"
    ws = create_workspace(
        sample_task_dir,
        ["task.md", "solution/my solver.py"],
        ws_root,
        run_id="space-run",
    )
    assert (ws.root / "solution" / "my solver.py").read_text(encoding="utf-8") == "x = 1\n"
