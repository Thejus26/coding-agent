# 17. `list_files` Tool

- **Roadmap source**: `spec-roadmap.md`, Sprint 4 > Task 4.3 (subtasks 4.3.1 to 4.3.3)
- **Branch**: `feature/list-files-tool`
- **Estimate**: 2.5 h
- **Status**: Not started

## 1. Overview

Add `tools/list_files.py`, which tells the model which files the workspace holds and how big they are.

Business value: the model learns the file names without any way to look elsewhere.

Relation to the roadmap: third task of Sprint 4, after specs 06, 15 and 16. Spec 21 registers it.

## 2. Goals and Non-Goals

**Goals**
- One tool with no arguments.
- A short, clear listing.
- Safe errors.

**Non-goals**
- Path checks (spec 06).
- Reading contents (spec 18).
- Searching, globbing or listing other folders (out of scope).

## 3. Functional Requirements

1. The tool is named `list_files`. Its schema has no properties and `additionalProperties: false`.
2. It returns one line per file from `Workspace.list_files()`, as `<path> (<size> bytes)`, in sorted order. `task.json` is not listed.
3. Each path is passed through `safe_log_text` before it is shown (inferred).
4. An empty listing returns `No files.` and is a normal result (inferred).
5. An `OSError` or missing workspace becomes `ToolExecutionError` with `the workspace could not be listed` and no host path.
6. The tool only reads. It calls no `Path` or `os` function itself.
7. `tests/test_list_files.py` covers: the sample listing; `task.json` absent; extra arguments refused; an unusual file name; and a removed workspace.

## 4. Non-Functional Requirements

- **Least privilege**: no parameter lets the model choose a folder.
- **Privacy**: no absolute path in the result or errors.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: See the files**
- Given a sample workspace
- When the tool is called
- Then `task.md`, the solution and the test are listed.

**US-2: No arguments**
- Given `{"path": ".."}`
- When called
- Then `InvalidArgumentsError` is raised.

**US-3: Missing workspace**
- Given the workspace was removed
- When called
- Then the error names no host path.

## 6. Dependencies

- Specs 06 (workspace), 15 (registry), 16 (`safe_log_text`).
- Libraries: standard library.
- External: none.

## 7. Data Model and Key Entities

Files: `src/coding_agent/tools/list_files.py`, `tests/test_list_files.py`.

## 8. Interface Contracts

```json
{"name": "list_files", "parameters": {"type": "object", "properties": {}, "additionalProperties": false}}
```

Example result:

```
solution/roman.py (120 bytes)
task.md (540 bytes)
tests/test_roman.py (610 bytes)
```

Errors: `ToolExecutionError`.

## 9. Edge Cases and Error Handling

- **A file deleted during the run**: it is left out or reported as a safe error, never a crash.
- **Repeated calls**: same result, no side effects.
- **A very long file name**: shortened to 200 characters in the listing.

## 10. Open Questions and Assumptions

- **Assumption**: the line format and empty text.
- **Assumption**: spec 06's `list_files` raises `ToolExecutionError` for a missing workspace, or the tool maps the `OSError`.
- **Open** (roadmap question 5, resolved): one of the four tools.

## 11. Milestones

1. **M1** (1 h): schema and function (4.3.1).
2. **M2** (0.5 h): failure mapping (4.3.2).
3. **M3** (1 h): tests (4.3.3).
