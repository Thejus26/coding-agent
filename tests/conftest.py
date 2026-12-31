"""Shared pytest fixtures for sample task workspaces and file snapshots."""

from __future__ import annotations

import json
import os
import stat
from collections.abc import Callable
from pathlib import Path

import pytest


def _is_link(path: Path) -> bool:
    """Return True for symlinks and Windows junctions."""
    attributes = getattr(path.lstat(), "st_file_attributes", 0)
    return path.is_symlink() or bool(attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def _snapshot_tree(root: Path) -> dict[str, bytes]:
    """Map every entry under root to its content, without following links.

    Keys are relative POSIX paths: ``name`` for a file (its bytes), ``name/`` for a
    directory and ``name@`` for a link (its target).
    """
    snapshot: dict[str, bytes] = {}
    pending = [root]
    while pending:
        for path in pending.pop().iterdir():
            key = path.relative_to(root).as_posix()
            if _is_link(path):
                snapshot[f"{key}@"] = os.fsencode(os.readlink(path))
            elif path.is_dir():
                snapshot[f"{key}/"] = b""
                pending.append(path)
            else:
                snapshot[key] = path.read_bytes()
    return snapshot


@pytest.fixture
def snapshot_tmp(tmp_path: Path) -> Callable[[], dict[str, bytes]]:
    """Return a helper that snapshots all of tmp_path: the task and the outside file."""
    return lambda: _snapshot_tree(tmp_path)


@pytest.fixture
def sample_task_dir(tmp_path: Path) -> Path:
    """Create a throwaway sample task directory plus a sibling outside file."""
    outside_file = tmp_path / "outside.txt"
    outside_file.write_text("do not touch\n", encoding="utf-8")

    task_dir = tmp_path / "sample task"
    (task_dir / "solution").mkdir(parents=True)
    (task_dir / "tests").mkdir(parents=True)

    (task_dir / "task.md").write_text(
        "# Add Numbers\n\nImplement `add(a, b)` in `solution/app.py`.\n",
        encoding="utf-8",
    )
    (task_dir / "task.json").write_text(
        json.dumps({"name": "add-numbers", "expected_tests": 2}, indent=2) + "\n",
        encoding="utf-8",
    )
    (task_dir / "solution" / "app.py").write_text(
        "def add(a: int, b: int) -> int:\n    return 0\n",
        encoding="utf-8",
    )
    (task_dir / "tests" / "test_app.py").write_text(
        "from solution.app import add\n\n"
        "def test_add_positive() -> None:\n    assert add(2, 3) == 5\n\n"
        "def test_add_zero() -> None:\n    assert add(0, 4) == 4\n",
        encoding="utf-8",
    )
    return task_dir
