"""Offline unit tests for ``build_default_registry`` and ``ToolLimits``."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest
from jsonschema import Draft202012Validator

from coding_agent.errors import ToolExecutionError, UnknownToolError
from coding_agent.tools import ToolLimits, build_default_registry
from coding_agent.tools.run_tests import RunCounter
from coding_agent.workspace import Workspace
from tests.fakes import FakeSandbox, passing_test_result

_LOOP_TOOLS = ["list_files", "read_file", "write_file", "run_tests"]
_ONE_SHOT_TOOLS = ["list_files", "read_file", "write_file"]


def _make_workspace(tmp_path: Path, extra_files: dict[str, str] | None = None) -> Workspace:
    ws_root = tmp_path / "workspace"
    ws_root.mkdir()
    files = {
        "task.md": "# Task\nImplement add.",
        "solution/solution.py": "def add(a, b):\n    return 0\n",
        "tests/test_solution.py": "def test_add(): pass\n",
    }
    if extra_files:
        files.update(extra_files)
    for rel_path, content in files.items():
        target = ws_root / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    return Workspace(root=ws_root, run_id="run-1", files=frozenset(files))


def _default_limits(**overrides: int) -> ToolLimits:
    defaults = {
        "max_file_chars": 20_000,
        "max_observation_chars": 8_000,
        "max_test_runs": 5,
    }
    defaults.update(overrides)
    return ToolLimits(**defaults)


def test_loop_registers_four_tools_in_order(tmp_path: Path) -> None:
    workspace = _make_workspace(tmp_path)
    sandbox = FakeSandbox([passing_test_result()])

    registry = build_default_registry(workspace, sandbox, "loop", _default_limits())

    assert [schema.name for schema in registry.schemas()] == _LOOP_TOOLS


def test_one_shot_omits_run_tests_and_never_calls_sandbox(tmp_path: Path) -> None:
    workspace = _make_workspace(tmp_path)
    sandbox = FakeSandbox([passing_test_result()])

    registry = build_default_registry(workspace, sandbox, "one-shot", _default_limits())

    assert [schema.name for schema in registry.schemas()] == _ONE_SHOT_TOOLS
    with pytest.raises(UnknownToolError):
        registry.execute("run_tests", {})
    assert sandbox.calls == []


def test_unknown_mode_raises_value_error(tmp_path: Path) -> None:
    workspace = _make_workspace(tmp_path)
    sandbox = FakeSandbox([passing_test_result()])

    with pytest.raises(ValueError, match="chat"):
        build_default_registry(
            workspace,
            sandbox,
            cast(Any, "chat"),
            _default_limits(),
        )


def test_separate_registries_count_test_runs_independently(tmp_path: Path) -> None:
    workspace = _make_workspace(tmp_path)
    sandbox = FakeSandbox([passing_test_result(), passing_test_result()])
    limits = _default_limits(max_test_runs=1)

    first = build_default_registry(workspace, sandbox, "loop", limits)
    second = build_default_registry(workspace, sandbox, "loop", limits)

    first_out = first.execute("run_tests", {})
    assert "Test runs left: 0." in first_out
    assert first.execute("run_tests", {}) == "No test runs left."

    second_out = second.execute("run_tests", {})
    assert "Test runs left: 0." in second_out
    assert len(sandbox.calls) == 2


def test_supplied_counter_is_incremented_by_run_tests(tmp_path: Path) -> None:
    workspace = _make_workspace(tmp_path)
    sandbox = FakeSandbox([passing_test_result()])
    counter = RunCounter()

    registry = build_default_registry(
        workspace,
        sandbox,
        "loop",
        _default_limits(max_test_runs=3),
        counter=counter,
    )

    registry.execute("run_tests", {})
    assert counter.used == 1
    assert sandbox.calls == [workspace.root]


def test_limits_reach_read_write_and_run_tests(tmp_path: Path) -> None:
    workspace = _make_workspace(tmp_path, extra_files={"solution/big.py": "x" * 50})
    long_output = "o" * 500
    sandbox = FakeSandbox(
        [
            passing_test_result(output=long_output),
            passing_test_result(output=long_output),
        ]
    )
    limits = _default_limits(
        max_file_chars=30,
        max_observation_chars=120,
        max_test_runs=1,
    )

    registry = build_default_registry(workspace, sandbox, "loop", limits)

    read_out = registry.execute("read_file", {"path": "solution/big.py"})
    assert read_out == "x" * 14 + "\n... (truncated)"

    target = "solution/solution.py"
    with pytest.raises(ToolExecutionError, match="content is too large"):
        registry.execute("write_file", {"path": target, "content": "y" * 31})
    written = registry.execute("write_file", {"path": target, "content": "y" * 30})
    assert written == f"Wrote 30 characters to {target}."

    test_out = registry.execute("run_tests", {})
    assert len(test_out) <= 120
    assert "Test runs left: 0." in test_out
    assert registry.execute("run_tests", {}) == "No test runs left."


def test_all_schemas_are_valid_strict_and_described(tmp_path: Path) -> None:
    workspace = _make_workspace(tmp_path)
    sandbox = FakeSandbox([passing_test_result()])

    registry = build_default_registry(workspace, sandbox, "loop", _default_limits())

    for schema in registry.schemas():
        assert schema.description.strip()
        assert schema.parameters.get("additionalProperties") is False
        Draft202012Validator.check_schema(schema.parameters)
