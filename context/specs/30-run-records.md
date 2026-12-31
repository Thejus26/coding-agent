# 30. Run Records

- **Roadmap source**: `spec-roadmap.md`, Sprint 6 > Task 6.3 (subtasks 6.3.1 to 6.3.4)
- **Branch**: `feature/run-records`
- **Estimate**: 5.5 h
- **Status**: Not started

## 1. Overview

Add one JSON line per run to `data/results/runs.jsonl`.

Business value: the one-shot vs fix-loop comparison is built entirely from these lines.

Relation to the roadmap: third task of Sprint 6, after spec 29. Specs 31 and the batch runner (roadmap task 7.3) use it, and the results (task 8.2) read it.

## 2. Goals and Non-Goals

**Goals**
- One complete line per run.
- Time and token counts.
- A results path that can be changed.

**Non-goals**
- Tables and conclusions (roadmap task 8.2).
- Resuming a batch (task 7.3).
- Saving transcripts (task 7.5).

## 3. Functional Requirements

1. `append_record(result: RunResult, path: Path) -> None` in `runner.py` (inferred) appends one JSON object and a newline, in UTF-8, creating the parent folder.
2. The line holds `task`, `mode`, `outcome`, `test_runs`, `model_turns`, `stop_reason` and `model`.
3. It also holds `duration_seconds`, `prompt_tokens`, `completion_tokens`, a UTC `timestamp` in ISO 8601 (inferred) and `run_id` (inferred: it links a line to its workspace).
4. `model` is passed in by the caller, since `runner.py` does not import `config`.
5. A missing token count is written as `null`, never `0`.
6. The line holds no history, file contents, keys or absolute paths.
7. Earlier lines are never rewritten.
8. The results path is a parameter. The default used by callers is `data/results/runs.jsonl`.
9. A write failure raises `ConfigError` with no host path (inferred). If it happens while an LLM or sandbox error is being recorded, it is logged and the original error is raised.
10. `coding-standards.md` section 4.5 and both rule files list the same fields.
11. `tests/test_runner.py` covers: a record that parses back; `null` tokens; two runs giving two lines; each of `passed`, `failed`, `error` and the turn limit; a path in `tmp_path`; a write failure; and no contents or host paths.

## 4. Non-Functional Requirements

- **Privacy**: records hold counts and names only.
- **Traceability**: each line can be matched to a workspace.
- **Isolation**: tests write only to `tmp_path`.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Record a pass**
- Given a finished run
- When recorded
- Then one line with all fields is added.

**US-2: Trial run**
- Given another results path
- When recorded
- Then the experiment file is unchanged.

**US-3: Unwritable path**
- Given a path that is a folder
- When recorded
- Then `ConfigError` is raised.

## 6. Dependencies

- Specs 29 (`RunResult`).
- Libraries: standard library.
- External: none.

## 7. Data Model and Key Entities

Files: `src/coding_agent/runner.py`, `tests/test_runner.py`, `context/coding-standards.md`.

## 8. Interface Contracts

```json
{"timestamp": "2027-01-15T10:00:00Z", "run_id": "<id>", "task": "roman-numerals", "mode": "loop",
 "model": "gemini-3.5-flash-lite", "outcome": "passed", "stop_reason": "final_answer",
 "test_runs": 2, "model_turns": 5, "duration_seconds": 14.2,
 "prompt_tokens": 3100, "completion_tokens": 420}
```

Shown wrapped; each record is one line.

## 9. Edge Cases and Error Handling

- **A process killed mid-write**: a broken last line is possible. Readers must skip and report it.
- **Two processes writing at once**: not supported. Run one batch at a time.
- **Interrupted run**: no line.

## 10. Open Questions and Assumptions

- **Assumption**: the extra fields `timestamp` and `run_id`.
- **Assumption**: `ConfigError` for a write failure, because no error class fits better.
- **Open** (roadmap question 17, resolved): listed fields plus duration and tokens.

## 11. Milestones

1. **M1** (1.5 h): core fields (6.3.1).
2. **M2** (1 h): time, tokens and standards (6.3.2).
3. **M3** (1 h): results path (6.3.3).
4. **M4** (2 h): tests (6.3.4).
