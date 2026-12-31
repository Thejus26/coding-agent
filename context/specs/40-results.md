# 40. Results

- **Roadmap source**: `spec-roadmap.md`, Sprint 8 > Task 8.2 (subtasks 8.2.1 to 8.2.2)
- **Branch**: `docs/results`
- **Estimate**: 3.5 h
- **Status**: Not started

## 1. Overview

Complete `docs/results.md` with tables and a conclusion on what the fix loop adds.

Business value: the comparison is a project deliverable.

Relation to the roadmap: second task of Sprint 8, after spec 39. Spec 41 refers to it.

## 2. Goals and Non-Goals

**Goals**
- Tables that match the records.
- A conclusion no stronger than the numbers.

**Non-goals**
- More runs (spec 39).
- Project notes and `README.md` (spec 41).
- Charts or statistical tests.

## 3. Functional Requirements

**Tables (subtask 8.2.1)**

1. A table per task and mode shows pass rate, test runs, turns, stop reasons, duration and tokens.
2. Pass rate is `passed` out of `passed` plus `failed`. `error` runs are counted separately.
3. A missing token count is shown as unknown, not zero.
4. Totals per mode follow, and every number is checked against the results file.

**Conclusion (subtask 8.2.2)**

5. It answers what the fix loop adds, including its cost in turns, time and tokens.
6. It states these limits: 3 runs each, our own tasks, one small model, one-shot graded by the same tests, tasks chosen using trial data, and the possible fake pass.
7. It reports suspicious passes from spec 39, and results with and without them (inferred).
8. A result of no difference, or a worse fix loop, is reported as it is.
**Records copy**

9. After checking it holds no key or host path, `data/results/experiment.jsonl` is copied unchanged to `docs/experiment-runs.jsonl` and committed with your permission (your decision).
10. No new test module. The check is comparing the totals with `docs/experiment-runs.jsonl`.

## 4. Non-Functional Requirements

- **Honesty**: no claim goes beyond the numbers.
- **Clarity**: a reader can follow it without the code.
- **Privacy**: no key or host path.

## 5. User Stories

**US-1: Compare**
- Given 60 finished runs
- When tabulated
- Then each task shows both modes side by side.

**US-2: No gain**
- Given equal pass rates
- When concluded
- Then it says so.

**US-3: Missing tokens**
- Given a run without usage data
- When totalled
- Then the total is marked incomplete.

## 6. Dependencies

- Specs 39 (records and review).
- Libraries: standard library.
- External: none.

## 7. Data Model and Key Entities

Files: `docs/results.md`, `docs/experiment-runs.jsonl`.

## 8. Interface Contracts

| Heading in `docs/results.md` |
|---|
| Experiment setup |
| Results per task |
| Totals per mode |
| Suspicious results |
| Conclusion |
| Limits |

## 9. Edge Cases and Error Handling

- **A broken record line**: reported and excluded.
- **Extra records for a cell**: should not happen; report them and use the first 3 (inferred).
- **One-shot test runs**: always `0`, since grading is not counted.

## 10. Open Questions and Assumptions

- **Assumption**: tables are built with a temporary script that is not committed.
- **Assumption** (your decision): a copy of the records is committed, because `data/` is git-ignored. This is an addition to the roadmap.

## 11. Milestones

1. **M1** (1 h): per-task tables (8.2.1).
2. **M2** (1 h): totals and checks (8.2.1).
3. **M3** (1.5 h): conclusion and limits (8.2.2).
