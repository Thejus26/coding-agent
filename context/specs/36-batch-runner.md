# 36. Batch Runner

- **Roadmap source**: `spec-roadmap.md`, Sprint 7 > Task 7.3 (subtasks 7.3.1 to 7.3.5)
- **Branch**: `feature/batch-runner`
- **Estimate**: 7.5 h
- **Status**: Not started

## 1. Overview

Build `scripts/run_all.py`, which runs the chosen tasks in both modes several times and can stop and resume.

Business value: the experiment needs about 60 runs on a free tier, which will not finish in one sitting.

Relation to the roadmap: third task of Sprint 7, after specs 30 and 31. It runs beside specs 34 and 35. Spec 37 and roadmap task 8.1 use it.

## 2. Goals and Non-Goals

**Goals**
- Every task, both modes, 3 runs each.
- Resume without duplicates.
- Clean stop on quota or setup failure.

**Non-goals**
- Choosing the tasks (spec 37).
- Result tables (roadmap task 8.2).
- Running in parallel.

## 3. Functional Requirements

**Runs (subtask 7.3.1)**

1. The script calls `run_task` for each listed task, in both modes, `3` times. The list is a constant in the script, and task names given as arguments replace it (inferred).
2. `--runs N`, `--results PATH` and `--dry-run` are accepted (inferred). A dry run lists the planned runs and calls nothing. Ten tasks give 60.
3. All listed tasks are loaded before the first model call (inferred).

**Resume (subtask 7.3.2)**

4. A run is done when a `passed` or `failed` record exists for its task, mode and model. Only the missing number is run.
5. `error` records do not count.
6. A broken record line is skipped and reported.

**Pacing and stopping (subtasks 7.3.3 and 7.3.4)**

7. [ASSUMPTION] A wrapper around `LLMClient` waits between requests, using the limits recorded in `docs/llm-provider.md`.
8. On `RateLimitError` the batch stops and prints how to resume.
9. On `SandboxError` or `ConfigError` it stops.
10. On another `LLMError` it goes on to the next run, and stops after several in a row (inferred; the number is chosen at implementation).
11. `Ctrl+C` stops it, keeping finished records.
12. At the end it prints done, remaining and error counts.

**Tests (subtask 7.3.5)**

13. `tests/test_run_all.py` covers, with fakes: the dry run; resume after an interruption; `error` runs repeated; another model not counted; a broken line; each stop rule; pacing with a fake sleep; and no key or host path in output.

## 4. Non-Functional Requirements

- **Boundedness**: a failing setup cannot burn through the quota.
- **Privacy**: it prints names and counts only.
- **Isolation**: tests use `tmp_path` and no real quota.

## 5. User Stories

**US-1: Resume**
- Given 40 finished runs
- When the batch starts
- Then it runs the remaining 20.

**US-2: Quota used up**
- Given `RateLimitError`
- When it happens
- Then the batch stops with a resume message.

**US-3: No Docker**
- Given `SandboxError`
- When it happens
- Then the batch ends at once.

## 6. Dependencies

- Specs 30 (records), 31 (how the client and sandbox are built).
- Also used: 22, 29.
- Libraries: `argparse`.
- External: Docker and a Gemini key for real use.

## 7. Data Model and Key Entities

Files: `scripts/run_all.py`, `tests/test_run_all.py`.

## 8. Interface Contracts

```
.\.venv\Scripts\python.exe scripts\run_all.py [task ...] [--runs N] [--results PATH] [--dry-run]
```

Exit `0` when nothing remains, nonzero otherwise (inferred).

## 9. Edge Cases and Error Handling

- **A per-minute limit and a daily limit**: the client cannot tell them apart. Both stop the batch.
- **Old records from another code version**: they would count, because records hold no version. The experiment writes to its own new results file, passed with `--results` (your decision).
- **A stop mid-run**: that run is repeated.

## 10. Open Questions and Assumptions

- **Open** (roadmap question 10): free-tier limits set the pacing and how many days the runs take.
- **Contradiction flagged**: roadmap 7.3.3 paces "requests", but the script only sees runs. The wrapper in requirement 7 resolves it.
- **Assumption**: tests load the script by file path, since `scripts/` is not a package.
- **Assumption**: the experiment file is `data/results/experiment.jsonl` (the name is inferred). Do not reuse it after a code change.

## 11. Milestones

1. **M1** (1.5 h): run loop and dry run (7.3.1).
2. **M2** (2 h): resume (7.3.2).
3. **M3** (2.5 h): pacing and stop rules (7.3.3, 7.3.4).
4. **M4** (1.5 h): tests (7.3.5).
