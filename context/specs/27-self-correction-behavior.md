# 27. Self-Correction Behavior

- **Roadmap source**: `spec-roadmap.md`, Sprint 5 > Task 5.6 (subtasks 5.6.1 to 5.6.3)
- **Branch**: `feature/self-correction-behavior`
- **Estimate**: 3.5 h
- **Status**: Not started

## 1. Overview

Prove the fix loop offline: the real agent, registry, tools and workspace, with a scripted model and a fake sandbox.

Business value: the core learning goal is checked for free, without a key or Docker.

Relation to the roadmap: last task of Sprint 5, after specs 24 and 21. The runner and end-to-end tests (roadmap tasks 6.2 and 7.1) build on it.

## 2. Goals and Non-Goals

**Goals**
- Write, fail, fix, pass works.
- The test-run limit holds and the model can still finish.
- Repeats are ordinary steps.

**Non-goals**
- Real model or container behavior (roadmap task 6.6).
- Grading and run records (roadmap tasks 6.2 and 6.3).
- Changes to production code, unless a test finds a bug.

## 3. Functional Requirements

1. A script of write, `run_tests` (failing), write, `run_tests` (passing) and a final answer leaves the second content in the solution file, a run count of 2, and a valid history.
2. The failing result's output appears in the request sent to the model before the second write.
3. A script asking for six test runs gets five sandbox calls and `No test runs left.` for the sixth. The model can then answer.
4. Two identical writes, and two identical failing calls, each get their own result and are not retried or skipped (inferred).
5. In each case the original task and the outside file are unchanged.
6. `tests/test_self_correction.py` (inferred) holds these cases.

## 4. Non-Functional Requirements

- **Isolation**: no network, Docker or real `data/`.
- **Reproducibility**: same result every run.
- **Honesty**: the fake sandbox proves the loop, not that real code works.

## 5. User Stories

**US-1: Fix after failure**
- Given a failing first run
- When the model writes again
- Then the second run passes.

**US-2: Out of runs**
- Given five used runs
- When a sixth is asked for
- Then it is refused and the run can still end.

**US-3: Stuck model**
- Given the same write twice
- When run
- Then both are recorded.

## 6. Dependencies

- Specs 24 (guards), 21 (registry with real tools), and through them 03 and 06.
- Libraries: pytest.
- External: none.

## 7. Data Model and Key Entities

Files: `tests/test_self_correction.py`.

## 8. Interface Contracts

| Scenario | Sandbox calls | Turns |
|---|---|---|
| Write, fail, fix, pass | 2 | 5 |
| Six test requests | 5 | 7 |

Turn counts assume one request per turn.

## 9. Edge Cases and Error Handling

- **A script that runs out**: the fake raises, so a loop that calls too often is caught.
- **A test that changes real files**: not allowed; all files are in `tmp_path`.

## 10. Open Questions and Assumptions

- **Assumption**: the test module name; it has no matching source module.
- **Assumption**: standards scenarios 12 and 13 are covered here; scenario 14 waits for grading.
- No roadmap open question is touched.

## 11. Milestones

1. **M1** (1.5 h): write, fail, fix, pass (5.6.1).
2. **M2** (1 h): sixth run refused (5.6.2).
3. **M3** (1 h): repeated calls (5.6.3).
