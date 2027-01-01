"""Command-line interface for running a single coding-agent task."""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import NoReturn

from coding_agent.config import (
    MAX_FILE_CHARS,
    MAX_OBSERVATION_CHARS,
    SANDBOX_CPUS,
    SANDBOX_MEMORY,
    SANDBOX_OUTPUT_LIMIT_BYTES,
    SANDBOX_PIDS_LIMIT,
    load_settings,
)
from coding_agent.errors import ConfigError, LLMError, SandboxError, TaskError
from coding_agent.llm import build_llm_client, quiet_http_client_loggers
from coding_agent.runner import RunLimits, RunResult, append_record, run_task
from coding_agent.sandbox import DockerSandbox


class _QuietArgumentParser(argparse.ArgumentParser):
    """ArgumentParser that raises SystemExit(2) without echoing raw arguments."""

    def error(self, message: str) -> NoReturn:
        raise SystemExit(2)


def _build_parser() -> _QuietArgumentParser:
    parser = _QuietArgumentParser(
        prog="coding_agent",
        description="Solve one coding task in a Docker sandbox.",
    )
    parser.add_argument("task_dir", help="Path to the task folder.")
    parser.add_argument(
        "--mode",
        choices=("loop", "one-shot"),
        default="loop",
        help="Execution mode (default: loop).",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="count",
        default=0,
        help="Increase log verbosity (-v for INFO, -vv for DEBUG).",
    )
    parser.add_argument(
        "--results",
        type=Path,
        default=Path("data/results/runs.jsonl"),
        help="Path to the JSONL results file (default: data/results/runs.jsonl).",
    )
    return parser


def _configure_logging(verbosity: int) -> logging.Handler:
    """Send this package's logs to the current stderr; the caller removes the handler."""
    if verbosity >= 2:
        level = logging.DEBUG
    elif verbosity == 1:
        level = logging.INFO
    else:
        level = logging.WARNING

    logger = logging.getLogger("coding_agent")
    logger.setLevel(level)
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    logger.addHandler(handler)
    quiet_http_client_loggers()
    return handler


def _check_results_path(path: Path) -> None:
    """Fail before any model request if the results file cannot be appended to."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("ab"):
            pass
    except OSError:
        raise ConfigError("Could not open the results file.") from None


def _workspace_display(workspaces_root: Path, run_id: str) -> str:
    workspace_path = workspaces_root / run_id
    try:
        workspace_path.resolve().relative_to(Path.cwd().resolve())
    except ValueError:
        return run_id
    return str(workspace_path)


def main(argv: Sequence[str] | None = None) -> int:
    """Run one coding-agent task and return a process exit code."""
    parser = _build_parser()
    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
    except SystemExit as exc:
        if exc.code == 0:
            return 0
        print("Error: invalid arguments.", file=sys.stderr)
        return 2

    handler = _configure_logging(args.verbose)
    try:
        return _solve(args)
    finally:
        logging.getLogger("coding_agent").removeHandler(handler)


def _solve(args: argparse.Namespace) -> int:
    """Run the parsed request, print the summary, and map errors to exit codes."""
    workspaces_root = Path("data/workspaces")

    try:
        settings = load_settings()
        llm = build_llm_client(settings)
        sandbox = DockerSandbox(
            image=settings.sandbox_image,
            timeout_seconds=settings.test_timeout_seconds,
            memory=SANDBOX_MEMORY,
            cpus=SANDBOX_CPUS,
            pids_limit=SANDBOX_PIDS_LIMIT,
            output_limit_bytes=SANDBOX_OUTPUT_LIMIT_BYTES,
        )
        limits = RunLimits(
            max_iterations=settings.max_iterations,
            max_test_runs=settings.max_test_runs,
            max_file_chars=MAX_FILE_CHARS,
            max_observation_chars=MAX_OBSERVATION_CHARS,
        )

        _check_results_path(args.results)

        def _record(result: RunResult) -> None:
            append_record(result, args.results, model=settings.model_name)

        result = run_task(
            Path(args.task_dir),
            llm=llm,
            sandbox=sandbox,
            mode=args.mode,
            limits=limits,
            workspaces_root=workspaces_root,
            record=_record,
        )
    except KeyboardInterrupt:
        print("Error: interrupted.", file=sys.stderr)
        return 130
    except ConfigError:
        print("Error: configuration or results file error.", file=sys.stderr)
        return 3
    except SandboxError:
        print("Error: Docker sandbox error.", file=sys.stderr)
        return 5
    except TaskError:
        print("Error: invalid task folder.", file=sys.stderr)
        return 6
    except LLMError:
        print("Error: LLM request failed.", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Error: unexpected {type(exc).__name__}.", file=sys.stderr)
        return 1

    print(f"Outcome: {result.outcome}")
    print(f"Test runs: {result.test_runs}")
    print(f"Model turns: {result.model_turns}")
    print(f"Workspace: {_workspace_display(workspaces_root, result.run_id)}")
    return 0 if result.outcome == "passed" else 4
