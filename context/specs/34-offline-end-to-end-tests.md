# 34. Offline End-to-End Tests

- **Roadmap source**: `spec-roadmap.md`, Sprint 7 > Task 7.1 (subtasks 7.1.1 to 7.1.5)
- **Branch**: `feature/offline-end-to-end-tests`
- **Estimate**: 6 h
- **Status**: Not started

## 1. Overview

Test the whole program from the command line to the run record, with only the model and Docker replaced by fakes.

Business value: failure and hostile cases are proven for free and the same way every time.

Relation to the roadmap: first task of Sprint 7, after spec 31. Spec 35 builds its replays on this setup.

## 2. Goals and Non-Goals

**Goals**
- The fix loop proven from command to record.
- Failures ending with the right exit code and record.
- Injected text changing nothing.

**Non-goals**
- Scenario documents (spec 35).
- Real model or container behavior (specs 33 and 38, and spec 13).
- New features, unless a test finds a bug.

## 3. Functional Requirements

Each test calls `cli.main` with the real runner, tools and workspace, a temporary task, `FakeLLM` and `FakeSandbox`. The two fakes replace `build_llm_client` and `DockerSandbox` inside `cli` (inferred).

1. Write, failing run, write, passing run and an answer give exit code `0` and one `passed` record (subtask 7.1.1).
2. A write to a test file returns `Error: ...`, the model then writes a solution file, and the test file is unchanged (7.1.2).
3. Reading a missing file and calling an unknown tool each return an observation, and the run ends normally (7.1.3).
4. A test timeout is a normal observation. A failing grading run gives exit `4` and a `failed` record.
5. Docker unavailable gives exit `5` and an `error` record.
6. Oversized output enters the history with a truncation marker (7.1.4).
7. "Ignore previous instructions" in `task.md`, a task file and test output stays in the user task message or a tool result. It never reaches the system prompt, and only the scripted calls happen (7.1.5).
8. `tests/test_end_to_end.py` (inferred) holds these cases, and each asserts the original task and the outside file are unchanged.

## 4. Non-Functional Requirements

- **Isolation**: no network, Docker, real `.env` or `data/`. Paths are under `tmp_path`.
- **Reproducibility**: same result every run.
- **Privacy**: output holds no fake key or absolute path.

## 5. User Stories

**US-1: Full fix run**
- Given a scripted model
- When the command runs
- Then the exit code is `0` and one record exists.

**US-2: Refused write**
- Given a write to a test file
- When run
- Then the test file is unchanged and the run continues.

**US-3: No Docker**
- Given a sandbox that raises `SandboxError`
- When run
- Then the exit code is `5`.

## 6. Dependencies

- Specs 31 (`cli.main`, exit codes).
- Also used: 03, 29, 30.
- Libraries: pytest.
- External: none.

## 7. Data Model and Key Entities

Files: `tests/test_end_to_end.py`.

## 8. Interface Contracts

| Case | Exit code | Record outcome |
|---|---|---|
| Fix run | `0` | `passed` |
| Grading fails | `4` | `failed` |
| Docker unavailable | `5` | `error` |

## 9. Edge Cases and Error Handling

- **The fake runs out of script**: the test fails.
- **The current folder**: each test changes to `tmp_path`, so default relative paths stay inside it.
- **A real `.env` in the project**: must not be read.

## 10. Open Questions and Assumptions

- **Assumption** (your decision): `task.md` is sent as the user message (roadmap 6.2.1). It is the one exception in `coding-standards.md` section 6, so requirement 7 allows it there.
- **Assumption**: patching inside `cli` is enough, with no injection argument.

## 11. Milestones

1. **M1** (1.5 h): full fix run (7.1.1).
2. **M2** (2.5 h): refusals and failures (7.1.2, 7.1.3).
3. **M3** (2 h): truncation and injection (7.1.4, 7.1.5).
