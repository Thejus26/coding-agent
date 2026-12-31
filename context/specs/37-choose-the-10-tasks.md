# 37. Choose the 10 Tasks

- **Roadmap source**: `spec-roadmap.md`, Sprint 7 > Task 7.4 (subtasks 7.4.1 to 7.4.3)
- **Branch**: `feature/choose-the-10-tasks`
- **Estimate**: 5.5 h
- **Status**: Not started

## 1. Overview

Try every candidate task once in each mode, improve the weak ones and fix the list of 10. This is a decision task, and you make the decision.

Business value: if every task passes first time, or none ever does, the comparison shows nothing.

Relation to the roadmap: fourth task of Sprint 7, after specs 36 and 33. Spec 38 and the experiment (roadmap task 8.1) follow.

## 2. Goals and Non-Goals

**Goals**
- A trial result per candidate and mode.
- A written selection rule.
- 10 frozen tasks, approved by you.

**Non-goals**
- The experiment itself (roadmap task 8.1).
- Tuning the prompt or limits to make tasks pass.
- The two special scenario tasks (spec 35).

## 3. Functional Requirements

1. The assumed outcome is a mix of easy tasks and tasks that need fixes, without tasks that fail in both modes. If you prefer another mix, only the list and the rule change.
2. The selection rule is written down before the trials start (inferred).
3. [ASSUMPTION] Each of the 14 candidates runs once per mode, within the free-tier limits, using `scripts/run_all.py --runs 1` and a separate trial results file (subtask 7.4.1).
4. `docs/task-selection.md` (inferred) records the rule, each candidate's results, changes made and the reasons for the choice.
5. Too easy or impossible tasks are made harder or clearer, never by bending tests to the model's mistakes (7.4.2).
6. A changed task passes the check in spec 14 and is tried again in both modes (the second trial is inferred).
7. The 10 are proposed to you and frozen only after you approve (7.4.3).
8. The list is recorded in `project-overview.md` and used as the list in `run_all.py`.
9. No new test module. The checks are spec 14's test and a `run_all.py --dry-run` showing 60 runs.

## 4. Non-Functional Requirements

- **Honesty**: the results must say the tasks were chosen using trial data.
- **Traceability**: every choice has a reason.
- **Boundedness**: trials stay within the free tier.

## 5. User Stories

**US-1: Trial**
- Given 14 candidates
- When tried
- Then each has two results.

**US-2: Too easy**
- Given a task solved at once
- When revised
- Then it still passes its reference check.

**US-3: Approval**
- Given a proposed list
- When you have not approved
- Then nothing is frozen.

## 6. Dependencies

- Specs 36 (batch runner), 33 (a working live run).
- Also used: 08, 14.
- Libraries: none.
- External: Gemini quota, Docker.

## 7. Data Model and Key Entities

Files: `docs/task-selection.md`, `tasks/`, `context/project-overview.md`, `scripts/run_all.py`.

## 8. Interface Contracts

| Heading in `docs/task-selection.md` |
|---|
| Selection rule |
| Trial results |
| Changes to tasks |
| Chosen 10 |

## 9. Edge Cases and Error Handling

- **A trial ending in `error`**: repeated, not counted against the task.
- **Fewer than 10 suitable tasks**: draft more or relax the rule, and record which.
- **One run per mode is noisy**: a result can flip. Do not read it as a rate.

## 10. Open Questions and Assumptions

- **Open** (roadmap question 9): which 10 tasks. Settled at requirement 7.
- **Assumption** (your decision): the 10 are chosen from trial results. The rule is written down first, and the results state that trial data was used, which can favor one mode.
- **Open** (roadmap question 10): 28 trial runs use quota before the experiment.

## 11. Milestones

1. **M1** (2 h): rule and trial runs (7.4.1).
2. **M2** (2.5 h): revise and recheck (7.4.2).
3. **M3** (1 h): propose, approve and freeze (7.4.3).
