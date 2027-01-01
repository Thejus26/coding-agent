"""Batch runner for running all measured tasks in loop and one-shot modes."""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Callable, Sequence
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
from coding_agent.errors import ConfigError, LLMError, RateLimitError, SandboxError, TaskError
from coding_agent.llm import LLMClient, build_llm_client, quiet_http_client_loggers
from coding_agent.logtext import safe_log_text
from coding_agent.models import LLMResponse, Message, ToolSchema
from coding_agent.runner import RunLimits, RunResult, append_record, run_task
from coding_agent.sandbox import DockerSandbox
from coding_agent.task import load_task

MEASURED_TASKS: tuple[str, ...] = (
    "roman-numerals",
    "run-length-encoding",
    "balanced-brackets",
    "word-frequency",
    "merge-intervals",
    "lru-cache",
    "matrix-spiral",
    "semver-compare",
    "csv-line-parser",
    "bank-ledger",
    "expression-evaluator",
    "text-justify",
    "business-days",
    "toposort-with-cycles",
)
MODES: tuple[str, ...] = ("loop", "one-shot")
DEFAULT_RUNS = 3
DEFAULT_RESULTS = Path("data/results/runs.jsonl")
MAX_CONSECUTIVE_ERRORS = 3
# Keep request rate below 15 req/min (4.5 s spacing).
MIN_REQUEST_INTERVAL_SECONDS = 4.5
RESUME_MESSAGE = "Re-run the same command to resume."


class PacedLLMClient:
    """LLMClient wrapper that enforces a minimum interval between requests."""

    def __init__(
        self,
        inner: LLMClient,
        *,
        min_interval: float = MIN_REQUEST_INTERVAL_SECONDS,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._inner = inner
        self._min_interval = min_interval
        self._sleep = sleep
        self._clock = clock
        self._last_request_time: float | None = None

    def send(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSchema],
        system: str,
    ) -> LLMResponse:
        """Wait out the interval since the last call ended, then send."""
        if self._last_request_time is not None and self._min_interval > 0:
            elapsed = self._clock() - self._last_request_time
            remaining = self._min_interval - elapsed
            if remaining > 0:
                self._sleep(remaining)
        try:
            return self._inner.send(messages, tools, system)
        finally:
            # Timed from the end, so the client's own retries inside send do not eat the gap.
            self._last_request_time = self._clock()


def load_completed_counts(
    results_path: Path,
    *,
    model: str,
) -> tuple[dict[tuple[str, str], int], int]:
    """Count completed (passed/failed) runs per (task, mode) for the given model."""
    counts: dict[tuple[str, str], int] = {}
    broken_lines = 0
    try:
        data = results_path.read_bytes()
    except FileNotFoundError:
        return counts, broken_lines
    except OSError:
        raise ConfigError("Could not read the results file.") from None

    # An editor may add a byte order mark; it is not part of the first record.
    for line_no, raw_line in enumerate(data.removeprefix(b"\xef\xbb\xbf").split(b"\n"), start=1):
        if not raw_line.strip():
            continue
        try:
            record = json.loads(raw_line.decode("utf-8"))
        except (ValueError, RecursionError):
            record = None
        if not isinstance(record, dict):
            broken_lines += 1
            print(f"Warning: skipped broken record on line {line_no}.", file=sys.stderr)
            continue
        if record.get("model") != model:
            continue
        if record.get("outcome") not in ("passed", "failed"):
            continue
        task = record.get("task")
        mode = record.get("mode")
        if isinstance(task, str) and isinstance(mode, str):
            key = (task, mode)
            counts[key] = counts.get(key, 0) + 1
    return counts, broken_lines


def check_results_path(path: Path) -> None:
    """Fail before any model request if the results file cannot be appended to."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("ab"):
            pass
    except OSError:
        raise ConfigError("Could not open the results file.") from None


def resolve_task_names(raw_names: Sequence[str], tasks_root: Path) -> tuple[str, ...]:
    """Load every task and return its folder name once, as run records will hold it."""
    names: list[str] = []
    for raw in raw_names:
        name = raw.rstrip("/\\")
        if name in ("", ".", "..") or Path(name).name != name:
            # Not echoed: a path could name a host folder.
            raise TaskError("Task arguments must be plain folder names.")
        try:
            task = load_task(tasks_root / name, max_file_chars=MAX_FILE_CHARS)
        except TaskError:
            raise TaskError(f"Invalid task folder: {safe_log_text(name)}") from None
        names.append(task.name)
    return tuple(dict.fromkeys(names))


def build_plan(
    tasks: Sequence[str],
    runs_per_mode: int,
    completed_counts: dict[tuple[str, str], int],
) -> list[tuple[str, str]]:
    """Return the remaining (task, mode) runs needed."""
    plan: list[tuple[str, str]] = []
    for task in tasks:
        for mode in MODES:
            done = completed_counts.get((task, mode), 0)
            missing = max(0, runs_per_mode - done)
            for _ in range(missing):
                plan.append((task, mode))
    return plan


class _QuietArgumentParser(argparse.ArgumentParser):
    """ArgumentParser that raises SystemExit(2) without echoing raw arguments."""

    def error(self, message: str) -> NoReturn:
        raise SystemExit(2)


def _build_parser() -> argparse.ArgumentParser:
    parser = _QuietArgumentParser(
        prog="run_all",
        description="Run coding-agent across the measured task set.",
    )
    parser.add_argument(
        "tasks",
        nargs="*",
        help="Optional task names to run instead of the default measured set.",
    )
    parser.add_argument(
        "--runs",
        type=int,
        default=DEFAULT_RUNS,
        help=f"Runs per task per mode (default: {DEFAULT_RUNS}).",
    )
    parser.add_argument(
        "--results",
        type=Path,
        default=DEFAULT_RESULTS,
        help=f"Path to JSONL results file (default: {DEFAULT_RESULTS}).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List the full plan, ignoring finished runs, without calling the model or Docker.",
    )
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> int:
    """Run the batch experiment and return 0 when no runs remain."""
    try:
        return _run_batch(argv, sleep=sleep, clock=clock)
    except KeyboardInterrupt:
        print(f"Interrupted. {RESUME_MESSAGE}", file=sys.stderr)
        return 130
    except Exception as exc:
        # Type name only: the message can hold a host path.
        print(f"Error: unexpected {type(exc).__name__}.", file=sys.stderr)
        return 1


def _run_batch(
    argv: Sequence[str] | None,
    *,
    sleep: Callable[[float], None],
    clock: Callable[[], float],
) -> int:
    parser = _build_parser()
    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
    except SystemExit as exc:
        if exc.code == 0:
            return 0
        print("Error: invalid arguments.", file=sys.stderr)
        return 2
    if args.runs < 1:
        print("Error: --runs must be at least 1.", file=sys.stderr)
        return 2

    tasks_root = Path("tasks")
    try:
        tasks = resolve_task_names(args.tasks or MEASURED_TASKS, tasks_root)
    except TaskError as exc:
        # These messages are written above and hold no host path.
        print(f"Error: {exc}", file=sys.stderr)
        return 6

    if args.dry_run:
        plan = build_plan(tasks, args.runs, {})
        for task_name, mode in plan:
            print(f"{task_name} ({mode})")
        print(f"Planned: {len(plan)}")
        return 0

    quiet_http_client_loggers()
    try:
        settings = load_settings()
        check_results_path(args.results)
        completed_counts, _ = load_completed_counts(args.results, model=settings.model_name)
        plan = build_plan(tasks, args.runs, completed_counts)
        if not plan:
            print("Done: 0, Remaining: 0, Errors: 0")
            return 0

        llm = PacedLLMClient(
            build_llm_client(settings),
            min_interval=MIN_REQUEST_INTERVAL_SECONDS,
            sleep=sleep,
            clock=clock,
        )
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
    except ConfigError:
        print("Error: configuration or results file error.", file=sys.stderr)
        return 3
    except SandboxError:
        print("Error: Docker sandbox error.", file=sys.stderr)
        return 5

    done_count = 0
    error_count = 0
    consecutive_errors = 0
    workspaces_root = Path("data/workspaces")

    def _record(result: RunResult) -> None:
        append_record(result, args.results, model=settings.model_name)

    for task_name, mode in plan:
        try:
            run_task(
                tasks_root / task_name,
                llm=llm,
                sandbox=sandbox,
                mode=mode,
                limits=limits,
                workspaces_root=workspaces_root,
                record=_record,
            )
        except RateLimitError:
            error_count += 1
            print(f"Rate limit reached. {RESUME_MESSAGE}", file=sys.stderr)
            break
        except SandboxError:
            error_count += 1
            print("Error: Docker sandbox error.", file=sys.stderr)
            break
        except ConfigError:
            error_count += 1
            print("Error: failed to write results.", file=sys.stderr)
            break
        except TaskError:
            error_count += 1
            print(f"Error: invalid task folder: {safe_log_text(task_name)}", file=sys.stderr)
            break
        except LLMError:
            error_count += 1
            consecutive_errors += 1
            if consecutive_errors >= MAX_CONSECUTIVE_ERRORS:
                print("Error: too many consecutive LLM errors.", file=sys.stderr)
                break
            continue
        except KeyboardInterrupt:
            print(f"Interrupted. {RESUME_MESSAGE}", file=sys.stderr)
            print(f"Done: {done_count}, Remaining: {len(plan) - done_count}, Errors: {error_count}")
            return 130
        except Exception as exc:
            error_count += 1
            print(f"Error: unexpected {type(exc).__name__}.", file=sys.stderr)
            break

        done_count += 1
        consecutive_errors = 0

    remaining = len(plan) - done_count
    print(f"Done: {done_count}, Remaining: {remaining}, Errors: {error_count}")
    return 0 if remaining == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
