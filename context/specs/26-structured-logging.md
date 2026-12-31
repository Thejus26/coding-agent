# 26. Structured Logging

- **Roadmap source**: `spec-roadmap.md`, Sprint 5 > Task 5.5 (subtasks 5.5.1 to 5.5.3)
- **Branch**: `feature/structured-logging`
- **Estimate**: 4 h
- **Status**: Not started

## 1. Overview

Add one clear log line per loop step and tool call, warnings for trouble and errors for failures, with nothing private in them.

Business value: the logs are how you see the fix loop work and find why a run failed.

Relation to the roadmap: fifth task of Sprint 5, after specs 24 and 16.

## 2. Goals and Non-Goals

**Goals**
- Each step, call and test run visible.
- Each problem logged once.
- No contents, keys or host paths.

**Non-goals**
- Configuring handlers and verbosity (roadmap task 6.4).
- Run records (roadmap task 6.3).
- Tracing services or log files.

## 3. Functional Requirements

1. `agent.py` logs one `INFO` line per step: turn number and requested tool names.
2. It logs one line per tool call: name, path, duration, outcome and result length.
3. An unregistered tool name is logged as `unknown`, since it is model text.
4. A path is logged, through `safe_log_text`, only when the call succeeded. A refused call logs `path=<refused>` (inferred), so a host path the model made up is never written.
5. `run_tests` logs counts and run number (spec 20), once per run.
6. `WARNING` covers tool failures and refused paths, test timeouts, truncation and retries.
7. `ERROR` covers API failures and sandbox failures. The agent logs the error type and re-raises.
8. Each event is logged in one place only.
9. No line holds file contents, task text, test output, keys, headers or absolute paths.
10. Only `logger = logging.getLogger(__name__)` is used. No module configures logging.
11. `tests/test_logging.py` uses `caplog` and covers: a full fix run; a refused path holding a fake host path; a fake key in file content; an unknown tool named like a key; API and sandbox errors logged once; and a name with a newline on one line.

## 4. Non-Functional Requirements

- **Privacy**: secrets and contents never appear.
- **Traceability**: a run can be followed from its lines.
- **Safety**: model text is sanitized before logging.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Follow a fix**
- Given `INFO` logging
- When a task runs
- Then each read, write and test run has a line.

**US-2: Hostile path**
- Given a model asking for an absolute host path
- When refused
- Then the path is not in the log.

**US-3: Sandbox failure**
- Given `SandboxError`
- When raised
- Then one `ERROR` line names the type only.

## 6. Dependencies

- Specs 24 (failure handling), 16 (`safe_log_text`).
- Libraries: standard library.
- External: none.

## 7. Data Model and Key Entities

Files: `src/coding_agent/agent.py`, `tests/test_logging.py`.

## 8. Interface Contracts

```
step=2 requested_tools=write_file,run_tests
tool_call name=write_file path=solution/roman.py duration_ms=3 ok=true result_chars=48
tool_call name=read_file path=<refused> duration_ms=0 ok=false error=ToolExecutionError result_chars=28
error=SandboxError
```

## 9. Edge Cases and Error Handling

- **Arguments that are not an object**: path logged as `-`.
- **Tools without a path**: path logged as `-`.
- **Library loggers**: `httpx` and `httpcore` are quietened by the CLI (spec 22).

## 10. Open Questions and Assumptions

- **Contradiction flagged**: the roadmap asks for a sanitized path on each call, but sanitizing keeps an absolute path, which the standards forbid in logs. Requirement 4 resolves it.
- **Assumption**: the line format.
- No roadmap open question is touched.

## 11. Milestones

1. **M1** (1.5 h): step and call lines (5.5.1).
2. **M2** (1 h): warnings and errors (5.5.2).
3. **M3** (1.5 h): tests (5.5.3).
