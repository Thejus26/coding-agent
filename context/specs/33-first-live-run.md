# 33. First Live Run

- **Roadmap source**: `spec-roadmap.md`, Sprint 6 > Task 6.6 (subtasks 6.6.1 to 6.6.3)
- **Branch**: `feature/first-live-run`
- **Estimate**: 4.5 h
- **Status**: Not started

## 1. Overview

Run the real model on an easy task for the first time, and fix what breaks.

Business value: fakes cannot show whether Gemini accepts our requests or whether the prompt works.

Relation to the roadmap: last task of Sprint 6, after specs 32 and 14. Sprint 7's trials and transcripts build on it.

## 2. Goals and Non-Goals

**Goals**
- One opt-in smoke test.
- `roman-numerals` run in both modes, with notes.
- At least one easy task solved end to end.

**Non-goals**
- Choosing the 10 tasks (roadmap task 7.4).
- Saved transcripts (task 7.5).
- The experiment (task 8.1).

## 3. Functional Requirements

1. `tests/test_live_llm.py` has one `@pytest.mark.live` test. It offers one tool, gets a tool request, sends a made-up result back and gets a reply, which exercises the thought signature (inferred). It runs no model code.
2. The default `pytest -q` deselects it. `pytest -q -m live` runs it, and skips it without a key (inferred).
3. `roman-numerals` is run once in `loop` and once in `one-shot` mode with `-v` and a trial `--results` file.
4. The log, message history and final solution file of each are read.
5. `docs/first-live-run.md` (inferred) records, per run: outcome, test runs, turns, tokens, what went wrong and what was changed.
6. Request-format and prompt problems are fixed, with an offline test for each code fix.
7. A rerun has no HTTP 400, and at least one run passes grading.
8. The notes hold no key or host path.

## 4. Non-Functional Requirements

- **Safety**: model code runs only in the sandbox.
- **Privacy**: only practice task text is sent.
- **Honesty**: failed runs are recorded too.
- **Boundedness**: the usual limits apply. Nothing is raised to force a pass.

## 5. User Stories

**US-1: First pass**
- Given a working setup
- When the task is run
- Then grading says `passed`.

**US-2: Format error**
- Given an HTTP 400
- When fixed
- Then a rerun gets past it.

**US-3: No key**
- Given no key
- When live tests run
- Then they are skipped.

## 6. Dependencies

- Specs 32 (review done), 14 (validated tasks).
- Libraries: pytest.
- External: Gemini key with free quota, Docker.

## 7. Data Model and Key Entities

Files: `tests/test_live_llm.py`, `docs/first-live-run.md`, and any fixes.

## 8. Interface Contracts

| Command | Expected result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q -m live` | Passes with a key |
| `.\.venv\Scripts\python.exe -m coding_agent tasks\roman-numerals -v --results data\results\trial.jsonl` | Exit `0` or `4` |
| The same with `--mode one-shot` | Exit `0` or `4` |

## 9. Edge Cases and Error Handling

- **Quota or rate limit**: wait and rerun. The run is recorded as `error`.
- **A different result on a rerun**: expected. Note it.
- **The task never passes**: try another easy task, and record both.
- **Changed API behavior**: update `docs/llm-provider.md`.

## 10. Open Questions and Assumptions

- **Assumption** (your decision): the command line cannot show the message history and the transcript script comes later (roadmap 7.5.1), so this task reads `RunResult.history` with a temporary script that is not committed.
- **Open** (roadmap question 10): these runs give the first real request counts per task.
- **Assumption**: the smoke test's two-turn shape.

## 11. Milestones

1. **M1** (1 h): smoke test (6.6.1).
2. **M2** (1.5 h): two runs and notes (6.6.2).
3. **M3** (2 h): fixes and rerun (6.6.3).
