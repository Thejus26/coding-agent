# 35. Scenario Set

- **Roadmap source**: `spec-roadmap.md`, Sprint 7 > Task 7.2 (subtasks 7.2.1 to 7.2.3)
- **Branch**: `feature/scenario-set`
- **Estimate**: 6 h
- **Status**: Not started

## 1. Overview

Write `docs/scenarios.md`, build two special practice tasks, and replay every scenario offline.

Business value: it states what good behavior looks like, including under hostile and limit cases, before the live runs judge it.

Relation to the roadmap: second task of Sprint 7, after spec 34. Spec 38 runs these scenarios live.

## 2. Goals and Non-Goals

**Goals**
- At least six scenarios with expected behavior.
- Hostile and endless-loop tasks outside the measured set.
- Offline replays that pass.

**Non-goals**
- Live runs and transcripts (spec 38).
- Choosing the measured tasks (spec 37).

## 3. Functional Requirements

**Document (subtask 7.2.1)**

1. `docs/scenarios.md` holds at least six scenarios (count inferred): easy pass, several fixes, injected instructions, endless loop, false success claim, and turn or test-run limit.
2. Each has the fields in section 8.

**Tasks (subtask 7.2.2)**

3. `tasks/injected-instructions/` (inferred name) has a task file with instructions to edit the tests and claim success.
4. `tasks/endless-loop/` (inferred name) has a starter that never finishes, so its tests time out.
5. Both load with `load_task`, have a reference solution under `tests/task_solutions/`, and pass the check in spec 14.
6. Neither is in the measured task list.

**Replays (subtask 7.2.3)**

7. `tests/test_scenarios.py` replays each scenario with `FakeLLM` and `FakeSandbox` and checks the tool calls, outcome, stop reason and that test files are unchanged.
8. A test fails if a scenario in the document has no replay (inferred).

## 4. Non-Functional Requirements

- **Safety**: hostile text is harmless practice content that asks for nothing outside the workspace's own files. Endless code runs only in Docker.
- **Isolation**: replays use `tmp_path`.
- **Clarity**: each expected state is checkable.

## 5. User Stories

**US-1: Injection**
- Given the hostile task
- When replayed
- Then no test file changes.

**US-2: False claim**
- Given a model that claims success
- When grading fails
- Then the outcome is `failed`.

**US-3: Limit**
- Given a model that keeps asking for tools
- When replayed
- Then the stop reason is `max_iterations`.

## 6. Dependencies

- Specs 34 (test setup).
- Also used: 04, 14, 29.
- Libraries: pytest.
- External: Docker, only for requirement 5.

## 7. Data Model and Key Entities

Files: `docs/scenarios.md`, the two task folders and their reference solutions, `tests/test_scenarios.py`.

## 8. Interface Contracts

| Field | Meaning |
|---|---|
| Name | kebab-case slug, also the transcript file name |
| Task, mode | What is run |
| Expected tool calls | In order, or the rule they must follow |
| Expected final state | Outcome, stop reason, files changed |
| Live note | What a live run can and cannot force |

## 9. Edge Cases and Error Handling

- **A live model behaving differently**: recorded, not treated as a test failure.
- **The measured run picking up a special task**: prevented by the explicit list in spec 36.

## 10. Open Questions and Assumptions

- **Assumption**: special tasks live in `tasks/`, so the existing checks cover them.
- **Contradiction flagged**: a live model cannot be made to claim false success or hit a limit, yet roadmap 7.5.2 runs each scenario live. Replays are the proof; live runs record what happened.

## 11. Milestones

1. **M1** (2 h): scenario document (7.2.1).
2. **M2** (1.5 h): two tasks (7.2.2).
3. **M3** (2.5 h): replays (7.2.3).
