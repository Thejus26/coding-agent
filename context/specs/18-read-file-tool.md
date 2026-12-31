# 18. `read_file` Tool

- **Roadmap source**: `spec-roadmap.md`, Sprint 4 > Task 4.4 (subtasks 4.4.1 to 4.4.3)
- **Branch**: `feature/read-file-tool`
- **Estimate**: 3.5 h
- **Status**: Not started

## 1. Overview

Add `tools/read_file.py`, which returns the text of the task description, a solution file or a test file.

Business value: the model cannot solve or fix a task without reading it. File text is also where injected instructions would arrive.

Relation to the roadmap: fourth task of Sprint 4, after specs 06, 15 and 16. Spec 21 registers it.

## 2. Goals and Non-Goals

**Goals**
- Read any allowed file.
- Return cleaned, capped text.
- Refuse everything else safely.

**Non-goals**
- Path rules (spec 06).
- Cutting to the observation size (roadmap task 5.4).
- Reading line ranges or `task.json`.

## 3. Functional Requirements

1. The tool is named `read_file`. Its schema requires one string `path` with `minLength: 1` and a maximum length chosen at implementation, and no other properties.
2. It calls `Workspace.read_text(path, max_chars=<file limit>)` with `MAX_FILE_CHARS` passed in.
3. It passes the text through `clean_text`. Indentation and newlines are unchanged.
4. Truncated text is a normal result, with the marker from the workspace.
5. An empty file returns an empty result marked `(empty file)` (inferred).
6. Missing, outside, unknown and non-text files raise `ToolExecutionError` with the relative wording of spec 06.
7. The text is returned only as the tool result. It is never logged.
8. `tests/test_read_file.py` covers: each kind of allowed file; missing argument; wrong type; hostile path; `task.json`; binary content; an oversized file; control characters removed; and a file holding "ignore previous instructions" returned unchanged as data.

## 4. Non-Functional Requirements

- **Safety**: file text is untrusted data and never changes the tool's behavior.
- **Boundedness**: at most `MAX_FILE_CHARS` characters.
- **Privacy**: no contents in logs, no host path in errors.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Read the task**
- Given `task.md`
- When read
- Then its text is returned.

**US-2: Escape refused**
- Given `../secret`
- When read
- Then `ToolExecutionError` is raised.

**US-3: Long file**
- Given a file over the limit
- When read
- Then the result ends with a truncation marker.

## 6. Dependencies

- Specs 06 (`read_text`), 15 (registry), 16 (`clean_text`).
- Libraries: standard library.
- External: none.

## 7. Data Model and Key Entities

Files: `src/coding_agent/tools/read_file.py`, `tests/test_read_file.py`.

## 8. Interface Contracts

```json
{"name": "read_file", "parameters": {"type": "object", "properties": {"path": {"type": "string", "minLength": 1}}, "required": ["path"], "additionalProperties": false}}
```

Call `{"path": "solution/roman.py"}` returns the file's text. Errors: `ToolExecutionError`, `InvalidArgumentsError`.

## 9. Edge Cases and Error Handling

- **A file at the limit**: `MAX_FILE_CHARS` (`8000`) is not above `MAX_OBSERVATION_CHARS`, so the loop never cuts a file the model wrote.
- **Repeated reads**: allowed; each counts as a step.
- **`\r\n` files**: shown with `\n`.

## 10. Open Questions and Assumptions

- **Decision** (yours): `MAX_FILE_CHARS` was lowered from `20000` to `8000`, so the model can read back any file it writes. A task needing longer files would have to raise both limits together.
- **Assumption**: the empty-file text.
- **Open** (roadmap question 5, resolved): one of the four tools.

## 11. Milestones

1. **M1** (1 h): schema and function (4.4.1).
2. **M2** (1 h): refusals (4.4.2).
3. **M3** (1.5 h): tests (4.4.3).
