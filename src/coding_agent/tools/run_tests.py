"""The ``run_tests`` tool: executes task tests in the sandbox with a run budget."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from pathlib import Path

from coding_agent.models import ToolSchema
from coding_agent.sandbox import Sandbox
from coding_agent.tools._text import clean_text, truncate_middle
from coding_agent.tools.registry import ToolFunction

logger = logging.getLogger(__name__)

_NO_RUNS_LEFT_MESSAGE = "No test runs left."

_RUN_TESTS_SCHEMA = ToolSchema(
    name="run_tests",
    description="Run the task's tests in the sandbox and return the counts and output.",
    parameters={
        "type": "object",
        "properties": {},
        "additionalProperties": False,
    },
)


@dataclass
class RunCounter:
    """Mutable count of sandbox test runs executed in a task run."""

    used: int = 0


def run_tests_tool(
    sandbox: Sandbox,
    workspace_root: Path,
    counter: RunCounter,
    *,
    max_runs: int,
    max_chars: int,
) -> ToolFunction:
    """Build the ``run_tests`` tool bound to ``sandbox`` and ``workspace_root``."""

    def _handle() -> str:
        if counter.used >= max_runs:
            return _NO_RUNS_LEFT_MESSAGE

        counter.used += 1
        run_number = counter.used
        started = time.monotonic()
        result = sandbox.run_tests(workspace_root)
        duration = time.monotonic() - started

        logger.info(
            "Test run %d/%d finished: passed=%d failed=%d errors=%d skipped=%d "
            "exit_code=%d timed_out=%s duration=%.3fs",
            run_number,
            max_runs,
            result.passed,
            result.failed,
            result.errors,
            result.skipped,
            result.exit_code,
            result.timed_out,
            duration,
        )

        runs_left = max_runs - counter.used
        header = (
            f"{result.passed} passed, {result.failed} failed, {result.errors} errors, "
            f"{result.skipped} skipped. Exit code {result.exit_code}. Test runs left: {runs_left}."
        )

        cleaned = clean_text(result.output)
        if not cleaned:
            return header[:max_chars]

        body_budget = max_chars - len(header) - 1
        if len(cleaned) > body_budget:
            logger.warning("Test output truncated: run=%d", run_number)

        try:
            body = truncate_middle(cleaned, body_budget)
        except ValueError:  # no room for the truncation marker; keep the counts
            return header[:max_chars]
        return f"{header}\n{body}"

    return ToolFunction(schema=_RUN_TESTS_SCHEMA, handler=_handle)
