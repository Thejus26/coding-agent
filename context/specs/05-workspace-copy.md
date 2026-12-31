# 05. Workspace Copy

- **Roadmap source**: `spec-roadmap.md`, Sprint 2 > Task 2.2 (subtasks 2.2.1 to 2.2.3)
- **Branch**: `feature/workspace-copy`
- **Estimate**: 3.5 h
- **Status**: Not started

## 1. Overview

Build the first half of `workspace.py`: every run gets a fresh copy of the task under `data/workspaces/<run-id>/`, and the original folder is only ever read.

Business value: the agent overwrites files. Working on a copy makes every run start from the same place, which a fair one-shot vs fix-loop comparison needs.

Relation to the roadmap: second task of Sprint 2, after spec 04. Spec 06 adds the path guard and file operations to the same module.

## 2. Goals and Non-Goals

**Goals**
- A unique workspace per run.
- Only the task's own files copied.
- The original byte-for-byte unchanged.

**Non-goals**
- Listing, reading and writing inside the workspace (spec 06).
- Loading or validating the task (spec 04).
- Deleting old workspaces. No tool or module deletes them.

## 3. Functional Requirements

1. `create_workspace(source: Path, files: Sequence[str], workspaces_root: Path, *, run_id: str | None = None) -> Workspace` copies exactly the listed relative files from `source` into `workspaces_root / run_id`. The caller passes `task.md`, `task.json`, the solution files and the test files.
2. A missing `run_id` is generated from a UTC timestamp and a random suffix, so two runs never share one (the format is inferred). A given `run_id` must be a plain folder name.
3. Stray files in the source, such as `__pycache__`, `conftest.py` or notes, are not copied.
4. Each listed path must be relative, must stay inside both folders, and must not be a link. Otherwise nothing is copied and `TaskError` is raised (inferred).
5. An existing workspace folder is never reused or overwritten; it raises `TaskError` (inferred: no workspace error class exists).
6. `workspaces_root` is a parameter, created if missing. `workspace.py` holds no hard-coded `data/` path.
7. Files are copied as bytes, so line endings and encoding do not change.
8. A failed copy raises `TaskError` with no host path or `OSError` text. A partly made workspace is left in place and never reused (inferred).
9. The source folder is opened for reading only.
10. `tests/test_workspace.py` covers: the copy holds exactly the listed files; stray files absent; a second call with the same `run_id` refused; an escaping or linked listed path refused; and hashes of the original unchanged after writing to the copy.

## 4. Non-Functional Requirements

- **Isolation**: tests run entirely inside `tmp_path`.
- **Privacy**: messages hold no absolute host path.
- **Least privilege**: the module never deletes or renames.
- **Portability**: works when the project path contains spaces.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Fresh copy**
- Given a loaded task
- When a workspace is created
- Then it holds the task's files and nothing else.

**US-2: Original untouched**
- Given a workspace
- When a solution file in it is changed
- Then the original file has the same hash as before.

**US-3: No reuse**
- Given an existing run folder
- When the same `run_id` is used again
- Then `TaskError` is raised and the folder is unchanged.

## 6. Dependencies

- Specs 04 (the file lists to copy).
- Libraries: standard library.
- External: none.

## 7. Data Model and Key Entities

`Workspace`: the resolved run folder (`root`), the `run_id`, and the fixed set of copied files. Spec 06 adds its methods. Files: `src/coding_agent/workspace.py`, `tests/test_workspace.py`.

## 8. Interface Contracts

```python
def create_workspace(
    source: Path,
    files: Sequence[str],
    workspaces_root: Path,
    *,
    run_id: str | None = None,
) -> Workspace: ...
```

Errors: `TaskError` only.

## 9. Edge Cases and Error Handling

- **Disk full or permission denied**: `TaskError`, no host path.
- **Task file changed between loading and copying**: the copy takes what is on disk then. Do not edit tasks during a run.
- **`workspaces_root` inside the task folder**: refused, so a copy cannot recurse (inferred).
- **Many old workspaces**: they pile up under `data/`. Clearing them is a manual step, noted in `README.md`.

## 10. Open Questions and Assumptions

- **Contradiction flagged**: `project-structure.md` section 3 lets `workspace.py` import only the standard library and `errors`, so it cannot take a `Task` object. The runner passes the file list.
- **Assumption**: `TaskError` is used for copy failures.
- **Assumption**: `task.json` is copied because roadmap 2.2.1 copies the four task parts. Spec 06 hides it from the model.

## 11. Milestones

1. **M1** (1.5 h): run ID and copy of listed files (2.2.1).
2. **M2** (1 h): no reuse, root as a parameter (2.2.2).
3. **M3** (1 h): original-unchanged tests (2.2.3).
