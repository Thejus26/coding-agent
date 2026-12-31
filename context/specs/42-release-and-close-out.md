# 42. Release and Close-Out

- **Roadmap source**: `spec-roadmap.md`, Sprint 8 > Task 8.4 (subtasks 8.4.1 to 8.4.4)
- **Branch**: `docs/release-and-close-out`
- **Estimate**: 3 h
- **Status**: Not started

## 1. Overview

Prove a fresh clone works, merge to `master` and mark the project done.

Business value: a project that only works on the machine that built it is not finished.

Relation to the roadmap: last task, after spec 41.

## 2. Goals and Non-Goals

**Goals**
- A fresh clone passing every gate.
- No secret or generated file tracked.
- The work on `master` and the trackers updated.

**Non-goals**
- CI and packaging (out of scope).
- Pushing to a remote, unless you ask.
- New features.

## 3. Functional Requirements

1. The finished work is committed on the branch first. Every commit and the merge need your permission. Paths are staged one by one, and commit messages carry no AI attribution (subtask 8.4.3, your decision on the order).
2. A clone of that branch into a new temporary folder, with a new `.venv`, follows `code-build.md`, builds the image, and passes the four gates and `pytest -q -m docker` (subtask 8.4.1).
3. `git ls-files 06-coding-agent` shows no `.env`, `.venv/`, `data/` contents or caches (subtask 8.4.2). `.env.example` is tracked and holds placeholders only.
4. `current-feature.md`, `feature-history.md` and the series `README.md` show project 06 as done, and are committed on the branch (subtask 8.4.4).
5. The branch is then merged to `master` once (subtask 8.4.3). Branches are deleted only after you say so.
6. No new test module. The gates on the clone are the check.

## 4. Non-Functional Requirements

- **Reproducibility**: the clone needs no file from the original folder.
- **Privacy**: no secret in the tracked files.
- **Safety**: nothing is deleted without confirmation.

## 5. User Stories

**US-1: Clean clone**
- Given a new folder
- When the setup steps run
- Then all gates pass.

**US-2: Missing file**
- Given a file never committed
- When the clone is tested
- Then it fails, and the file is added.

**US-3: No permission**
- Given no approval
- When ready to merge
- Then nothing is committed or merged.

## 6. Dependencies

- Specs 41 (final documents).
- Libraries: none.
- External: Git, Docker.

## 7. Data Model and Key Entities

Files: `context/current-feature.md`, `context/feature-history.md`, `../README.md`.

## 8. Interface Contracts

| Check | Expected result |
|---|---|
| Four gates on the clone | All pass |
| `pytest -q -m docker` | All pass |
| `git ls-files 06-coding-agent` | No ignored content |

## 9. Edge Cases and Error Handling

- **The clone holds the whole series**: work inside `06-coding-agent` only.
- **The sandbox image already exists**: rebuild it from the clone's `Dockerfile`.
- **A secret found in history**: stop, tell you and replace the key. Do not rewrite history without permission.

## 10. Open Questions and Assumptions

- **Contradiction flagged**: the roadmap tests the clone (8.4.1) before committing (8.4.3) and updates trackers (8.4.4) after the merge. By your decision the order is commit, clone and check, trackers, then one merge.
- **Assumption**: the series README update is inferred, as in the roadmap.
- **Assumption**: the repository is rooted at the series folder, and `master` is its only branch today.

## 11. Milestones

1. **M1** (0.5 h): commit on the branch (8.4.3).
2. **M2** (1.5 h): fresh-clone check (8.4.1).
3. **M3** (0.5 h): tracked-file check (8.4.2).
4. **M4** (0.5 h): trackers, then merge (8.4.4).
