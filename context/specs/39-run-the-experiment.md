# 39. Run the Experiment

- **Roadmap source**: `spec-roadmap.md`, Sprint 8 > Task 8.1 (subtasks 8.1.1 to 8.1.3)
- **Branch**: `docs/run-the-experiment`
- **Estimate**: 4.5 h
- **Status**: Not started

## 1. Overview

Freeze everything, collect 60 finished runs and check the surprising ones by hand.

Business value: this is the measurement of what the fix loop adds.

Relation to the roadmap: first task of Sprint 8, after specs 36, 37 and 38. Spec 40 turns the records into results.

## 2. Goals and Non-Goals

**Goals**
- A recorded, frozen setup.
- 3 finished runs for each of 10 tasks in 2 modes.
- Suspicious results checked.

**Non-goals**
- Tables and conclusion (spec 40).
- Improving the agent, prompt or tasks.
- Other models.

## 3. Functional Requirements

1. `docs/results.md` starts with an experiment setup: commit hash, model, limits, task list, results file and start date (subtask 8.1.1).
2. The frozen commit holds all code, prompt and tasks, with no uncommitted change to them (inferred). Committing needs your permission.
3. `scripts/run_all.py --results data\results\experiment.jsonl` runs on a file that did not exist before (subtask 8.1.2).
4. [ASSUMPTION] It is resumed as quotas reset until every task and mode has 3 `passed` or `failed` records.
5. All runs use `gemini-3.5-flash-lite`.
6. If anything affecting results has to change, the finished runs are set aside, not deleted, and the experiment restarts in a new file (inferred).
7. Each surprising result, and especially each pass after failed test runs or a one-shot pass on a hard task, is checked by reading the final solution (subtask 8.1.3). Solutions are read, never run on the host.
8. The notes list each suspicious pass with the reason. No record is edited.
9. No new test module. The check is `run_all.py --dry-run` with the same results file showing nothing left.

## 4. Non-Functional Requirements

- **Reproducibility**: the setup is written down.
- **Honesty**: failures and suspicious passes are reported.
- **Safety**: model code runs only in the sandbox.

## 5. User Stories

**US-1: Resume**
- Given a used-up quota
- When it resets
- Then the batch continues where it stopped.

**US-2: Hard-coded answers**
- Given a solution that returns the test values
- When reviewed
- Then it is noted as suspicious.

**US-3: Bug found**
- Given a bug that affects results
- When fixed
- Then the experiment restarts in a new file.

## 6. Dependencies

- Specs 36 (batch runner), 37 (frozen tasks), 38 (reviewed live runs).
- Libraries: none.
- External: Gemini quota, Docker.

## 7. Data Model and Key Entities

Files: `data/results/experiment.jsonl` (git-ignored), `data/workspaces/`, `docs/results.md`.

## 8. Interface Contracts

```
.\.venv\Scripts\python.exe scripts\run_all.py --results data\results\experiment.jsonl
```

## 9. Edge Cases and Error Handling

- **`error` records**: repeated, and their number kept for spec 40.
- **The provider changes the model**: note the date; results across it may not be comparable.
- **Runs spread over many days**: record the start and end dates.
- **Workspaces cleared early**: the review is impossible. Keep them until spec 40 is done.

## 10. Open Questions and Assumptions

- **Open** (roadmap question 10): how many days the free tier needs.
- **Assumption** (your decision): the experiment has its own results file.
- **Contradiction flagged**: run records hold no commit, so requirement 1 records it by hand.
- **Assumption**: batch runs save no history, so the review uses the final solution and the logs.

## 11. Milestones

1. **M1** (0.5 h): freeze and note the setup (8.1.1).
2. **M2** (2 h): run and resume (8.1.2).
3. **M3** (2 h): review (8.1.3).
