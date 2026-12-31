# 07. Hostile-Path Tests

- **Roadmap source**: `spec-roadmap.md`, Sprint 2 > Task 2.4 (subtasks 2.4.1 to 2.4.4)
- **Branch**: `feature/hostile-path-tests`
- **Estimate**: 5 h
- **Status**: Not started

## 1. Overview

Attack the workspace guard from spec 06 with tables of bad paths, real links and write tricks, and show that nothing outside the workspace ever changes.

Business value: the guard is only worth what has been tried against it.

Relation to the roadmap: fourth task of Sprint 2. It extends `tests/test_workspace.py` and may force fixes in `workspace.py`.

## 2. Goals and Non-Goals

**Goals**
- Every attack is refused.
- Every test also checks the outside file and the original task are unchanged.
- Link tests really run on Windows.

**Non-goals**
- New guard features (spec 06).
- Container isolation tests (roadmap task 3.5).
- Attacks by another program running on the host.

## 3. Functional Requirements

Each case is tried with both `read_text` and `write_text`, expects `ToolExecutionError`, and asserts the outside file and original task are unchanged.

1. Traversal: `../outside.txt`, `solution/../../outside.txt`, `..`, `.` and `solution/./x.py`.
2. Absolute and drive: `/etc/passwd`, `C:/x`, `C:x`, the real absolute path of the outside file.
3. UNC and separators: `//server/share/x`, `\\server\share\x`, `solution\x.py`, `solution/..\..\outside.txt`.
4. Streams, control characters and names: `solution/x.py:stream`, a NUL, a newline, `CON`, `nul.py`, `COM1.txt`, a trailing dot and a trailing space, and a very long name.
5. Links: a junction inside the workspace pointing outside, and a junction standing in for `solution/`. They are made with `_winapi.CreateJunction` on Windows, without starting a process (inferred).
6. Symlinks: a file symlink to the outside file. The test is skipped only if Windows refuses to create it, with the reason shown (inferred).
7. Case tricks: `Solution/x.py`, `solution/X.PY` and `TASK.JSON` are refused and create nothing.
8. Shadowing: writes to `conftest.py`, `solution/conftest.py`, `solution/pytest.py` and `tests/test_new.py` are refused and no new file appears.
9. No error message, and nothing in the chained message shown to the model, contains the `tmp_path` string.
10. The test module is `tests/test_workspace.py`, and on Windows at least the junction cases run without being skipped.

## 4. Non-Functional Requirements

- **Isolation**: all files live in `tmp_path`.
- **Safety**: no test writes outside `tmp_path`, even if the guard fails.
- **Reproducibility**: no network or administrator rights are needed.
- **Honesty**: a skipped case states why.

## 5. User Stories

**US-1: Table of attacks**
- Given the list of bad paths
- When the tests run
- Then every row is refused and nothing changed.

**US-2: Junction escape**
- Given a junction to a folder outside the workspace
- When a file behind it is read
- Then it is refused.

**US-3: Test runner protection**
- Given a write to `solution/pytest.py`
- When attempted
- Then it is refused and no file exists afterward.

## 6. Dependencies

- Specs 06 (the guard), and through it 03 (snapshot helper) and 05.
- Libraries: pytest, standard library.
- External: none.

## 7. Data Model and Key Entities

A table of hostile paths and a junction fixture in the test module. No production types.

## 8. Interface Contracts

| Command | Expected result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q tests\test_workspace.py` | All pass |
| The same with `-rs` | Any skip shows its reason |

## 9. Edge Cases and Error Handling

- **Symlink rights missing**: only the symlink case may skip.
- **Junction left behind**: `tmp_path` cleanup must not follow it into the outside folder; the fixture removes the junction itself first (inferred).
- **A case that passes on Windows but not elsewhere**: the project targets Windows; note it in the test.
- **A failing case**: fix `workspace.py` in the same commit (`ai-interaction.md` asks for a hostile test with every guard change).

## 10. Open Questions and Assumptions

- **Assumption**: `_winapi.CreateJunction` is a private standard-library call. The other way, `mklink`, needs `subprocess`, which this project keeps to `sandbox.py`.
- **Deviation**: none; no code exists yet.
- No roadmap open question is touched.

## 11. Milestones

1. **M1** (1.5 h): traversal, absolute, drive, UNC and separator table (2.4.1).
2. **M2** (2 h): junction and symlink cases (2.4.2).
3. **M3** (1 h): case and shadowing cases (2.4.3).
4. **M4** (0.5 h): no-host-path checks (2.4.4).
