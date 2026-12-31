"""Unit tests for the ``list_files`` tool."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from coding_agent.errors import InvalidArgumentsError, ToolExecutionError
from coding_agent.logtext import MAX_LOG_CHARS
from coding_agent.tools.list_files import list_files_tool
from coding_agent.tools.registry import ToolRegistry
from coding_agent.workspace import Workspace


def _make_workspace(tmp_path: Path, files: dict[str, bytes]) -> Workspace:
    """Create a Workspace rooted at ``tmp_path / 'ws'`` with the given files."""
    root = tmp_path / "ws"
    root.mkdir()
    for rel_path, content in files.items():
        target = root / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    return Workspace(root=root, run_id="run-1", files=frozenset(files))


def _make_registry(workspace: Workspace) -> ToolRegistry:
    """Create a ToolRegistry with only ``list_files`` registered."""
    registry = ToolRegistry()
    registry.register(list_files_tool(workspace))
    return registry


def test_lists_sample_workspace_sorted_with_sizes(tmp_path: Path) -> None:
    files = {
        "task.md": b"# Task\nSolve it.\n",
        "solution/roman.py": b"def to_roman(n: int) -> str:\n    return ''\n",
        "tests/test_roman.py": b"def test_one(): pass\n",
    }
    workspace = _make_workspace(tmp_path, files)
    registry = _make_registry(workspace)

    output = registry.execute("list_files", {})

    expected = "\n".join(
        f"{path} ({len(content)} bytes)" for path, content in sorted(files.items())
    )
    assert output == expected


def test_task_json_is_absent(tmp_path: Path) -> None:
    workspace = _make_workspace(
        tmp_path,
        {
            "task.json": b'{"id": "roman"}',
            "task.md": b"# Task\n",
        },
    )
    registry = _make_registry(workspace)

    output = registry.execute("list_files", {})

    assert "task.json" not in output
    assert output == "task.md (7 bytes)"


def test_schema_declares_no_properties(tmp_path: Path) -> None:
    schema = list_files_tool(_make_workspace(tmp_path, {})).schema

    assert schema.name == "list_files"
    assert schema.parameters == {
        "type": "object",
        "properties": {},
        "additionalProperties": False,
    }


def test_extra_argument_raises_invalid_arguments(tmp_path: Path) -> None:
    workspace = _make_workspace(tmp_path, {"task.md": b"# Task\n"})
    registry = _make_registry(workspace)

    with pytest.raises(InvalidArgumentsError):
        registry.execute("list_files", {"path": ".."})


def test_unusual_filename_is_cleaned_and_capped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A format character (\u200b) and a name past MAX_LOG_CHARS. Faked rather than written to
    # disk, because some filesystems reject a path this long.
    name = "solution/" + "a" * 180 + "\u200b" + "b" * 30 + ".py"
    monkeypatch.setattr(Workspace, "list_files", lambda self: [(name, 1)])
    registry = _make_registry(_make_workspace(tmp_path, {}))

    expected = "solution/" + "a" * 180 + "b" * 11
    assert len(expected) == MAX_LOG_CHARS
    assert registry.execute("list_files", {}) == f"{expected} (1 bytes)"


def test_removed_workspace_raises_safe_error(tmp_path: Path) -> None:
    workspace = _make_workspace(tmp_path, {"task.md": b"# Task\n"})
    registry = _make_registry(workspace)
    shutil.rmtree(workspace.root)

    with pytest.raises(ToolExecutionError) as exc_info:
        registry.execute("list_files", {})

    assert str(exc_info.value) == "the workspace could not be listed"
    assert str(tmp_path) not in str(exc_info.value)


def test_os_error_raises_safe_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def _fail(self: Workspace) -> list[tuple[str, int]]:
        raise OSError(f"cannot read {tmp_path}")

    monkeypatch.setattr(Workspace, "list_files", _fail)
    registry = _make_registry(_make_workspace(tmp_path, {}))

    with pytest.raises(ToolExecutionError) as exc_info:
        registry.execute("list_files", {})

    assert str(exc_info.value) == "the workspace could not be listed"
    assert str(tmp_path) not in str(exc_info.value)


def test_empty_listing_returns_no_files(tmp_path: Path) -> None:
    workspace = _make_workspace(tmp_path, {})
    registry = _make_registry(workspace)

    assert registry.execute("list_files", {}) == "No files."


def test_file_deleted_during_run_raises_safe_error(tmp_path: Path) -> None:
    workspace = _make_workspace(
        tmp_path,
        {
            "task.md": b"# Task\n",
            "solution/app.py": b"pass\n",
        },
    )
    registry = _make_registry(workspace)
    (workspace.root / "solution/app.py").unlink()

    with pytest.raises(ToolExecutionError) as exc_info:
        registry.execute("list_files", {})

    assert str(exc_info.value) == "the workspace could not be listed"
    assert str(tmp_path) not in str(exc_info.value)


def test_repeated_calls_return_same_result_without_side_effects(tmp_path: Path) -> None:
    workspace = _make_workspace(
        tmp_path,
        {
            "task.md": b"# Task\n",
            "solution/app.py": b"pass\n",
        },
    )
    registry = _make_registry(workspace)

    def _snapshot() -> dict[Path, bytes]:
        return {p: p.read_bytes() for p in workspace.root.rglob("*") if p.is_file()}

    before = _snapshot()
    first = registry.execute("list_files", {})
    second = registry.execute("list_files", {})

    assert first == "solution/app.py (5 bytes)\ntask.md (7 bytes)"
    assert second == first
    assert _snapshot() == before
