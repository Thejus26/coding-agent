# 29. Runner and Grading

- **Roadmap source**: `spec-roadmap.md`, Sprint 6 > Task 6.2 (subtasks 6.2.1 to 6.2.6)
- **Branch**: `feature/runner-and-grading`
- **Estimate**: 7.5 h
- **Status**: Not started

## 1. Overview

Build `runner.py`, which runs one task from start to finish: load, copy, run the agent, then grade the result itself.

Business value: a pass must be earned from the program's own test run, never from the model's claim.

Relation to the roadmap: second task of Sprint 6, after specs 28, 05 and 12. Spec 30 adds the run records, and spec 31 and the Sprint 7 work call it.

## 2. Goals and Non-Goals

**Goals**
- Wire the task, workspace, registry and agent.
- Grade with one extra test run.
- Separate `failed` from `error`.

**Non-goals**
- Writing records to disk (spec 30).
- Arguments, output and exit codes (spec 31).
- Running many tasks (roadmap task 7.3).

## 3. Functional Requirements

**Wiring (subtask 6.2.1)**

1. `run_task(task_dir, *, llm, sandbox, mode, limits, workspaces_root, record=None) -> RunResult` loads the task, creates a new workspace, builds the registry for the mode with a new `RunCounter`, and builds the agent.
2. `limits` is a frozen dataclass `RunLimits` with the iteration, test-run, file and observation limits (inferred). `runner.py` does not import `config`.
3. The agent gets `build_system_prompt` for the mode, and the text of `task.md` as the user message.
4. A `TaskError` is raised before any model call, and nothing is recorded (inferred).

**Grading (subtasks 6.2.2 and 6.2.3)**

5. After the agent stops, the runner calls `sandbox.run_tests` once on the workspace, directly, so it does not count toward `MAX_TEST_RUNS`.
6. The outcome is `passed` only if the exit code is `0` and the passed count equals `expected_tests`. Otherwise it is `failed`.
7. Grading runs in both modes, even if the model never wrote a file.

**Stop reasons (subtasks 6.2.4 and 6.2.5)**

8. A final answer gives the stop reason `final_answer` (inferred name).
9. `MaxIterationsError` is caught, the workspace is still graded, and the stop reason is `max_iterations` (inferred name).
10. `LLMError` and `SandboxError`, from the agent or from grading, give outcome `error` and stop reason `llm_error` or `sandbox_error` (inferred names). The result is passed to `record`, then the same exception is raised.
11. After `llm_error` there is no grading run.
12. `record` is called exactly once for every run that reaches the agent and ends in one of these ways.
13. Other exceptions, including `KeyboardInterrupt`, are not caught and record nothing (inferred).

**Claims (subtask 6.2.6)**

14. The model's final text never affects the outcome.

**Tests**

15. `tests/test_runner.py` covers, with `FakeLLM` and `FakeSandbox`: a completed run; grading after five agent runs; skipped and missing tests not passing; a correct file written before the turn limit passing; a rate limit and a sandbox failure recorded as `error`; "all tests pass" with failing grading giving `failed`; and the original task unchanged.

## 4. Non-Functional Requirements

- **Honesty**: only grading decides `passed`.
- **Isolation**: tests use `tmp_path`, never `data/`.
- **Privacy**: no host path in logs or messages.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Solve a task**
- Given a model that writes a correct solution
- When the task is run
- Then grading gives `passed`.

**US-2: False claim**
- Given a model that says all tests pass
- When grading fails
- Then the outcome is `failed`.

**US-3: Rate limit**
- Given `RateLimitError`
- When the task is run
- Then an `error` result is recorded and the exception is raised.

## 6. Dependencies

- Specs 28 (prompt), 05 (workspace), 12 (`TestResult` counts).
- Also used, through them: 04, 20, 21, 23, 24.
- Libraries: standard library.
- External: none.

## 7. Data Model and Key Entities

| `RunResult` field | Meaning |
|---|---|
| `task`, `mode`, `run_id` | What ran |
| `outcome` | `passed`, `failed` or `error` |
| `stop_reason` | Why the run ended |
| `test_runs`, `model_turns` | Counts, not counting grading |
| `duration_seconds` | Wall-clock time |
| `prompt_tokens`, `completion_tokens` | Totals or `None` |
| `history` | The agent's messages, never written to a record (inferred) |

Files: `src/coding_agent/runner.py`, `tests/test_runner.py`.

## 8. Interface Contracts

```python
def run_task(
    task_dir: Path,
    *,
    llm: LLMClient,
    sandbox: Sandbox,
    mode: Literal["loop", "one-shot"],
    limits: RunLimits,
    workspaces_root: Path,
    record: Callable[[RunResult], None] | None = None,
) -> RunResult: ...
```

## 9. Edge Cases and Error Handling

- **A correct file, then an API error**: recorded as `error`, not graded.
- **A test timeout during grading**: `failed`.
- **Deliberately hostile solution code**: could fake a result. Known limit, recorded in `README.md`.
- **The test-run limit reached**: does not stop the loop. The stop reason comes from how the loop ended.

## 10. Open Questions and Assumptions

- **Contradiction flagged**: `project-structure.md` section 3 does not let `runner.py` import `llm`, yet it must take an `LLMClient`. This spec imports only that protocol and updates the table.
- **Contradiction flagged**: roadmap 6.2.5 records errors, but the record file is built in task 6.3. The `record` argument bridges this.
- **Contradiction flagged**: the roadmap gives task 6.2 no dependency on task 5.3, but it catches the error that task raises.
- **Assumption**: `history` is returned so that spec 33 and later work can read a transcript.
- **Assumption** (your decision): `task.md` as the user message is the one exception in `coding-standards.md` section 6. It stays untrusted text.

## 11. Milestones

1. **M1** (2 h): wiring (6.2.1).
2. **M2** (2 h): grading and pass rule (6.2.2, 6.2.3).
3. **M3** (2.5 h): turn limit and errors (6.2.4, 6.2.5).
4. **M4** (1 h): false claim (6.2.6).
