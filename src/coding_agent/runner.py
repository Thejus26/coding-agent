"""Single-task runner: loads a task, runs the agent in a workspace, and grades it."""

from __future__ import annotations

import json
import logging
import os
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from coding_agent.agent import Agent, build_system_prompt
from coding_agent.errors import ConfigError, LLMError, MaxIterationsError, SandboxError
from coding_agent.llm import LLMClient
from coding_agent.logtext import safe_log_text
from coding_agent.models import Message
from coding_agent.sandbox import Sandbox
from coding_agent.task import load_task
from coding_agent.tools import ToolLimits, build_default_registry
from coding_agent.tools.run_tests import RunCounter
from coding_agent.workspace import create_workspace

logger = logging.getLogger(__name__)

Mode = Literal["loop", "one-shot"]
Outcome = Literal["passed", "failed", "error"]
StopReason = Literal["final_answer", "max_iterations", "llm_error", "sandbox_error"]


@dataclass(frozen=True)
class RunLimits:
    """Per-run iteration, test-run, and character budgets."""

    max_iterations: int
    max_test_runs: int
    max_file_chars: int
    max_observation_chars: int


@dataclass(frozen=True)
class RunResult:
    """Outcome and telemetry from running and grading a single task."""

    task: str
    mode: Mode
    run_id: str
    outcome: Outcome
    stop_reason: StopReason
    test_runs: int
    model_turns: int
    duration_seconds: float
    prompt_tokens: int | None
    completion_tokens: int | None
    history: tuple[Message, ...]


def _build_result(
    *,
    task_name: str,
    mode: Mode,
    run_id: str,
    outcome: Outcome,
    stop_reason: StopReason,
    counter: RunCounter,
    agent: Agent,
    started: float,
) -> RunResult:
    """Snapshot an immutable RunResult from the current agent and counter state."""
    return RunResult(
        task=task_name,
        mode=mode,
        run_id=run_id,
        outcome=outcome,
        stop_reason=stop_reason,
        test_runs=counter.used,
        model_turns=agent.turns,
        duration_seconds=time.monotonic() - started,
        prompt_tokens=agent.prompt_tokens,
        completion_tokens=agent.completion_tokens,
        history=agent.history,
    )


def _record_error(record: Callable[[RunResult], None] | None, result: RunResult) -> None:
    """Record a failed run without letting a recording failure replace the run's own error."""
    if record is None:
        return
    try:
        record(result)
    except Exception as exc:
        # Type name only: the message of an OSError can hold a host path.
        logger.error("Could not record failed run: error=%s", type(exc).__name__)


def run_task(
    task_dir: Path,
    *,
    llm: LLMClient,
    sandbox: Sandbox,
    mode: Mode,
    limits: RunLimits,
    workspaces_root: Path,
    record: Callable[[RunResult], None] | None = None,
) -> RunResult:
    """Load, execute, and grade one task inside an isolated workspace."""
    task = load_task(task_dir, max_file_chars=limits.max_file_chars)
    files_to_copy = ("task.md", *task.solution_files, *task.test_files)
    workspace = create_workspace(task.root, files_to_copy, workspaces_root)

    counter = RunCounter()
    tool_limits = ToolLimits(
        max_file_chars=limits.max_file_chars,
        max_observation_chars=limits.max_observation_chars,
        max_test_runs=limits.max_test_runs,
    )
    registry = build_default_registry(workspace, sandbox, mode, tool_limits, counter=counter)
    system_prompt = build_system_prompt(
        mode,
        max_iterations=limits.max_iterations,
        max_test_runs=limits.max_test_runs,
    )
    agent = Agent(
        llm,
        registry,
        system_prompt=system_prompt,
        max_iterations=limits.max_iterations,
        max_observation_chars=limits.max_observation_chars,
    )

    started = time.monotonic()
    stop_reason: StopReason
    try:
        agent.run(task.description)
        stop_reason = "final_answer"
    except MaxIterationsError:
        stop_reason = "max_iterations"
    except LLMError:
        error_result = _build_result(
            task_name=task.name,
            mode=mode,
            run_id=workspace.run_id,
            outcome="error",
            stop_reason="llm_error",
            counter=counter,
            agent=agent,
            started=started,
        )
        _record_error(record, error_result)
        raise
    except SandboxError:
        error_result = _build_result(
            task_name=task.name,
            mode=mode,
            run_id=workspace.run_id,
            outcome="error",
            stop_reason="sandbox_error",
            counter=counter,
            agent=agent,
            started=started,
        )
        _record_error(record, error_result)
        raise

    # Grade directly against the workspace; never count this run in counter.used.
    try:
        grading = sandbox.run_tests(workspace.root)
    except SandboxError:
        error_result = _build_result(
            task_name=task.name,
            mode=mode,
            run_id=workspace.run_id,
            outcome="error",
            stop_reason="sandbox_error",
            counter=counter,
            agent=agent,
            started=started,
        )
        _record_error(record, error_result)
        raise

    passed = grading.exit_code == 0 and grading.passed == task.expected_tests
    outcome: Outcome = "passed" if passed else "failed"
    result = _build_result(
        task_name=task.name,
        mode=mode,
        run_id=workspace.run_id,
        outcome=outcome,
        stop_reason=stop_reason,
        counter=counter,
        agent=agent,
        started=started,
    )
    logger.info(
        "Run finished: task=%s mode=%s run_id=%s outcome=%s stop_reason=%s "
        "test_runs=%d model_turns=%d duration=%.3fs",
        safe_log_text(result.task),
        result.mode,
        result.run_id,
        result.outcome,
        result.stop_reason,
        result.test_runs,
        result.model_turns,
        result.duration_seconds,
    )
    if record is not None:
        record(result)
    return result


def append_record(result: RunResult, path: Path, *, model: str) -> None:
    """Append one run summary as a UTF-8 JSON line without rewriting earlier lines."""
    record = {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "run_id": result.run_id,
        "task": result.task,
        "mode": result.mode,
        "model": model,
        "outcome": result.outcome,
        "stop_reason": result.stop_reason,
        "test_runs": result.test_runs,
        "model_turns": result.model_turns,
        "duration_seconds": result.duration_seconds,
        "prompt_tokens": result.prompt_tokens,
        "completion_tokens": result.completion_tokens,
    }
    line = json.dumps(record) + "\n"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        # Binary mode keeps "\n" line endings on every platform.
        with path.open("a+b") as handle:
            # A write cut short leaves no newline; start a new line so this record survives.
            if handle.tell() > 0:
                handle.seek(-1, os.SEEK_END)
                if handle.read(1) != b"\n":
                    line = "\n" + line
            handle.write(line.encode("utf-8"))
    except OSError:
        raise ConfigError("Could not write run record.") from None
