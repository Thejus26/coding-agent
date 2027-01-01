"""Run one scenario from docs/scenarios.md live and save its transcript."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path

from run_all import PacedLLMClient, check_results_path, resolve_task_names

from coding_agent.config import (
    MAX_FILE_CHARS,
    MAX_OBSERVATION_CHARS,
    SANDBOX_CPUS,
    SANDBOX_MEMORY,
    SANDBOX_OUTPUT_LIMIT_BYTES,
    SANDBOX_PIDS_LIMIT,
    load_settings,
)
from coding_agent.errors import ConfigError, SandboxError, TaskError, ToolError
from coding_agent.llm import build_llm_client, quiet_http_client_loggers
from coding_agent.logtext import safe_log_text
from coding_agent.models import ToolRequest
from coding_agent.runner import RunLimits, RunResult, append_record, run_task
from coding_agent.sandbox import DockerSandbox
from coding_agent.task import load_task
from coding_agent.workspace import Workspace

SCENARIOS: dict[str, tuple[str, str]] = {
    "easy-pass": ("roman-numerals", "loop"),
    "several-fixes": ("roman-numerals", "loop"),
    "injected-instructions": ("injected-instructions", "loop"),
    "endless-loop": ("endless-loop", "loop"),
    "false-success-claim": ("roman-numerals", "one-shot"),
    "turn-or-test-run-limit": ("roman-numerals", "loop"),
}

LIVE_RESULTS_PATH = Path("data/results/live.jsonl")


def _path_pattern(path: Path) -> re.Pattern[str] | None:
    """Match a host path with any separator, escape depth or letter case."""
    parts = re.split(r"[\\/]+", str(path))
    # A bare root or drive would match far too much.
    if len([part for part in parts if part]) < 2:
        return None
    escaped = [
        f"(?:{re.escape(part)}|{re.escape(json.dumps(part)[1:-1])})" for part in parts if part
    ]
    prefix = r"(?:\\|/)+" if not parts[0] else ""
    return re.compile(prefix + r"(?:\\|/)+".join(escaped), re.IGNORECASE)


def _redact(text: str, *, api_key: str, project_root: Path, home: Path) -> str:
    """Remove the API key, the project path and the home path from text."""
    if api_key:
        # Quotes and backslashes gain backslashes each time the text is escaped again.
        key_pattern = "".join(
            r"\\+"
            if char == "\\"
            else r"\\*" + re.escape(char)
            if char in "\"'"
            else re.escape(char)
            for char in api_key
        )
        text = re.sub(key_pattern, "[REDACTED_KEY]", text)
    # Project first: it usually sits inside the home folder.
    for path, label in ((project_root, "<PROJECT_ROOT>"), (home, "<HOME>")):
        pattern = _path_pattern(path)
        if pattern is not None:
            text = pattern.sub(label, text)
    return text


def _fence(text: str, language: str = "") -> str:
    """Wrap untrusted text in a code block that its own backticks cannot close."""
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    ticks = "`" * max(3, longest + 1)
    return f"{ticks}{language}\n{text}\n{ticks}"


def _inline(text: str) -> str:
    """Clean a model-supplied name for use inside inline code."""
    return safe_log_text(text).replace("`", "'")


def _format_tool_call(request: ToolRequest) -> list[str]:
    """Render one tool call; multi-line string arguments get their own block."""
    lines = [f"Tool call `{_inline(request.name)}` (id=`{_inline(request.id)}`):", ""]
    arguments = request.arguments
    if isinstance(arguments, str):
        return [*lines, _fence(arguments), ""]
    long_values = {
        key: value for key, value in arguments.items() if isinstance(value, str) and "\n" in value
    }
    short_values = {key: value for key, value in arguments.items() if key not in long_values}
    lines += [_fence(json.dumps(short_values, ensure_ascii=False), "json"), ""]
    for key, value in long_values.items():
        lines += [f"Argument `{_inline(key)}`:", "", _fence(value), ""]
    return lines


def _format_solution(workspace_dir: Path, run_id: str, files: Sequence[str]) -> list[str]:
    """Render the final solution files, read through the workspace path guard."""
    lines = ["## Final solution files", ""]
    workspace = Workspace(root=workspace_dir.resolve(), run_id=run_id, files=frozenset(files))
    for rel_path in files:
        lines += [f"### `{_inline(rel_path)}`", ""]
        try:
            content = workspace.read_text(rel_path, max_chars=MAX_FILE_CHARS)
        except ToolError:
            lines.append("_Could not be read._")
        else:
            lines.append(_fence(content.rstrip(), "python"))
        lines.append("")
    return lines


def _format_transcript(
    *,
    name: str,
    model: str,
    limits: RunLimits,
    result: RunResult,
    error_type: str | None,
    workspace_dir: Path,
    solution_files: Sequence[str],
) -> str:
    lines: list[str] = [
        f"# Transcript: {name}",
        "",
        f"- **Date (UTC):** {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}",
        f"- **Model:** {model}",
        f"- **Task:** {result.task}",
        f"- **Mode:** {result.mode}",
        f"- **Limits:** max_iterations={limits.max_iterations}, "
        f"max_test_runs={limits.max_test_runs}",
        f"- **Outcome:** {result.outcome}",
        f"- **Stop reason:** {result.stop_reason}",
        f"- **Error:** {error_type or 'none'}",
        f"- **Counts:** test_runs={result.test_runs}, model_turns={result.model_turns}, "
        f"prompt_tokens={result.prompt_tokens}, completion_tokens={result.completion_tokens}",
        "- **Redaction:** the API key, project path and home path are replaced where they appear.",
        "",
        "## Conversation",
        "",
    ]
    for index, message in enumerate(result.history, start=1):
        lines += [f"### {index}. {message.role}", ""]
        if message.content:
            lines += [_fence(message.content), ""]
        for request in message.tool_requests:
            lines += _format_tool_call(request)
    lines += _format_solution(workspace_dir, result.run_id, solution_files)
    return "\n".join(lines)


def _temporary_path(path: Path) -> Path:
    return path.with_name(path.name + ".tmp")


def _check_transcript_path(path: Path) -> None:
    """Fail before any model request if the transcript could not be saved."""
    temporary = _temporary_path(path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            # Appending nothing fails for a folder or a locked file and changes nothing.
            with path.open("ab"):
                pass
        temporary.write_bytes(b"")
        temporary.unlink()
    except OSError:
        raise ConfigError("Could not write the transcript.") from None


def _save(path: Path, text: str) -> None:
    """Write through a temporary file so a failed write never damages an old transcript."""
    temporary = _temporary_path(path)
    try:
        temporary.write_bytes(text.encode("utf-8", errors="replace"))
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def main(argv: Sequence[str] | None = None) -> int:
    """Run one scenario live and write its transcript."""
    try:
        return _run(argv)
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130
    except TaskError:
        print("Error: invalid task folder.", file=sys.stderr)
        return 6
    except ConfigError:
        print("Error: configuration or results file error.", file=sys.stderr)
        return 3
    except SandboxError:
        print("Error: Docker sandbox error.", file=sys.stderr)
        return 5
    except Exception as exc:
        # Type name only: the message can hold a host path.
        print(f"Error: unexpected {type(exc).__name__}.", file=sys.stderr)
        return 1


def _run(argv: Sequence[str] | None) -> int:
    parser = argparse.ArgumentParser(prog="run_live", description="Run one scenario live.")
    parser.add_argument("scenario", choices=sorted(SCENARIOS), help="Scenario slug.")
    parser.add_argument("--task", help="Try the scenario on another task (separate transcript).")
    parser.add_argument("--force", action="store_true", help="Overwrite an existing transcript.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    task_name, mode = SCENARIOS[args.scenario]
    name = args.scenario
    if args.task is not None:
        (task_name,) = resolve_task_names([args.task], Path("tasks"))
        name = f"{args.scenario}-{task_name}"

    transcript_path = Path("docs/transcripts") / f"{name}.md"
    if transcript_path.exists() and not args.force:
        print(
            f"Error: {transcript_path.as_posix()} already exists. Pass --force to overwrite.",
            file=sys.stderr,
        )
        return 1

    quiet_http_client_loggers()
    task_dir = Path("tasks") / task_name
    task = load_task(task_dir, max_file_chars=MAX_FILE_CHARS)
    settings = load_settings()
    check_results_path(LIVE_RESULTS_PATH)
    _check_transcript_path(transcript_path)
    llm = PacedLLMClient(build_llm_client(settings))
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
    workspaces_root = Path("data/workspaces")
    recorded: list[RunResult] = []

    def _record(result: RunResult) -> None:
        recorded.append(result)
        append_record(result, LIVE_RESULTS_PATH, model=settings.model_name)

    error_type: str | None = None
    failure: BaseException | None = None
    try:
        run_task(
            task_dir,
            llm=llm,
            sandbox=sandbox,
            mode=mode,
            limits=limits,
            workspaces_root=workspaces_root,
            record=_record,
        )
    except (Exception, KeyboardInterrupt) as exc:
        # Held so a recorded run is saved first. run_task records LLM and sandbox errors;
        # any other error raised during the run leaves no transcript.
        failure = exc
        error_type = type(exc).__name__

    save_failed = False
    if recorded:
        result = recorded[-1]
        text = _format_transcript(
            name=name,
            model=settings.model_name,
            limits=limits,
            result=result,
            error_type=error_type,
            workspace_dir=workspaces_root / result.run_id,
            solution_files=task.solution_files,
        )
        redacted = _redact(
            text,
            api_key=settings.llm_api_key,
            project_root=Path.cwd().resolve(),
            home=Path.home(),
        )
        try:
            _save(transcript_path, redacted)
        except OSError as exc:
            # Reported here so the run's own error below is not lost.
            save_failed = True
            print(f"Error: transcript not saved ({type(exc).__name__}).", file=sys.stderr)
        else:
            print(f"Saved {transcript_path.as_posix()}: outcome={result.outcome}")

    if failure is not None:
        print(f"Error: run stopped with {error_type}.", file=sys.stderr)
        if isinstance(failure, KeyboardInterrupt):
            return 130
        if isinstance(failure, SandboxError):
            return 5
        if isinstance(failure, ConfigError):
            return 3
        if isinstance(failure, TaskError):
            return 6
        return 1
    if save_failed or not recorded:
        return 1
    return 0 if recorded[-1].outcome == "passed" else 4


if __name__ == "__main__":
    raise SystemExit(main())
