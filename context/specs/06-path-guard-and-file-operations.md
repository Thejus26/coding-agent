# 06. Path Guard and File Operations

- **Roadmap source**: `spec-roadmap.md`, Sprint 2 > Task 2.3 (subtasks 2.3.1 to 2.3.5)
- **Branch**: `feature/path-guard-and-file-operations`
- **Estimate**: 8.5 h
- **Status**: Not started

## 1. Overview

Finish `workspace.py`: the only gate between a model-supplied string and a file. It lists, reads and writes inside one workspace, and refuses everything else.

Business value: least privilege is a learning goal of this project. An agent that cannot write tests or new files cannot "cheat" that way.

Relation to the roadmap: third task of Sprint 2, on top of spec 05. Spec 07 attacks it, and the file tools (roadmap tasks 4.3 to 4.5) call it.

## 2. Goals and Non-Goals

**Goals**
- One path check used by every file operation.
- List, read and write limited to known files.
- Writes limited to starter solution files.
- Messages that never reveal host paths.

**Non-goals**
- Tool schemas and argument validation (roadmap task 4.1 onward).
- Cleaning control characters for the model (roadmap task 4.2).
- Hostile-input test tables (spec 07).
- Creating, deleting or renaming files (out of scope in the overview).

## 3. Functional Requirements

**Path check (subtasks 2.3.1 and 2.3.2)**

1. Every operation that takes a path passes it through one private check in `workspace.py`. No other module resolves a model-supplied path.
2. The check raises `ToolExecutionError` for: an empty or blank string; a NUL or other control character; an absolute path; a leading `/`; a drive letter; a UNC path; any backslash; a `..` or `.` part; a `:` (alternate data stream, inferred).
3. It refuses a part that is a Windows reserved name (`CON`, `CONIN$`, `CONOUT$`, `PRN`, `AUX`, `NUL`, `COM0` to `COM9`, `LPT0` to `LPT9`, and the superscript-digit forms), with or without an extension, and a part ending in a dot or space (inferred).
4. It joins the path to the workspace root, resolves it, and only then requires the result to be inside the resolved root with `is_relative_to`. String-prefix comparison is forbidden.
5. It refuses any symlink or junction on the way (stricter than the standards, which refuse only those leaving the workspace; inferred). Junctions are found from the reparse-point attribute because Python 3.10 has no `Path.is_junction`.
6. After these checks, the path must equal, character for character, one of the files copied into the workspace. This stops case changes and 8.3 short names.

**Operations (subtasks 2.3.3 to 2.3.5)**

7. `list_files()` returns the known files except `task.json`, each with its size in bytes, sorted, with `/` separators.
8. `read_text(path, *, max_chars)` returns `task.md`, a solution file or a test file as UTF-8 text. `task.json` is refused.
9. A read longer than `max_chars` is cut and ends with a marker stating it was truncated. The result, marker included, is never longer than `max_chars`.
10. A missing file, a non-UTF-8 file or one with a NUL character raises `ToolExecutionError` (`not a text file` for the last two).
11. `write_text(path, content, *, max_chars)` replaces the whole content of a solution file that was in the starter, and returns the number of characters written.
12. It refuses a test file, `task.md`, `task.json`, a new file, content over `max_chars` and content that cannot be encoded as UTF-8. A refused write changes nothing.
13. Line endings are written and read exactly as given, with no newline translation.
14. An `OSError` becomes `ToolExecutionError` with fixed wording and `from exc`. Messages show at most the relative path.
15. `tests/test_workspace.py` covers each refusal in requirements 2 to 6, 10 and 12, plus listing order, truncation at and over the limit, and a round trip of `\n` and `\r\n` content.

## 4. Non-Functional Requirements

- **Safety**: no operation reaches a file outside the workspace's known set.
- **Boundedness**: reads and writes are capped.
- **Privacy**: no message or log holds an absolute host path or file contents.
- **Least privilege**: the module has no delete, rename or create-file operation.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Fix a solution**
- Given a starter file `solution/roman.py`
- When new content is written to it
- Then reading it returns exactly that content.

**US-2: Tests are protected**
- Given `tests/test_roman.py`
- When a write to it is attempted
- Then `ToolExecutionError` is raised and the file is unchanged.

**US-3: Escape refused**
- Given the path `../outside.txt`
- When it is read
- Then `ToolExecutionError` is raised with no host path.

## 6. Dependencies

- Specs 05 (`Workspace` and its file set).
- Libraries: standard library.
- External: none.

## 7. Data Model and Key Entities

`Workspace` gains the three methods below. The set of known files is fixed at creation and split into read-only and writable (solution files). Files: `src/coding_agent/workspace.py`, `tests/test_workspace.py`.

## 8. Interface Contracts

```python
def list_files(self) -> list[tuple[str, int]]: ...
def read_text(self, path: str, *, max_chars: int) -> str: ...
def write_text(self, path: str, content: str, *, max_chars: int) -> int: ...
```

| Refusal | Message |
|---|---|
| Any path check in requirements 2 to 6 | `path is not allowed` |
| Read of an unknown or missing file | `file not found` |
| Binary or non-UTF-8 file | `not a text file` |
| Write to a non-solution file | `only existing solution files can be written` |
| Content too large | `content is too large` |

The message texts are inferred. Errors: `ToolExecutionError` only.

## 9. Edge Cases and Error Handling

- **Check-then-use race**: a link could be swapped in between the check and the file operation. Nothing else writes to the workspace during a tool call (containers mount it read-only), so this is recorded as a known limit.
- **Hard link to an outside file**: not detectable by path checks. The copy creates none.
- **Empty content**: allowed.
- **A file deleted by hand during a run**: `file not found`.
- **Unknown path that is otherwise safe**: same refusal as a missing file.

## 10. Open Questions and Assumptions

- **Assumption**: allowing only known files is narrower than the standards require. It follows from "write only existing solution files" (your answer) and "read `task.md`, solution or test files".
- **Assumption**: the limit is passed in as `max_chars`, because this module may not import `config`.
- **Assumption**: a solution file's starter set is taken from the file list copied in spec 05.
- **Open** (roadmap question 3, resolved): the agent cannot change tests.

## 11. Milestones

1. **M1** (2 h): string and resolve checks (2.3.1).
2. **M2** (2 h): links and reserved names (2.3.2).
3. **M3** (2.5 h): list and read (2.3.3, 2.3.4).
4. **M4** (2 h): write (2.3.5).
