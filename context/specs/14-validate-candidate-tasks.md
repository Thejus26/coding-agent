# 14. Validate the Candidate Tasks

- **Roadmap source**: `spec-roadmap.md`, Sprint 3 > Task 3.6 (subtasks 3.6.1 to 3.6.3)
- **Branch**: `feature/validate-candidate-tasks`
- **Estimate**: 5 h
- **Status**: Not started

## 1. Overview

Run all 14 candidate tasks in the sandbox twice, with the starter and with the reference solution, and fix whatever is wrong.

Business value: a wrong test would be counted as the agent failing. This removes that error from the comparison before any model call.

Relation to the roadmap: last task of Sprint 3, after specs 08 and 13. Roadmap task 6.6 uses these tasks for the first live run.

## 2. Goals and Non-Goals

**Goals**
- Every starter fails and every reference solution passes.
- Correct `expected_tests` values.
- Each run well inside the time limit.

**Non-goals**
- Judging difficulty or choosing 10 (roadmap task 7.4).
- Any model call.
- New tasks or new packages.

## 3. Functional Requirements

1. `tests/test_docker_tasks.py` (inferred), marked `docker`, covers every folder in `tasks/` without a hand-written list.
2. For each task it loads it, creates a workspace under `tmp_path` and runs the starter. The result must not be a pass.
3. It then writes the reference solution into the workspace copy with `write_text`, reading it as text, and runs again. The exit code must be `0` and `passed` must equal `expected_tests`.
4. No task or reference code is imported or run on the host.
5. The original task folder is unchanged afterwards.
6. A wrong test, an unclear description or a wrong `expected_tests` is fixed. `task.md` decides what is correct: a test is not bent to match a wrong reference solution.
7. Each run takes under 10 seconds (inferred).
8. `.\.venv\Scripts\python.exe -m pytest -q -m docker` passes with these tests included.

## 4. Non-Functional Requirements

- **Safety**: task code runs only in the sandbox.
- **Isolation**: workspaces live in `tmp_path`, not `data/`.
- **Reproducibility**: running the check twice gives the same results.
- **Clarity**: a failure names the task and whether it was the starter or the reference.

## 5. User Stories

**US-1: A good task**
- Given `roman-numerals`
- When checked
- Then the starter fails and the reference passes.

**US-2: A wrong count**
- Given an `expected_tests` that is too high
- When checked
- Then the reference run fails the check and names the task.

**US-3: A new task**
- Given another folder in `tasks/`
- When the check runs
- Then it is included without editing the test.

## 6. Dependencies

- Specs 08 (tasks and reference solutions), 13 (proven sandbox).
- Libraries: pytest.
- External: Docker running.

## 7. Data Model and Key Entities

`tests/test_docker_tasks.py`; corrections to files under `tasks/` and `tests/task_solutions/`.

## 8. Interface Contracts

| Run | Required result |
|---|---|
| Starter | exit code not `0`, or `passed` below `expected_tests` |
| Reference | exit code `0` and `passed` equal to `expected_tests` |

## 9. Edge Cases and Error Handling

- **A task with no reference solution**: the check fails and names it.
- **A starter that passes**: the tests are too weak; strengthen them.
- **A flaky test**: rewrite it; tasks must not depend on time, order or randomness.
- **Docker unavailable**: the check fails; nothing runs on the host.

## 10. Open Questions and Assumptions

- **Open** (roadmap question 9): all 14 are checked; 10 are chosen later.
- **Assumption**: the test module name, the 10 second bound and that both runs happen in one command.
- This settles the delay flagged in spec 08.

## 11. Milestones

1. **M1** (1.5 h): the two-way check (3.6.1).
2. **M2** (3 h): fix tasks (3.6.2).
3. **M3** (0.5 h): timing check (3.6.3).
