"""Unit tests for the ``write_file`` tool."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pytest

from coding_agent.config import MAX_FILE_CHARS
from coding_agent.errors import InvalidArgumentsError, ToolExecutionError
from coding_agent.tools.registry import ToolRegistry
from coding_agent.tools.write_file import write_file_tool
from coding_agent.workspace import Workspace, create_workspace


def _make_workspace(tmp_path: Path, files: dict[str, bytes], name: str = "ws") -> Workspace:
    """Create a Workspace rooted at ``tmp_path / name`` with the given files."""
    root = tmp_path / name
    root.mkdir()
    for rel_path, content in files.items():
        target = root / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    return Workspace(root=root, run_id="run-1", files=frozenset(files))


def _make_registry(workspace: Workspace) -> ToolRegistry:
    """Create a ToolRegistry with only ``write_file`` registered."""
    registry = ToolRegistry()
    registry.register(write_file_tool(workspace))
    return registry


def _snapshot(root: Path) -> dict[str, bytes]:
    """Return a map of relative POSIX paths to raw file bytes under ``root``."""
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def test_schema_matches_contract(tmp_path: Path) -> None:
    schema = write_file_tool(_make_workspace(tmp_path, {})).schema

    assert schema.name == "write_file"
    assert "replace" in schema.description.lower()
    assert schema.parameters == {
        "type": "object",
        "properties": {
            "path": {"type": "string", "minLength": 1, "maxLength": 200},
            "content": {"type": "string"},
        },
        "required": ["path", "content"],
        "additionalProperties": False,
    }


def test_multiline_round_trip_preserves_bytes(tmp_path: Path) -> None:
    target = "solution/roman.py"
    original = b"old = 1\n"
    workspace = _make_workspace(tmp_path, {target: original})
    registry = _make_registry(workspace)
    content = "def to_roman(n: int) -> str:\r\n\treturn 'I' * n\r\n"

    result = registry.execute("write_file", {"path": target, "content": content})

    assert result == f"Wrote {len(content)} characters to {target}."
    assert (workspace.root / target).read_bytes() == content.encode("utf-8")


def test_non_ascii_content_is_counted_in_characters(tmp_path: Path) -> None:
    target = "solution/roman.py"
    workspace = _make_workspace(tmp_path, {target: b"old\n"})
    registry = _make_registry(workspace)

    for content in ("s = '\u00e9\u20ac\U0001f600'\n", "\u00e9" * MAX_FILE_CHARS):
        result = registry.execute("write_file", {"path": target, "content": content})

        assert result == f"Wrote {len(content)} characters to {target}."
        assert (workspace.root / target).read_bytes() == content.encode("utf-8")


def test_exact_limit_succeeds_and_one_over_is_refused(tmp_path: Path) -> None:
    target = "solution/roman.py"
    workspace = _make_workspace(tmp_path, {target: b"old\n"})
    registry = _make_registry(workspace)

    exact = "a" * MAX_FILE_CHARS
    result = registry.execute("write_file", {"path": target, "content": exact})
    assert result == f"Wrote {MAX_FILE_CHARS} characters to {target}."
    assert (workspace.root / target).read_bytes() == exact.encode("utf-8")

    before = _snapshot(workspace.root)
    with pytest.raises(ToolExecutionError):
        registry.execute("write_file", {"path": target, "content": "b" * (MAX_FILE_CHARS + 1)})
    assert _snapshot(workspace.root) == before


def test_empty_and_shorter_content_leave_no_old_tail(tmp_path: Path) -> None:
    target = "solution/roman.py"
    workspace = _make_workspace(tmp_path, {target: b"x = 'very long original content'\n"})
    registry = _make_registry(workspace)

    assert registry.execute("write_file", {"path": target, "content": "x = 1\n"}) == (
        f"Wrote 6 characters to {target}."
    )
    assert (workspace.root / target).read_bytes() == b"x = 1\n"

    assert registry.execute("write_file", {"path": target, "content": ""}) == (
        f"Wrote 0 characters to {target}."
    )
    assert (workspace.root / target).read_bytes() == b""


@pytest.mark.parametrize(
    ("bad_path", "content", "message"),
    [
        ("tests/test_roman.py", "def test_ok(): pass\n", "only existing solution files"),
        ("task.md", "tampered\n", "only existing solution files"),
        ("task.json", "{}\n", "only existing solution files"),
        ("solution/new_file.py", "x = 1\n", "only existing solution files"),
        ("../outside.py", "x = 1\n", "path is not allowed"),
        ("solution/roman.py", "a" * (MAX_FILE_CHARS + 1), "content is too large"),
        ("solution/roman.py", "bad\ud800surrogate", "content must be valid UTF-8"),
        ("solution/roman.py", "has\x00nul", "must not contain NUL"),
    ],
)
def test_refusals_leave_workspace_unchanged(
    tmp_path: Path,
    bad_path: str,
    content: str,
    message: str,
) -> None:
    initial = {
        "task.md": b"# Task\n",
        "task.json": b'{"id": "roman"}\n',
        "solution/roman.py": b"def to_roman(n): pass\n",
        "tests/test_roman.py": b"def test_one(): assert True\n",
    }
    workspace = _make_workspace(tmp_path, initial)
    registry = _make_registry(workspace)
    before = _snapshot(workspace.root)

    with pytest.raises(ToolExecutionError, match=message):
        registry.execute("write_file", {"path": bad_path, "content": content})

    assert _snapshot(workspace.root) == before


@pytest.mark.parametrize(
    "arguments",
    [
        {},
        {"path": "solution/roman.py"},
        {"content": "x = 1\n"},
        {"path": "", "content": "x = 1\n"},
        {"path": 123, "content": "x = 1\n"},
        {"path": "a" * 201, "content": "x = 1\n"},
        {"path": "solution/roman.py", "content": 123},
        {"path": "solution/roman.py", "content": "x = 1\n", "extra": True},
    ],
)
def test_invalid_arguments_raise_error(tmp_path: Path, arguments: dict[str, Any]) -> None:
    workspace = _make_workspace(tmp_path, {"solution/roman.py": b"old\n"})
    registry = _make_registry(workspace)

    with pytest.raises(InvalidArgumentsError):
        registry.execute("write_file", arguments)


_SENTINEL = "SUPER_SECRET_SENTINEL_12345"


@pytest.mark.parametrize(
    ("path", "content"),
    [
        ("solution/roman.py", _SENTINEL + "a" * MAX_FILE_CHARS),
        ("solution/roman.py", _SENTINEL + "\ud800"),
        ("solution/roman.py", _SENTINEL + "\x00"),
        ("tests/test_roman.py", _SENTINEL),
        ("../outside.py", _SENTINEL),
    ],
    ids=["too-large", "non-utf8", "nul", "test-file", "outside"],
)
def test_refusals_warn_without_content(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    path: str,
    content: str,
) -> None:
    workspace = _make_workspace(
        tmp_path,
        {"solution/roman.py": b"old\n", "tests/test_roman.py": b"old\n"},
    )
    registry = _make_registry(workspace)

    with caplog.at_level(logging.DEBUG), pytest.raises(ToolExecutionError) as exc_info:
        registry.execute("write_file", {"path": path, "content": content})

    assert [r.levelno for r in caplog.records if r.levelno >= logging.WARNING] == [logging.WARNING]
    assert _SENTINEL not in str(exc_info.value)
    assert _SENTINEL not in caplog.text


def test_successful_write_does_not_log_content(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    workspace = _make_workspace(tmp_path, {"solution/roman.py": b"old\n"})
    registry = _make_registry(workspace)

    with caplog.at_level(logging.DEBUG):
        registry.execute("write_file", {"path": "solution/roman.py", "content": _SENTINEL})

    assert _SENTINEL not in caplog.text


def test_original_task_folder_unchanged(tmp_path: Path) -> None:
    target = "solution/roman.py"
    source = tmp_path / "task"
    (source / "solution").mkdir(parents=True)
    (source / target).write_bytes(b"original\n")
    workspace = create_workspace(source, [target], tmp_path / "runs")

    _make_registry(workspace).execute("write_file", {"path": target, "content": "updated\n"})

    assert (source / target).read_bytes() == b"original\n"
    assert (workspace.root / target).read_bytes() == b"updated\n"
