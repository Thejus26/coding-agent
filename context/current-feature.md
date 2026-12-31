# Current Feature: sandbox-image-and-settings-decision

## Status

In Progress

## Goals

Spec: `context/specs/09-sandbox-image-and-settings-decision.md` (roadmap task 3.1, estimate 4 h).

**Deliverables**

1. **M1, decision recorded**: `context/project-overview.md` (open questions) and `context/project-structure.md` section 6 state the same image (`python:3.10-slim`) and limits (memory `512m`, CPU `1`, PIDs `128`). The image is decided; the limits stay provisional until spec 13.
2. **M2, `docker/Dockerfile`**:
   - `FROM` a `python:3.10` slim tag pinned to a patch version.
   - `pytest` and every package it needs, each pinned with `==`.
   - Non-root user with a fixed numeric ID, set as the default user.
   - Empty `/work` directory.
   - No project file, secret or environment variable copied in.
3. **M3, `docs/sandbox.md`**, with headings `Image`, `Run flags`, `Exit codes`, `Windows mounts`, `Stopping a container`, `Unverified`, `Revisit when`. Each claim has a source and date, covering:
   - Every flag in `context/coding-standards.md` section 4.4, plus `--pull never` and `--memory-swap`.
   - `docker run` exit codes for a stopped daemon, a missing image, a bad flag and a killed container.
   - Bind mounts on Windows paths with spaces.
   - Killing and removing a container by name.
   - Anything not confirmed from official docs or by trying it goes under `Unverified`.

**Key signatures and errors**: none. This feature adds no Python code, tool or `CodingAgentError` use.

**Acceptance checks** (manual, need Docker Desktop with Linux containers)

| Command | Expected |
|---|---|
| `docker build -t coding-agent-sandbox docker/` | exit 0 |
| `docker run --rm coding-agent-sandbox id -u` | a number other than `0` |
| `docker run --rm --network none coding-agent-sandbox python -m pytest --version` | the pinned version |
| build with Docker Desktop stopped | fails with Docker's own message, no host fallback |

Offline gates (pytest, ruff, format, mypy) stay green.

## Notes

- Branch: `feature/sandbox-image-and-settings-decision`.
- Out of scope: building `docker run` arguments (spec 10), running containers from code (spec 11), proving isolation (spec 13), package installs, other languages.
- Only the image build needs network access.
- If the base image pull fails or is rate limited, retry later. Do not switch base without asking.
- Never prune or remove other images or containers on this machine.
- Assumptions to settle at implementation: the patch version, the user ID, the `/work` path, and pinning by tag (a digest would be stricter).
- Revisit when: a task needs another package, Python 3.10 images stop being updated, or the Docker tests show the limits are wrong.

## History

- **candidate-practice-tasks** (2026-12-31): Added 14 candidate practice tasks under `tasks/<name>/` (M1: `roman-numerals`, `run-length-encoding`, `balanced-brackets`, `word-frequency`, `merge-intervals`; M2: `lru-cache`, `matrix-spiral`, `semver-compare`, `csv-line-parser`, `bank-ledger`; M3: `expression-evaluator`, `text-justify`, `business-days`, `toposort-with-cycles`), 14 static reference solutions under `tests/task_solutions/<name>/<module>.py`, and `tests/test_tasks.py` (load, reference-solution placement, and size checks without importing task/solution code). Fixed `B905` in `semver.py`. All offline gates green (372 passed, 4 skipped, ruff, format, mypy).
- **hostile-path-tests** (2026-12-31): Extended `tests/test_workspace.py` with snapshot-verified hostile-path tables, real outside absolute path, case tricks, shadowing writes, outside-pointing Windows junctions (via `_winapi.CreateJunction`, cleaned up without following), file symlink to outside (skips cleanly with reason when OS refuses), and no-host-path (`str(exc)`) checks. No guard changes needed. All gates green (323 passed, 4 skipped, ruff, format, mypy).
- **path-guard-and-file-operations** (2026-12-31): Extended `src/coding_agent/workspace.py` with `Workspace._guard_path()` (string, reserved-name, resolve/containment, and symlink/junction checks), `list_files()`, `read_text()`, and `write_text()` (exact-match policy, `r+b`+truncate, UTF-8 without newline translation, NUL rejection, bounded reads/truncation, and chained `OSError` causes), plus comprehensive tests in `tests/test_workspace.py`. All gates green (288 passed, 3 skipped, ruff, format, mypy).
- **workspace-copy** (2026-12-31): Added `src/coding_agent/workspace.py` (frozen `Workspace` dataclass and `create_workspace(source, files, workspaces_root, *, run_id=None)` with symlink/junction component checks, path validation before creation, byte-for-byte copies, and non-leaking `TaskError` messages), `tests/test_workspace.py`, and noted in `README.md` that old workspaces pile up under `data/` and are cleared by hand. All gates green (218 passed, 2 skipped, ruff, format, mypy).
- **task-loader** (2026-12-31): Added `src/coding_agent/task.py` (frozen `Task` dataclass and `load_task(path, *, max_file_chars=...)` with symlink/junction checks, required file/dir validation, bounded `utf-8-sig` reads, NUL rejection, strict `expected_tests` parsing, shadowing starter-file rejection, stray-file ignoring, and non-leaking `TaskError` messages) and `tests/test_task.py` (26 tests). All gates green (161 passed, 1 skipped, ruff, format, mypy).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
