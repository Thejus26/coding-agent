# 31. CLI

- **Roadmap source**: `spec-roadmap.md`, Sprint 6 > Task 6.4 (subtasks 6.4.1 to 6.4.5)
- **Branch**: `feature/cli`
- **Estimate**: 6 h
- **Status**: Not started

## 1. Overview

Build `cli.py` and `__main__.py`, so one command solves a task and reports the result.

Business value: this is how the project is used, and clear exit codes tell a failed task apart from a broken setup.

Relation to the roadmap: fourth task of Sprint 6, after specs 30 and 26. Specs 32 and 33 run it.

## 2. Goals and Non-Goals

**Goals**
- Solve one task with one command.
- Fixed exit codes.
- No traceback, secret or absolute path on screen.

**Non-goals**
- Run logic (spec 29) and record format (spec 30).
- The batch script (roadmap task 7.3).
- A chat mode or confirmation prompts.

## 3. Functional Requirements

**Arguments and wiring (subtask 6.4.1)**

1. `main(argv: Sequence[str] | None = None) -> int` accepts a task folder, `--mode loop|one-shot` (default `loop`) and `-v` or `-vv`.
2. `--results PATH` sets the record file, default `data/results/runs.jsonl` (inferred).
3. It loads settings, builds the LLM client and `DockerSandbox` with the configured image and limits, and calls `run_task` with a recorder. Workspaces go under `data/workspaces/`, relative to the current folder (inferred).
4. It prints the outcome, test runs and model turns on `stdout`.

**Logging (subtask 6.4.2)**

5. Only `cli.py` configures logging, on `stderr`: `WARNING` by default (inferred), `INFO` with `-v`, `DEBUG` with `-vv`.
6. It calls `quiet_http_client_loggers()`.

**Exit codes (subtask 6.4.3)**

7. Exit codes are those in section 8.
8. Each error prints one fixed, clear line to `stderr`, with no traceback.
9. An unexpected exception prints only its type and exits `1` (inferred).

**Workspace path (subtask 6.4.4)**

10. The workspace path is printed relative to the project, so the final solution can be read.

**Entry point and tests (subtask 6.4.5)**

11. `__main__.py` calls `cli.main()` and exits with its result.
12. `tests/test_cli.py` covers, with fakes: both modes; printed values; each exit code; usage errors; `-v` and `-vv`; a custom results path; `Ctrl+C`; and no traceback, fake key or absolute path in the output.

## 4. Non-Functional Requirements

- **Privacy**: no key or host path is printed.
- **Least privilege**: `cli.py` imports no tool module.
- **Portability**: works when the project path has spaces.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Solve a task**
- Given a valid setup
- When `python -m coding_agent tasks\roman-numerals` runs
- Then the outcome, test runs, turns and workspace are printed.

**US-2: No key**
- Given no `LLM_API_KEY`
- When run
- Then a config message is printed and the code is `3`.

**US-3: Docker stopped**
- Given Docker is not running
- When run
- Then the code is `5`.

## 6. Dependencies

- Specs 30 (recorder), 26 (log lines).
- Also used: 02, 11, 22, 29.
- Libraries: `argparse`, `logging`.
- External: Docker and a Gemini key for real use, neither for tests.

## 7. Data Model and Key Entities

Files: `src/coding_agent/cli.py`, `src/coding_agent/__main__.py`, `tests/test_cli.py`, `context/code-build.md`.

## 8. Interface Contracts

| Code | Meaning |
|---|---|
| `0` | Task passed |
| `1` | LLM error |
| `2` | Usage error |
| `3` | Config error |
| `4` | Task not passed |
| `5` | Sandbox error |
| `6` | Invalid task folder |
| `130` | Interrupted |

## 9. Edge Cases and Error Handling

- **Turn limit reached but grading passes**: code `0`.
- **Invalid task and missing key**: code `3`, because settings load first.
- **Docker stopped**: found at the first test run, so model requests may already be used. In `one-shot` mode that is at grading.
- **Workspace outside the project folder**: only the run ID is printed (inferred).

## 10. Open Questions and Assumptions

- **Deviation**: `--results` is not in `code-build.md`. Without it, the first live run (spec 33) and trial runs would land in the experiment file and be counted on resume. Update `code-build.md`.
- **Assumption**: the catch for unexpected exceptions, to meet "no tracebacks".
- **Open** (roadmap question 8, resolved): one task per run.

## 11. Milestones

1. **M1** (2 h): arguments and wiring (6.4.1).
2. **M2** (0.5 h): logging (6.4.2).
3. **M3** (2 h): exit codes and workspace path (6.4.3, 6.4.4).
4. **M4** (1.5 h): entry point and tests (6.4.5).
