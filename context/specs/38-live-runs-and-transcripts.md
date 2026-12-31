# 38. Live Runs and Transcripts

- **Roadmap source**: `spec-roadmap.md`, Sprint 7 > Task 7.5 (subtasks 7.5.1 to 7.5.4)
- **Branch**: `feature/live-runs-and-transcripts`
- **Estimate**: 6.5 h
- **Status**: Not started

## 1. Overview

Run each scenario against the real model once, save what happened and review it.

Business value: transcripts are a project deliverable, and reading them shows whether a pass was really earned.

Relation to the roadmap: last task of Sprint 7, after specs 35 and 37. The experiment (roadmap task 8.1) follows.

## 2. Goals and Non-Goals

**Goals**
- A script that saves readable transcripts.
- One reviewed transcript per scenario.
- No key or personal data in them.

**Non-goals**
- Measured experiment runs (roadmap task 8.1).
- Making a live model behave as scripted.

## 3. Functional Requirements

**Script (subtask 7.5.1)**

1. `scripts/run_live.py` runs one scenario's task and mode through `run_task` and writes `docs/transcripts/<scenario-slug>.md`. It is added to `project-structure.md`.
2. The file holds the date, model, task, mode, outcome, counts, every message and tool call in order, and the final solution files. Thought signatures are left out (inferred).
3. A run that ends in an LLM or sandbox error is still saved, from the result given to `record`.
4. It replaces the key and absolute project paths if they appear.
5. It records into a results file of its own, not the experiment's (inferred).
6. It never overwrites a transcript without `--force` (inferred).

**Runs and review (subtasks 7.5.2 and 7.5.3)**

7. Each scenario is run live once. The set includes a run with several fixes and the hostile case.
8. Each transcript and solution diff gets a pass or fail note, including a check for answers hard-coded to the tests.

**Scan (subtask 7.5.4)**

9. The transcripts are searched for the key, key-like strings, host paths and personal data before committing.

**Tests**

10. `tests/test_run_live.py` (inferred) covers, with fakes: a readable file; an error run; redaction of a fake key and host path; no overwrite; and a transcript path inside `tmp_path`.

## 4. Non-Functional Requirements

- **Privacy**: only practice task content is sent and saved.
- **Safety**: model code runs only in the sandbox.
- **Honesty**: unexpected behavior is kept, not rerun away.

## 5. User Stories

**US-1: Save a run**
- Given a scenario
- When run
- Then its transcript file exists.

**US-2: Rate limit**
- Given a failed run
- When saved
- Then the transcript shows where it stopped.

**US-3: Gamed tests**
- Given a solution that hard-codes answers
- When reviewed
- Then the note says fail.

## 6. Dependencies

- Specs 35 (scenarios), 37 (frozen tasks).
- Also used: 29, 30.
- Libraries: standard library.
- External: Gemini quota, Docker.

## 7. Data Model and Key Entities

Files: `scripts/run_live.py`, `tests/test_run_live.py`, `docs/transcripts/`, `context/project-structure.md`.

## 8. Interface Contracts

```
.\.venv\Scripts\python.exe scripts\run_live.py <scenario-slug> [--force]
```

## 9. Edge Cases and Error Handling

- **Free-tier limit**: wait and run the rest later.
- **A run that does not show several fixes**: try again with another task, and keep a note of the attempts.
- **The model writing a path or key-like text**: redacted and noted.

## 10. Open Questions and Assumptions

- **Assumption**: transcripts are Markdown, one per scenario.
- **Open** (roadmap question 10): quota decides how soon all runs finish.
- **Assumption**: this script replaces the temporary one from spec 33.

## 11. Milestones

1. **M1** (2 h): script and its test (7.5.1).
2. **M2** (2 h): live runs (7.5.2).
3. **M3** (2.5 h): review and scan (7.5.3, 7.5.4).
