# 04. Task Loader

- **Roadmap source**: `spec-roadmap.md`, Sprint 2 > Task 2.1 (subtasks 2.1.1 to 2.1.4)
- **Branch**: `feature/task-loader`
- **Estimate**: 5.5 h
- **Status**: Not started

## 1. Overview

Build `task.py`, which reads a task folder into a `Task` object and refuses anything incomplete or unsafe before the model is ever called.

Business value: a broken task would waste free-tier requests and distort the comparison. Refusing it early keeps results honest.

Relation to the roadmap: first task of Sprint 2. Spec 05 copies the files it lists, spec 08 uses it to check the practice tasks, and the runner (roadmap task 6.2) calls it.

## 2. Goals and Non-Goals

**Goals**
- Load a valid task into an immutable `Task`.
- Refuse incomplete, oversized, non-text or linked content with `TaskError`.
- Keep host paths out of every message.

**Non-goals**
- Copying the task (spec 05) and guarding model paths (spec 06).
- Running any task code (Sprint 3).
- Choosing the final 10 tasks (roadmap task 7.4).

## 3. Functional Requirements

1. `load_task(path: Path, *, max_file_chars: int) -> Task` reads `task.md`, `task.json`, `solution/*.py` and `tests/test_*.py`, without subfolders. It never imports or runs any of them.
2. `Task` is a frozen dataclass with the fields in section 7. File names are stored as relative paths with `/` separators, sorted.
3. It raises `TaskError` when the folder, `task.md`, `task.json`, `solution/` or `tests/` is missing, or when `solution/` has no `*.py` file or `tests/` has no `test_*.py` file.
4. It raises `TaskError` when `task.json` is not a JSON object or `expected_tests` is not a positive integer. `true` is not an integer here. Other keys are ignored (inferred).
5. It raises `TaskError` when a task file is longer than `max_file_chars` characters or is not UTF-8 text, or contains a NUL character (the last is inferred). It reads no more than the limit needs.
6. It raises `TaskError` when the task folder, or anything inside it, is a symlink or a junction (inferred). Python 3.10 has no `Path.is_junction`, so junctions are detected from the reparse-point file attribute.
7. A starter file named like a test tool, such as `pytest.py`, `conftest.py` or `_pytest.py`, raises `TaskError` (inferred: it could shadow the test runner).
8. `TaskError` messages are fixed wording plus a task-relative path. An `OSError` becomes `TaskError` without its text.
9. `tests/test_task.py` covers: the sample task; each missing part; empty `solution/` and `tests/`; bad JSON, JSON that is not an object, and `expected_tests` of `0`, `-1`, `"3"`, `2.5` and `true`; oversized, binary and NUL content; a link (junction on Windows); a shadowing file name; ignored stray files; and no absolute path in any message.

## 4. Non-Functional Requirements

- **Safety**: task content is data and is never executed.
- **Privacy**: no message holds an absolute host path or file contents.
- **Boundedness**: no file is read without a size cap.
- **Isolation**: `task.py` imports only the standard library, `models` and `errors`.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Load a task**
- Given a complete task folder
- When `load_task` runs
- Then it returns the description, the file lists and `expected_tests`.

**US-2: Refuse an incomplete task**
- Given a task with no `tests/` folder
- When `load_task` runs
- Then `TaskError` is raised and no model call happens.

**US-3: Refuse an oversized file**
- Given a `task.md` above the limit
- When `load_task` runs
- Then `TaskError` names `task.md` only.

## 6. Dependencies

- Specs 02 (`TaskError`, the file limit constant passed in by callers), 03 (sample task fixture).
- Libraries: standard library.
- External: none.

## 7. Data Model and Key Entities

| `Task` field | Meaning |
|---|---|
| `name` | Folder name |
| `root` | Task folder path |
| `description` | Text of `task.md` |
| `expected_tests` | Positive integer from `task.json` |
| `solution_files` | Tuple of `solution/<name>.py` |
| `test_files` | Tuple of `tests/test_<name>.py` |

`Task` lives in `task.py` (roadmap 2.1.1). Files: `src/coding_agent/task.py`, `tests/test_task.py`.

## 8. Interface Contracts

```python
def load_task(path: Path, *, max_file_chars: int) -> Task: ...
```

Errors: `TaskError` only.

## 9. Edge Cases and Error Handling

- **Path is a file**: `TaskError`.
- **`__pycache__` or other stray files**: ignored and not listed.
- **`conftest.py` or `__init__.py` in `tests/`**: not matched by `test_*.py`, so not listed. A task cannot rely on them.
- **A UTF-8 byte order mark**: accepted and removed from the text (inferred).
- **`expected_tests` that is wrong**: not detectable here. Spec 08's check with the sandbox (roadmap task 3.6) finds it.

## 10. Open Questions and Assumptions

- **Contradiction flagged**: the limit `MAX_FILE_CHARS` lives in `config.py`, but `project-structure.md` section 3 lets `task.py` import only `models` and `errors`. This spec passes the limit in as `max_file_chars`.
- **Assumption**: task files use the same limit as model writes. No source gives a separate one.
- **Open** (roadmap question 9): which 10 tasks are used does not affect the loader.

## 11. Milestones

1. **M1** (1.5 h): load a valid task (2.1.1).
2. **M2** (1.5 h): missing and invalid parts (2.1.2).
3. **M3** (1.5 h): size, text and link refusals (2.1.3).
4. **M4** (1 h): `test_task.py` (2.1.4).
