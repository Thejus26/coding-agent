"""Offline unit tests for the ``run_tests`` tool."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from coding_agent.errors import InvalidArgumentsError, SandboxError
from coding_agent.models import TestResult
from coding_agent.tools.registry import ToolRegistry
from coding_agent.tools.run_tests import RunCounter, run_tests_tool
from tests.fakes import (
    FakeSandbox,
    failing_test_result,
    passing_test_result,
    syntax_error_test_result,
    timeout_test_result,
)


def _make_registry(
    sandbox: FakeSandbox,
    workspace_root: Path,
    counter: RunCounter,
    *,
    max_runs: int = 5,
    max_chars: int = 8000,
) -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(
        run_tests_tool(
            sandbox,
            workspace_root,
            counter,
            max_runs=max_runs,
            max_chars=max_chars,
        )
    )
    return registry


def test_pass_returns_counts_and_output(tmp_path: Path) -> None:
    sandbox = FakeSandbox([passing_test_result(passed=3, output="3 passed in 0.05s")])
    counter = RunCounter()
    registry = _make_registry(sandbox, tmp_path, counter)

    result = registry.execute("run_tests", {})

    assert result == (
        "3 passed, 0 failed, 0 errors, 0 skipped. Exit code 0. Test runs left: 4.\n"
        "3 passed in 0.05s"
    )
    assert counter.used == 1
    assert sandbox.calls == [tmp_path]


def test_failure_syntax_error_and_timeout_are_normal_results(tmp_path: Path) -> None:
    sandbox = FakeSandbox(
        [
            failing_test_result(passed=1, failed=2, output="FAILED a\nFAILED b"),
            syntax_error_test_result(output="SyntaxError: invalid syntax"),
            timeout_test_result(output="timed out after 10s"),
        ]
    )
    counter = RunCounter()
    registry = _make_registry(sandbox, tmp_path, counter)

    fail_out = registry.execute("run_tests", {})
    err_out = registry.execute("run_tests", {})
    timeout_out = registry.execute("run_tests", {})

    assert fail_out.startswith(
        "1 passed, 2 failed, 0 errors, 0 skipped. Exit code 1. Test runs left: 4.\nFAILED a"
    )
    assert err_out.startswith(
        "0 passed, 0 failed, 1 errors, 0 skipped. Exit code 2. Test runs left: 3.\nSyntaxError:"
    )
    assert timeout_out.startswith(
        "0 passed, 0 failed, 0 errors, 0 skipped. Exit code 124. Test runs left: 2.\ntimed out"
    )
    assert counter.used == 3


def test_long_output_is_middle_truncated_within_max_chars(tmp_path: Path) -> None:
    first = "FIRST_FAILURE_MARKER\n"
    middle = "x" * 2000
    last = "\nLAST_FAILURE_MARKER"
    sandbox = FakeSandbox([failing_test_result(output=f"{first}{middle}{last}")])
    counter = RunCounter()
    max_chars = 300
    registry = _make_registry(sandbox, tmp_path, counter, max_chars=max_chars)

    result = registry.execute("run_tests", {})

    assert len(result) <= max_chars
    assert result.startswith(
        "1 passed, 2 failed, 0 errors, 0 skipped. Exit code 1. Test runs left: 4.\n"
    )
    assert "FIRST_FAILURE_MARKER" in result
    assert "LAST_FAILURE_MARKER" in result
    assert "truncated" in result


@pytest.mark.parametrize("max_chars", [10, 72, 73, 74, 90, 120])
def test_tiny_cap_never_raises_and_is_respected(tmp_path: Path, max_chars: int) -> None:
    header = "1 passed, 2 failed, 0 errors, 0 skipped. Exit code 1. Test runs left: 4."
    sandbox = FakeSandbox([failing_test_result(output="x" * 100)])
    registry = _make_registry(sandbox, tmp_path, RunCounter(), max_chars=max_chars)

    result = registry.execute("run_tests", {})

    assert len(result) <= max_chars
    assert result.startswith(header[:max_chars])


def test_truncation_logs_one_warning_without_output(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    sandbox = FakeSandbox([failing_test_result(output="SECRET_LINE\n" * 100)])
    registry = _make_registry(sandbox, tmp_path, RunCounter(), max_chars=300)

    with caplog.at_level(logging.DEBUG, logger="coding_agent.tools.run_tests"):
        registry.execute("run_tests", {})

    warnings = [rec for rec in caplog.records if rec.levelno == logging.WARNING]
    assert [rec.getMessage() for rec in warnings] == ["Test output truncated: run=1"]
    assert "SECRET_LINE" not in caplog.text


def test_control_characters_are_removed(tmp_path: Path) -> None:
    sandbox = FakeSandbox([passing_test_result(output="ok\x00\x07\x1b[31m\nnext\tline")])
    counter = RunCounter()
    registry = _make_registry(sandbox, tmp_path, counter)

    result = registry.execute("run_tests", {})

    assert "\x00" not in result
    assert "\x07" not in result
    assert "\x1b" not in result
    assert "ok[31m\nnext\tline" in result


def test_sixth_call_is_refused_without_calling_sandbox(tmp_path: Path) -> None:
    sandbox = FakeSandbox([passing_test_result()] * 6)
    counter = RunCounter()
    registry = _make_registry(sandbox, tmp_path, counter, max_runs=5)

    for _ in range(5):
        out = registry.execute("run_tests", {})
        assert "Exit code 0." in out

    refused = registry.execute("run_tests", {})

    assert refused == "No test runs left."
    assert counter.used == 5
    assert len(sandbox.calls) == 5


def test_sandbox_error_increments_counter_and_passes_through(tmp_path: Path) -> None:
    sandbox = FakeSandbox([SandboxError("docker daemon unavailable")])
    counter = RunCounter()
    registry = _make_registry(sandbox, tmp_path, counter)

    with pytest.raises(SandboxError, match="docker daemon unavailable"):
        registry.execute("run_tests", {})

    assert counter.used == 1
    assert len(sandbox.calls) == 1


def test_extra_arguments_are_refused_without_sandbox_call(tmp_path: Path) -> None:
    sandbox = FakeSandbox([passing_test_result()])
    counter = RunCounter()
    registry = _make_registry(sandbox, tmp_path, counter)

    with pytest.raises(InvalidArgumentsError, match="unexpected extra field"):
        registry.execute("run_tests", {"path": "tests/test_a.py"})

    assert counter.used == 0
    assert sandbox.calls == []


def test_empty_output_returns_only_first_line(tmp_path: Path) -> None:
    sandbox = FakeSandbox(
        [
            TestResult(
                exit_code=0,
                passed=2,
                failed=0,
                errors=0,
                skipped=0,
                timed_out=False,
                output="",
            )
        ]
    )
    counter = RunCounter()
    registry = _make_registry(sandbox, tmp_path, counter)

    result = registry.execute("run_tests", {})

    assert result == "2 passed, 0 failed, 0 errors, 0 skipped. Exit code 0. Test runs left: 4."


def test_logs_omit_test_output(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    secret_output = "SUPER_SECRET_TEST_OUTPUT_12345"
    sandbox = FakeSandbox([failing_test_result(output=secret_output)])
    counter = RunCounter()
    registry = _make_registry(sandbox, tmp_path, counter)

    with caplog.at_level(logging.DEBUG, logger="coding_agent.tools.run_tests"):
        registry.execute("run_tests", {})

    for field in (
        "Test run 1/5 finished",
        "passed=1",
        "failed=2",
        "errors=0",
        "skipped=0",
        "exit_code=1",
        "timed_out=False",
        "duration=",
    ):
        assert field in caplog.text
    assert secret_output not in caplog.text
    assert not [rec for rec in caplog.records if rec.levelno >= logging.WARNING]
