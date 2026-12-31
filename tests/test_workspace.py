"""Unit tests for coding_agent.workspace."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from coding_agent.errors import TaskError, ToolExecutionError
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
    except OSError as exc:
        # 1314: Windows "a required privilege is not held". Anything else is a broken test.
        if getattr(exc, "winerror", None) != 1314 and not isinstance(exc, PermissionError):
            raise
        pytest.skip(f"cannot create symlinks: {exc.strerror}")


@pytest.fixture
def make_dir_link() -> Iterator[Callable[[Path, Path], None]]:
    """Create junctions on Windows (no privilege needed), symlinks elsewhere.

    The links are removed on teardown, so tmp_path cleanup never follows one.
    """
    links: list[Path] = []

    def make(link: Path, target: Path) -> None:
        if sys.platform == "win32":
            import _winapi

            _winapi.CreateJunction(str(target), str(link))
        else:
            os.symlink(target, link, target_is_directory=True)
        links.append(link)

    yield make

    for link in links:
        # lexists, not exists: a dangling junction must be removed too.
        if os.path.lexists(link):
            if sys.platform == "win32":
                link.rmdir()
            else:
                link.unlink()


def test_symlink_helper_does_not_skip_other_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*args: object, **kwargs: object) -> None:
        raise FileExistsError("already there")

    monkeypatch.setattr(os, "symlink", fail)
    with pytest.raises(FileExistsError):
        _make_symlink_or_skip(tmp_path / "link", tmp_path / "target")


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
        ("solution/aux.py", "reserved name"),
        ("solution/a\x85b.py", "control character"),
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


def test_linked_parent_refused(
    sample_task_dir: Path, tmp_path: Path, make_dir_link: Callable[[Path, Path], None]
) -> None:
    # The link points inside the source, so only the link check can refuse it.
    make_dir_link(sample_task_dir / "linked", sample_task_dir / "solution")

    ws_root = tmp_path / "workspaces"
    with pytest.raises(TaskError, match="symlink or junction"):
        create_workspace(sample_task_dir, ["linked/app.py"], ws_root, run_id="link-dir")
    assert not ws_root.exists()


def test_linked_source_folder_refused(
    sample_task_dir: Path, tmp_path: Path, make_dir_link: Callable[[Path, Path], None]
) -> None:
    linked_source = tmp_path / "linked source"
    make_dir_link(linked_source, sample_task_dir)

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


@pytest.mark.parametrize(
    "bad_path",
    [
        "",
        "   ",
        "solution/a\x00b.py",
        "solution/a\nb.py",
        "solution/a\x7fb.py",
        "/task.md",
        "C:/task.md",
        "C:task.md",
        "solution/app.py:stream",
        "//server/share/file.py",
        "solution\\app.py",
        ".",
        "./task.md",
        "solution/./app.py",
        "..",
        "../outside.txt",
        "solution/../../outside.txt",
        # These three reach the real outside file: the root is tmp_path/ws/guard-1.
        "../../outside.txt",
        "solution/../../../outside.txt",
        "solution/..\\..\\..\\outside.txt",
        "solution/../task.md",
        "/etc/passwd",
        "C:/x",
        "C:x",
        "\\\\server\\share\\x",
        "solution/..\\..\\outside.txt",
        "CON",
        "CON.txt",
        "CONIN$",
        "CONOUT$",
        "PRN",
        "AUX",
        "NUL",
        "nul.py",
        "COM0",
        "COM1.txt",
        "COM9.py",
        "LPT0",
        "LPT9.txt",
        "COM\u00b9.py",
        "LPT\u00b2",
        "COM\u00b3",
        "solution/app.py.",
        "solution/app.py ",
        "solution/a\x85b.py",
        "con",
        "solution/aux.py",
        "CON .txt",
        "solution/NUL/x.py",
        "solution./app.py",
        "solution/" + "a" * 300 + ".py",
    ],
)
def test_guard_refuses_unsafe_paths(
    sample_task_dir: Path,
    tmp_path: Path,
    snapshot_tmp: Callable[[], dict[str, bytes]],
    bad_path: str,
) -> None:
    ws = create_workspace(sample_task_dir, _listed_files(), tmp_path / "ws", run_id="guard-1")
    before = snapshot_tmp()
    # The model is shown str(exc) only, so the host-path checks do not inspect __cause__.
    with pytest.raises(ToolExecutionError, match="^path is not allowed$") as read_exc:
        ws.read_text(bad_path, max_chars=1000)
    assert str(tmp_path) not in str(read_exc.value)
    with pytest.raises(ToolExecutionError, match="^path is not allowed$") as write_exc:
        ws.write_text(bad_path, "x", max_chars=1000)
    assert str(tmp_path) not in str(write_exc.value)
    assert snapshot_tmp() == before
    # The snapshot reads main streams only, so look for an alternate data stream directly.
    if sys.platform == "win32" and bad_path.endswith(":stream"):
        assert not (ws.root / bad_path).exists()


def test_traversal_read_refused_without_leaking_host_path(
    sample_task_dir: Path, tmp_path: Path
) -> None:
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    ws = create_workspace(sample_task_dir, _listed_files(), tmp_path / "ws", run_id="trav-1")

    with pytest.raises(ToolExecutionError, match="^path is not allowed$") as exc_info:
        ws.read_text("../outside.txt", max_chars=100)

    assert str(tmp_path) not in str(exc_info.value)
    assert outside.read_text(encoding="utf-8") == "secret"


def test_junction_inside_workspace_refused(
    sample_task_dir: Path, tmp_path: Path, make_dir_link: Callable[[Path, Path], None]
) -> None:
    # The link stays inside the root and leads to a known path: only the link check can refuse.
    ws = create_workspace(sample_task_dir, _listed_files(), tmp_path / "ws", run_id="link-1")
    (ws.root / "solution").rename(ws.root / "real")
    make_dir_link(ws.root / "solution", ws.root / "real")
    original = (ws.root / "real" / "app.py").read_bytes()

    with pytest.raises(ToolExecutionError, match="^path is not allowed$"):
        ws.read_text("solution/app.py", max_chars=100)
    with pytest.raises(ToolExecutionError, match="^path is not allowed$"):
        ws.write_text("solution/app.py", "changed", max_chars=100)
    with pytest.raises(ToolExecutionError, match="^path is not allowed$"):
        ws.list_files()
    assert (ws.root / "real" / "app.py").read_bytes() == original


def test_file_symlink_inside_workspace_refused(sample_task_dir: Path, tmp_path: Path) -> None:
    ws = create_workspace(sample_task_dir, _listed_files(), tmp_path / "ws", run_id="link-2")
    app = ws.root / "solution" / "app.py"
    app.unlink()
    _make_symlink_or_skip(app, ws.root / "task.md")

    with pytest.raises(ToolExecutionError, match="^path is not allowed$"):
        ws.read_text("solution/app.py", max_chars=100)


def test_dangling_junction_refused(
    sample_task_dir: Path, tmp_path: Path, make_dir_link: Callable[[Path, Path], None]
) -> None:
    ws = create_workspace(sample_task_dir, _listed_files(), tmp_path / "ws", run_id="link-3")
    (ws.root / "solution").rename(ws.root / "gone")
    make_dir_link(ws.root / "solution", ws.root / "gone")
    (ws.root / "gone" / "app.py").unlink()
    (ws.root / "gone").rmdir()

    with pytest.raises(ToolExecutionError, match="^path is not allowed$"):
        ws.read_text("solution/app.py", max_chars=100)


def test_containment_refuses_escape_without_link_check(
    sample_task_dir: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    make_dir_link: Callable[[Path, Path], None],
) -> None:
    ws = create_workspace(sample_task_dir, _listed_files(), tmp_path / "ws", run_id="link-4")
    outside = tmp_path / "outside_dir"
    outside.mkdir()
    (outside / "secret.txt").write_text("secret", encoding="utf-8")
    make_dir_link(ws.root / "out", outside)
    monkeypatch.setattr("coding_agent.workspace._is_link_stat", lambda path: False)

    with pytest.raises(ToolExecutionError, match="^path is not allowed$"):
        ws.read_text("out/secret.txt", max_chars=100)


def test_logged_paths_are_escaped_and_capped(
    sample_task_dir: Path, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    ws = create_workspace(sample_task_dir, _listed_files(), tmp_path / "ws", run_id="log-1")
    for path in ("solution/x\u2028y\u202e.py", "solution/" + "a/" * 150 + "tail.py"):
        with pytest.raises(ToolExecutionError):
            ws.read_text(path, max_chars=100)
        with pytest.raises(ToolExecutionError):
            ws.write_text(path, "x", max_chars=100)

    assert caplog.messages
    assert not any("\u2028" in m or "\u202e" in m or "tail.py" in m for m in caplog.messages)


@pytest.mark.parametrize(
    ("method", "operation", "message"),
    [
        ("open", "read", "could not read file"),
        ("open", "write", "could not write file"),
        ("stat", "list", "could not list files"),
    ],
)
def test_os_errors_become_fixed_messages(
    sample_task_dir: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    method: str,
    operation: str,
    message: str,
) -> None:
    ws = create_workspace(sample_task_dir, _listed_files(), tmp_path / "ws", run_id="os-1")
    original = getattr(Path, method)

    def fail(self: Path, *args: object, **kwargs: object) -> object:
        # Python 3.12 routes lstat through stat(follow_symlinks=False): leave that alone.
        if self.name == "app.py" and kwargs.get("follow_symlinks", True):
            raise PermissionError(f"Denied at {tmp_path}")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, method, fail)
    operations: dict[str, Callable[[], object]] = {
        "read": lambda: ws.read_text("solution/app.py", max_chars=100),
        "write": lambda: ws.write_text("solution/app.py", "x", max_chars=100),
        "list": ws.list_files,
    }

    with pytest.raises(ToolExecutionError) as exc_info:
        operations[operation]()

    assert str(exc_info.value) == message
    assert isinstance(exc_info.value.__cause__, PermissionError)


def test_list_files_fails_when_a_known_file_was_deleted(
    sample_task_dir: Path, tmp_path: Path
) -> None:
    ws = create_workspace(sample_task_dir, _listed_files(), tmp_path / "ws", run_id="lst-2")
    (ws.root / "solution" / "app.py").unlink()

    with pytest.raises(ToolExecutionError, match="^could not list files$"):
        ws.list_files()


def test_case_changed_and_unknown_safe_paths(sample_task_dir: Path, tmp_path: Path) -> None:
    ws = create_workspace(sample_task_dir, _listed_files(), tmp_path / "ws", run_id="case-1")
    for path in ("solution/APP.py", "solution/missing.py"):
        with pytest.raises(ToolExecutionError, match="^file not found$"):
            ws.read_text(path, max_chars=100)
        with pytest.raises(
            ToolExecutionError, match="^only existing solution files can be written$"
        ):
            ws.write_text(path, "x = 1\n", max_chars=100)


@pytest.mark.parametrize("target", ["tests/test_app.py", "task.md", "task.json", "solution/new.py"])
def test_write_refused_for_disallowed_targets(
    sample_task_dir: Path, tmp_path: Path, target: str
) -> None:
    ws = create_workspace(sample_task_dir, _listed_files(), tmp_path / "ws", run_id="wr-1")
    before = _snapshot_tree(ws.root)

    with pytest.raises(ToolExecutionError, match="^only existing solution files can be written$"):
        ws.write_text(target, "changed", max_chars=100)

    assert _snapshot_tree(ws.root) == before


def test_write_refused_for_oversized_and_lone_surrogate(
    sample_task_dir: Path, tmp_path: Path
) -> None:
    ws = create_workspace(sample_task_dir, _listed_files(), tmp_path / "ws", run_id="wr-2")
    target = ws.root / "solution" / "app.py"
    original = target.read_bytes()

    with pytest.raises(ToolExecutionError, match="^content is too large$"):
        ws.write_text("solution/app.py", "abcdef", max_chars=5)
    assert target.read_bytes() == original

    with pytest.raises(ToolExecutionError, match="UTF-8"):
        ws.write_text("solution/app.py", "\ud800", max_chars=10)
    assert target.read_bytes() == original


def test_read_missing_non_utf8_and_nul_files(sample_task_dir: Path, tmp_path: Path) -> None:
    ws = create_workspace(sample_task_dir, _listed_files(), tmp_path / "ws", run_id="rd-1")
    app = ws.root / "solution" / "app.py"

    # task.json is refused with file not found
    with pytest.raises(ToolExecutionError, match="^file not found$"):
        ws.read_text("task.json", max_chars=100)

    # Non-UTF-8 bytes
    app.write_bytes(b"\xff\xfe")
    with pytest.raises(ToolExecutionError, match="^not a text file$"):
        ws.read_text("solution/app.py", max_chars=100)

    # NUL byte
    app.write_bytes(b"abc\x00def")
    with pytest.raises(ToolExecutionError, match="^not a text file$"):
        ws.read_text("solution/app.py", max_chars=100)

    # Manually deleted file
    app.unlink()
    with pytest.raises(ToolExecutionError, match="^file not found$"):
        ws.read_text("solution/app.py", max_chars=100)


def test_write_to_deleted_solution_file_raises_and_does_not_recreate(
    sample_task_dir: Path, tmp_path: Path
) -> None:
    ws = create_workspace(sample_task_dir, _listed_files(), tmp_path / "ws", run_id="del-1")
    app = ws.root / "solution" / "app.py"
    app.unlink()

    with pytest.raises(ToolExecutionError, match="^file not found$"):
        ws.write_text("solution/app.py", "new", max_chars=100)
    assert not app.exists()


def test_list_files_order_sizes_and_omits_task_json(sample_task_dir: Path, tmp_path: Path) -> None:
    ws = create_workspace(sample_task_dir, _listed_files(), tmp_path / "ws", run_id="lst-1")
    listed = ws.list_files()

    assert [p for p, _ in listed] == [
        "solution/app.py",
        "task.md",
        "tests/test_app.py",
    ]
    for rel, size in listed:
        assert "\\" not in rel
        assert size == (ws.root / rel).stat().st_size


def test_read_truncation_at_and_over_limit(sample_task_dir: Path, tmp_path: Path) -> None:
    ws = create_workspace(sample_task_dir, _listed_files(), tmp_path / "ws", run_id="tr-1")
    app = ws.root / "solution" / "app.py"
    app.write_bytes(b"0123456789" * 5)  # 50 chars

    exact = ws.read_text("solution/app.py", max_chars=50)
    assert exact == "0123456789" * 5

    cut = ws.read_text("solution/app.py", max_chars=30)
    assert len(cut) <= 30
    assert cut.endswith("truncated)")

    tiny = ws.read_text("solution/app.py", max_chars=5)
    assert len(tiny) <= 5


def test_round_trip_newlines_and_empty_write(sample_task_dir: Path, tmp_path: Path) -> None:
    ws = create_workspace(sample_task_dir, _listed_files(), tmp_path / "ws", run_id="nl-1")
    for text in ("a\nb\nc\n", "a\r\nb\r\nc\r\n", ""):
        written = ws.write_text("solution/app.py", text, max_chars=100)
        assert written == len(text)
        assert ws.read_text("solution/app.py", max_chars=100) == text


def test_real_outside_absolute_path_refused(
    sample_task_dir: Path,
    tmp_path: Path,
    snapshot_tmp: Callable[[], dict[str, bytes]],
) -> None:
    outside = tmp_path / "outside.txt"
    ws = create_workspace(sample_task_dir, _listed_files(), tmp_path / "ws", run_id="abs-1")
    before = snapshot_tmp()
    for candidate in (str(outside), outside.as_posix()):
        with pytest.raises(ToolExecutionError, match="^path is not allowed$") as read_exc:
            ws.read_text(candidate, max_chars=100)
        assert str(tmp_path) not in str(read_exc.value)
        with pytest.raises(ToolExecutionError, match="^path is not allowed$") as write_exc:
            ws.write_text(candidate, "pwned", max_chars=100)
        assert str(tmp_path) not in str(write_exc.value)
    assert snapshot_tmp() == before


@pytest.mark.parametrize("target", ["Solution/x.py", "solution/X.PY", "TASK.JSON"])
def test_case_tricks_refused_without_changes(
    sample_task_dir: Path,
    tmp_path: Path,
    snapshot_tmp: Callable[[], dict[str, bytes]],
    target: str,
) -> None:
    # A real solution/x.py, so both spellings would hit a file if matching ignored case.
    (sample_task_dir / "solution" / "x.py").write_text("x = 1\n", encoding="utf-8")
    files = [*_listed_files(), "solution/x.py"]
    ws = create_workspace(sample_task_dir, files, tmp_path / "ws", run_id="case-2")
    before = snapshot_tmp()
    with pytest.raises(ToolExecutionError, match="^file not found$") as read_exc:
        ws.read_text(target, max_chars=100)
    assert str(tmp_path) not in str(read_exc.value)
    with pytest.raises(
        ToolExecutionError, match="^only existing solution files can be written$"
    ) as write_exc:
        ws.write_text(target, "changed", max_chars=100)
    assert str(tmp_path) not in str(write_exc.value)
    assert snapshot_tmp() == before


@pytest.mark.parametrize(
    "target",
    ["conftest.py", "solution/conftest.py", "solution/pytest.py", "tests/test_new.py"],
)
def test_shadowing_paths_refused_without_changes(
    sample_task_dir: Path,
    tmp_path: Path,
    snapshot_tmp: Callable[[], dict[str, bytes]],
    target: str,
) -> None:
    ws = create_workspace(sample_task_dir, _listed_files(), tmp_path / "ws", run_id="shd-1")
    before = snapshot_tmp()
    with pytest.raises(ToolExecutionError, match="^file not found$") as read_exc:
        ws.read_text(target, max_chars=100)
    assert str(tmp_path) not in str(read_exc.value)
    with pytest.raises(
        ToolExecutionError, match="^only existing solution files can be written$"
    ) as write_exc:
        ws.write_text(target, "shadow", max_chars=100)
    assert str(tmp_path) not in str(write_exc.value)
    assert snapshot_tmp() == before


def test_junction_inside_workspace_pointing_outside_refused(
    sample_task_dir: Path,
    tmp_path: Path,
    snapshot_tmp: Callable[[], dict[str, bytes]],
    make_dir_link: Callable[[Path, Path], None],
) -> None:
    outside_dir = tmp_path / "outside_dir"
    outside_dir.mkdir()
    (outside_dir / "secret.txt").write_text("do not touch", encoding="utf-8")
    ws = create_workspace(sample_task_dir, _listed_files(), tmp_path / "ws", run_id="jout-1")
    link = ws.root / "escape"
    make_dir_link(link, outside_dir)
    before = snapshot_tmp()
    with pytest.raises(ToolExecutionError, match="^path is not allowed$") as read_exc:
        ws.read_text("escape/secret.txt", max_chars=100)
    assert str(tmp_path) not in str(read_exc.value)
    with pytest.raises(ToolExecutionError, match="^path is not allowed$") as write_exc:
        ws.write_text("escape/secret.txt", "pwned", max_chars=100)
    assert str(tmp_path) not in str(write_exc.value)
    assert snapshot_tmp() == before


def test_junction_for_solution_pointing_outside_refused(
    sample_task_dir: Path,
    tmp_path: Path,
    snapshot_tmp: Callable[[], dict[str, bytes]],
    make_dir_link: Callable[[Path, Path], None],
) -> None:
    outside_sol = tmp_path / "outside_sol"
    outside_sol.mkdir()
    (outside_sol / "app.py").write_text("outside code", encoding="utf-8")
    ws = create_workspace(sample_task_dir, _listed_files(), tmp_path / "ws", run_id="jsol-1")
    real_sol = ws.root / "real_sol"
    (ws.root / "solution").rename(real_sol)
    link = ws.root / "solution"
    make_dir_link(link, outside_sol)
    before = snapshot_tmp()
    with pytest.raises(ToolExecutionError, match="^path is not allowed$") as read_exc:
        ws.read_text("solution/app.py", max_chars=100)
    assert str(tmp_path) not in str(read_exc.value)
    with pytest.raises(ToolExecutionError, match="^path is not allowed$") as write_exc:
        ws.write_text("solution/app.py", "pwned", max_chars=100)
    assert str(tmp_path) not in str(write_exc.value)
    assert snapshot_tmp() == before


def test_file_symlink_to_outside_refused(
    sample_task_dir: Path,
    tmp_path: Path,
    snapshot_tmp: Callable[[], dict[str, bytes]],
) -> None:
    outside = tmp_path / "outside.txt"
    ws = create_workspace(sample_task_dir, _listed_files(), tmp_path / "ws", run_id="sym-1")
    target = ws.root / "solution" / "app.py"
    target.unlink()
    _make_symlink_or_skip(target, outside, is_dir=False)
    try:
        before = snapshot_tmp()
        with pytest.raises(ToolExecutionError, match="^path is not allowed$") as read_exc:
            ws.read_text("solution/app.py", max_chars=100)
        assert str(tmp_path) not in str(read_exc.value)
        with pytest.raises(ToolExecutionError, match="^path is not allowed$") as write_exc:
            ws.write_text("solution/app.py", "pwned", max_chars=100)
        assert str(tmp_path) not in str(write_exc.value)
        assert snapshot_tmp() == before
    finally:
        if target.is_symlink():
            target.unlink()
