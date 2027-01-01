# Python Coding Standards, Linting & Error Architecture

> The condensed, agent-loaded version of these rules is `.claude/rules/python-standards.md` (mirrored in `.agents/rules/`). Keep the two in agreement.

## 1. Core Engineering Philosophy

This project builds a coding agent by hand, reusing the tool-calling loop from project 01. The model writes code that the machine then executes, so the worst failure is that code reaching the host, and the second worst is a "pass" that was not earned.

1. **Measured, not claimed**: only the program's own test run decides whether a task passed.
2. **Safe by default**: model-controlled input (tool arguments, written code) and external content (task text, files, test output) are untrusted. Arguments are validated before use. Model-written code runs only in the sandbox. External content is data, never instructions for the program.
3. **Explicit errors**: a small exception hierarchy, no silent failures. Tool failures and failing tests are reported back to the model as observations instead of crashing the loop.
4. **Bounded and predictable**: the loop, the test runs, each container, each file and each observation have limits.
5. **Observable**: every tool call is logged (tool name, sanitized arguments, latency, outcome) with no file contents and no secrets.
6. **Testable offline**: the LLM and the sandbox sit behind small protocols, so tests use scripted fakes and `tmp_path`.
7. **Fail closed**: if Docker is missing or a sandbox setting cannot be applied, stop with `SandboxError`. There is no "run it on the host instead" fallback.

```mermaid
flowchart TD
    subgraph Guidelines ["Engineering Guidelines"]
        direction TB
        Fmt["Formatting (ruff format)<br/>- 100 char max width<br/>- 4-space indent"]
        Lint["Linting (ruff check)<br/>- E, F, I, B, UP, S, T20"]
        Types["Typing (mypy --strict on src/)"]
        Err["Error Hierarchy<br/>- CodingAgentError and subclasses"]
        Dom["Sandbox & workspace<br/>- code runs only in Docker<br/>- writes only to solution files<br/>- program grades the result"]
        Safe["Tool Safety<br/>- no eval/exec/shell on model input<br/>- schema-validated arguments<br/>- external content is untrusted, capped"]
    end
    Fmt --> Gate["Quality gates:<br/>pytest, ruff, mypy"]
    Lint --> Gate
    Types --> Gate
    Err --> Gate
    Dom --> Gate
    Safe --> Gate
```

---

## 2. Formatting & Style (`ruff`)

- Line length 100, 4-space indent, double quotes (ruff format defaults).
- Type hints on every function signature. Use `X | None` instead of `Optional[X]`, and built-in generics (`list[str]`, `dict[str, Any]`).
- Docstrings on public modules, classes and functions. A one-line summary is enough.
- Prefer `pathlib.Path` over string paths, f-strings (except `logger.*` calls, which use lazy `%s` formatting), and `dataclasses` for structured data. Tool argument validation uses `jsonschema.Draft202012Validator` (not `pydantic`).
- No mutable default arguments, no wildcard imports, no `global` state for configuration.

### 2.1 Import Grouping
Separated by blank lines (ruff's `I` rule enforces this):

```python
# 1. Standard library
import json
import logging
from pathlib import Path

# 2. Third-party
from dotenv import load_dotenv

# 3. Local package
from coding_agent.errors import ToolExecutionError
from coding_agent.models import ToolResult
```

---

## 3. Forbidden Patterns

1. **No dynamic code execution on the host**: `eval`, `exec`, `compile`, `__import__`, `os.system`, `os.popen`, `subprocess(..., shell=True)`, `pickle.loads`, `yaml.load` on model input or external content. Never import a workspace file into the host process.
2. **No subprocess outside `sandbox.py`**, and there only the `docker` command with an argument list.
3. **No file access that bypasses the workspace guard**: tools reach files only through `workspace.py`. Writing is limited to the workspace's solution files. No tool deletes or renames anything. Adding any other mutating capability needs the user's explicit approval and a change to `project-overview.md` first.
4. **No bare or silent exception handlers**: `except:` and `except Exception: pass` are forbidden. Catch the narrowest exception, then log with context or re-raise.
5. **No unbounded loops, waits or payloads**: `MAX_ITERATIONS`, `MAX_TEST_RUNS`, `TEST_TIMEOUT_SECONDS`, `MAX_FILE_CHARS`, `MAX_OBSERVATION_CHARS`; network calls have a timeout.
6. **No `print()` or `breakpoint()` in library code**: only `cli.py` prints. Helper scripts in `scripts/` may print.
7. **No secrets in code, logs, tests, or commits**, and no host environment variables passed into the container.
8. **No absolute host paths in model-visible messages or logs**: use workspace-relative paths.
9. **No pass/fail decided from model text.**

---

## 4. Sandbox & Workspace Rules

### 4.1 Task folder
```
tasks/<name>/
  task.md          # what to build
  task.json        # expected number of tests
  solution/*.py    # starter files
  tests/test_*.py  # read-only grading tests
```
A task missing any part raises `TaskError` before the model is called.

### 4.2 Workspace
- Each run copies the task into `data/workspaces/<run-id>/`. The original folder is never written.
- All paths are relative to the workspace. Reject absolute paths, drive letters, `..`, symlinks or junctions that leave the workspace, and Windows reserved names. Resolve the path first, then check it is still inside.

### 4.3 Tools
| Tool | Input | Behavior and caps | Normal (non-error) results | Raises |
|---|---|---|---|---|
| `list_files` | none | Workspace files with sizes | Any listing | `ToolExecutionError` |
| `read_file` | `path` | Text of `task.md`, a solution file or a test file; capped at `MAX_FILE_CHARS` (`8000`, never above `MAX_OBSERVATION_CHARS`, so the model can read back any file it writes) with a truncation marker | Truncated text | `ToolExecutionError` (missing, outside workspace, not text) |
| `write_file` | `path`, `content` | Replaces one existing solution file, whole content, at most `MAX_FILE_CHARS` | Confirmation with size | `ToolExecutionError` (not a solution file, too large) |
| `run_tests` | none | Runs all the task's tests in the sandbox; returns counts and output | Failing tests, syntax errors, timeouts, "no test runs left" | `SandboxError` (Docker itself failed) |

- `write_file` may only overwrite files that the starter `solution/` folder already has (inferred from "read-only tests"). This stops the agent adding `conftest.py` or a module that shadows `pytest`.
- In one-shot mode `run_tests` is not registered.
- Test output is long and the useful parts are at both ends, so truncation keeps the head and the tail and marks what was cut.

### 4.4 Container
Every test run is a new container, removed afterwards:
- `--network none`
- `--read-only` root filesystem, with a small `tmpfs` at `/tmp`
- only the workspace's `solution/` and `tests/` mounted, both read-only
- non-root user, `--cap-drop ALL`, `--security-opt no-new-privileges`
- `--memory 512m`, `--cpus 1`, `--pids-limit 128`
- `--log-driver none`, so the daemon stores no container output
- no `--privileged`, no Docker socket, no host environment variables
- a unique name; on `TEST_TIMEOUT_SECONDS` (default `60`) the container is killed by that name, not just the `docker` client process
- inside the container, `timeout --signal=KILL` ends the run 10 s after that limit, in case the program itself has died

### 4.5 Grading
- After the agent stops (final answer, or a limit reached), the program runs the tests once more. This run does not count toward `MAX_TEST_RUNS`.
- A pass needs exit code `0` **and** the number of passed tests equal to `expected_tests` in `task.json`, so skipped or vanished tests do not pass.
- Known limit: solution code runs in the same process as pytest, so deliberately hostile code could still fake a result. Read the final solution when a pass looks suspicious, and record this in the README.
- Each run appends one record to `data/results/runs.jsonl` with exact fields: `timestamp` (UTC ISO 8601, e.g. `2027-01-15T10:00:00Z`), `run_id`, `task`, `mode`, `model`, `outcome` (`passed`, `failed`, `error`), `stop_reason`, `test_runs`, `model_turns`, `duration_seconds`, `prompt_tokens`, `completion_tokens` (missing token counts are `null`, never `0`). No history, file contents, keys, or absolute paths. LLM and sandbox failures are `error`, not `failed`, so rate limits do not distort the comparison.

---

## 5. Error Architecture

```mermaid
flowchart TD
    Base["CodingAgentError (base)"]
    Base --> Tool["ToolError"]
    Tool --> Unknown["UnknownToolError"]
    Tool --> Args["InvalidArgumentsError"]
    Tool --> Exec["ToolExecutionError"]
    Base --> LLM["LLMError"]
    LLM --> API["APIError"]
    LLM --> Rate["RateLimitError"]
    LLM --> Timeout["LLMTimeoutError"]
    Base --> Max["MaxIterationsError"]
    Base --> Conf["ConfigError"]
    Base --> Sand["SandboxError"]
    Base --> Task["TaskError"]
```

- **Inside the loop**: `ToolError` subclasses are caught at the dispatch boundary and returned to the model as the tool result (`"Error: ..."`), so the model can recover.
- **Messages are safe to show the model**: fixed wording, workspace-relative paths, no raw `OSError` or provider text that might contain host paths or secrets.
- **Failing tests are not an error**: failures and test timeouts are normal observations.
- **Escaping the loop**: `LLMError`, `SandboxError`, `ConfigError` and `TaskError` propagate to `cli.py`, which prints a clear message and exits non-zero. `MaxIterationsError` is caught by `runner.py`, which still grades the workspace and records the stop reason.
- Chain causes with `raise ToolExecutionError(...) from exc` so tracebacks stay useful.

```python
class CodingAgentError(Exception):
    """Base class for all Coding Agent errors."""


class ToolError(CodingAgentError):
    """A tool could not be found, validated, or executed."""
```

---

## 6. Agent-Loop Invariants

1. **Bounded**: hitting `MAX_ITERATIONS` (default `15`) raises `MaxIterationsError(iterations)` carrying the step count, while `agent.history` retains the messages recorded so far.
2. **Stops on a final answer**: a model reply with no tool request ends the loop.
3. **Valid history**: the assistant turn that contains the tool request is appended first, then one tool result per request (matching IDs, same order), all before the next model call. Gemini's thought signature is sent back unchanged.
4. **All requests handled**: if the model asks for several tools in one turn, every one is executed and answered.
5. **Validated arguments**: arguments are parsed and checked against the tool's JSON schema before the tool runs.
6. **Tool output is data**: file text and test output are returned in the tool-result role, never placed in the system or user role, and never trusted to change the agent's rules. The one exception is `task.md`: it is the job itself, so it is sent as the user message. It is still untrusted and changes no rule.
7. **Bounded observations**: tool output is truncated to `MAX_OBSERVATION_CHARS` (default `8000`) before it enters the history, with a visible marker.
8. **Failures are observations**: a failed tool call is fed back and counts as a normal step. The loop never retries a failing call silently.
9. **Bounded test runs**: after `MAX_TEST_RUNS` (default `5`), `run_tests` answers with a refusal observation instead of starting a container.

---

## 7. Logging Standards

```python
logger = logging.getLogger(__name__)
logger.info("tool_call name=%s path=%s duration_ms=%.0f ok=%s", name, path, elapsed_ms, ok)
```

- `DEBUG`: request/response shapes (never with keys or headers, and never file contents).
- `INFO`: one line per loop step, and each tool call (name, sanitized arguments, latency, outcome, observation length); each test run's counts.
- `WARNING`: tool failures returned to the model, refused paths, test timeouts, truncated observations, retries.
- `ERROR`: API and sandbox failures.
- Untrusted strings (names, paths) are sanitized (single line, bounded length, control characters removed) in `logtext.py` before logging.
- Configure logging once, in `cli.py`. Libraries only create loggers.

---

## 8. Secrets & Privacy

1. API keys are read from the environment (`python-dotenv` loads `.env`). Missing keys raise `ConfigError` with a helpful message that does not echo the value.
2. `.env` is in `.gitignore`; `.env.example` holds placeholders.
3. Never log request headers, API keys, file contents or full prompts. Task text, code and test output are sent to Gemini: the README should say so.
4. Saved transcripts in `docs/transcripts/` come only from the practice tasks. Check them for keys and personal data before committing.
5. The contents of `data/` are git-ignored.

---

## 9. Testing Standards

- pytest, one test module per source module, files named `tests/test_<module>.py`.
- A `FakeLLM` returns scripted responses; a `FakeSandbox` returns scripted test results. Tasks are built in `tmp_path`. No real API or Docker in the default run; `@pytest.mark.live` and `@pytest.mark.docker` are opt-in. Tests never touch `data/`.
- Required loop scenarios:
  1. direct answer (no tool)
  2. single tool call, then answer
  3. several tool calls in a row, and several in one turn
  4. tool raises an exception
  5. unknown tool name
  6. malformed or schema-invalid arguments
  7. `MAX_ITERATIONS` reached
  8. API error or timeout
  9. message history stays valid (every request has a matching result)
  10. oversized tool output is truncated with a marker before it enters the history
  11. injected text in a task file or test output stays in the tool-result role and changes nothing
  12. write, fail, fix, pass
  13. `MAX_TEST_RUNS` reached; one-shot mode has no `run_tests`
  14. the model claims success but grading fails: outcome is `failed`
- Tool tests cover each tool alone: normal input, edge cases, and hostile input (escaping paths, writing tests or new files, oversized content, non-text files).
- `workspace.py` tests: `..`, absolute paths, drive letters, links, reserved names; the original task is unchanged after a run.
- `sandbox.py` tests: offline tests check the exact `docker` arguments; Docker tests try network access, writing to a mount, an endless loop and a memory hog.
- Keep scenarios in `docs/scenarios.md` with saved transcripts under `docs/transcripts/`.

---

## 10. Cross-Document References

- **Environment & Quality Gates**: [`code-build.md`](code-build.md)
- **Layout & Module Boundaries**: [`project-structure.md`](project-structure.md)
- **Scope & Goals**: [`project-overview.md`](project-overview.md)
- **Working Agreement**: [`ai-interaction.md`](ai-interaction.md)
