# 19. `write_file` Tool

- **Roadmap source**: `spec-roadmap.md`, Sprint 4 > Task 4.5 (subtasks 4.5.1 to 4.5.3)
- **Branch**: `feature/write-file-tool`
- **Estimate**: 4 h
- **Status**: Not started

## 1. Overview

Add `tools/write_file.py`, the only tool that changes anything: it replaces the whole content of one starter solution file.

Business value: this is how the agent fixes its code. Keeping it narrow is how test cheating by editing files is blocked.

Relation to the roadmap: fifth task of Sprint 4, after specs 06, 15 and 16. Spec 21 registers it.

## 2. Goals and Non-Goals

**Goals**
- Whole-file replacement of a solution file.
- Content written exactly as sent.
- Refusals that change nothing.

**Non-goals**
- Path rules (spec 06).
- Partial edits, search and replace, creating, deleting or renaming (out of scope).
- Checking that the code is correct; the tests do that.

## 3. Functional Requirements

1. The tool is named `write_file`. Its schema requires strings `path` and `content`, with no other properties. The description says the whole file is replaced.
2. It calls `Workspace.write_text(path, content, max_chars=<file limit>)`.
3. Content is not cleaned or reformatted. Newlines are written as sent.
4. Success returns `Wrote N characters to <path>.` (inferred).
5. Writes to tests, `task.md`, `task.json`, new files or outside paths raise `ToolExecutionError` and change nothing.
6. Content over `MAX_FILE_CHARS`, or not encodable as UTF-8, raises `ToolExecutionError` and changes nothing.
7. Content holding a NUL character raises `ToolExecutionError` (inferred: the file could not be read back).
8. Empty content is allowed.
9. Content is never logged.
10. `tests/test_write_file.py` covers: a multi-line round trip with tabs and `\r\n`; every refusal in requirements 5 to 7 with the workspace unchanged; exactly the limit and one over; empty content; missing and extra arguments; and the original task unchanged.

## 4. Non-Functional Requirements

- **Least privilege**: only starter solution files can change.
- **Safety**: written code is never imported or run on the host.
- **Boundedness**: at most `MAX_FILE_CHARS` characters.
- **Privacy**: no contents in logs or errors.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Fix the code**
- Given `solution/roman.py`
- When new content is written
- Then the file holds exactly that content.

**US-2: Tests stay read-only**
- Given `tests/test_roman.py`
- When a write is tried
- Then it is refused and unchanged.

**US-3: Too large**
- Given content one character over the limit
- When written
- Then it is refused.

## 6. Dependencies

- Specs 06 (`write_text`), 15 (registry), 16 (`safe_log_text`).
- Libraries: standard library.
- External: none.

## 7. Data Model and Key Entities

Files: `src/coding_agent/tools/write_file.py`, `tests/test_write_file.py`.

## 8. Interface Contracts

```json
{"name": "write_file", "parameters": {"type": "object", "properties": {"path": {"type": "string", "minLength": 1}, "content": {"type": "string"}}, "required": ["path", "content"], "additionalProperties": false}}
```

Result: `Wrote 212 characters to solution/roman.py.` Errors: `ToolExecutionError`, `InvalidArgumentsError`.

## 9. Edge Cases and Error Handling

- **A very large argument**: the LLM client may refuse to parse arguments over its byte limit, giving an invalid-arguments error first. Non-ASCII content reaches that limit sooner.
- **The model sends a fragment meaning to patch**: the whole file is replaced. The description warns it.
- **Code that tries to cheat**, such as reading the tests at run time: allowed to be written; the sandbox contains it. Review by hand later.
- **A failed disk write**: `ToolExecutionError`. The file may be partly written.

## 10. Open Questions and Assumptions

- **Contradiction flagged**: spec 06 does not refuse NUL on write but refuses it on read. Add the same check to `write_text`, or keep it in the tool as requirement 7 does.
- **Decision** (yours): the write limit is `8000`, matching the observation limit (see spec 18).
- **Open** (roadmap question 3, resolved): tests cannot be changed.

## 11. Milestones

1. **M1** (1.5 h): schema and function (4.5.1).
2. **M2** (1 h): refusals (4.5.2).
3. **M3** (1.5 h): tests (4.5.3).
