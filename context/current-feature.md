# Current Feature

## Status

Not Started

## Goals

<!-- Measurable criteria and deliverables for the feature -->

## Notes

<!-- Design constraints, module boundaries, API behavior, or tool-schema requirements -->

## History

- **sandbox-protocol-and-command-builder** (2026-12-31): Added `src/coding_agent/sandbox.py` (`Sandbox` protocol and `DockerSandbox` with `_build_command()` and fail-closed `run_tests()`) and `tests/test_sandbox.py` (10 offline unit tests covering exact command list, unique container names, spaces, missing/non-dir/comma rejections without path leaks, canary env var & unsafe flag checks, and `FakeSandbox` protocol conformance). All checks green (`10 passed`, ruff, format, `mypy src`, `MYPYPATH=src mypy tests/test_sandbox.py`).
- **sandbox-image-and-settings-decision** (2026-12-31): Recorded decided image (`python:3.10-slim`) and provisional limits (`512m` memory, `1` CPU, `128` PIDs) in `context/project-overview.md` and `context/project-structure.md`; added `docker/Dockerfile` (`python:3.10.16-slim`, pinned `pytest==8.3.5` and dependencies, non-root `1000:1000`, empty `/work`); added `docs/sandbox.md` with sources and dates. Verified `docker build`, `id -u` (`1000`), `pytest --version` (`pytest 8.3.5` with `--network none`), and all offline gates (`372 passed, 4 skipped`, ruff, format, mypy).
- **candidate-practice-tasks** (2026-12-31): Added 14 candidate practice tasks under `tasks/<name>/` (M1: `roman-numerals`, `run-length-encoding`, `balanced-brackets`, `word-frequency`, `merge-intervals`; M2: `lru-cache`, `matrix-spiral`, `semver-compare`, `csv-line-parser`, `bank-ledger`; M3: `expression-evaluator`, `text-justify`, `business-days`, `toposort-with-cycles`), 14 static reference solutions under `tests/task_solutions/<name>/<module>.py`, and `tests/test_tasks.py` (load, reference-solution placement, and size checks without importing task/solution code). Fixed `B905` in `semver.py`. All offline gates green (372 passed, 4 skipped, ruff, format, mypy).
- **hostile-path-tests** (2026-12-31): Extended `tests/test_workspace.py` with snapshot-verified hostile-path tables, real outside absolute path, case tricks, shadowing writes, outside-pointing Windows junctions (via `_winapi.CreateJunction`, cleaned up without following), file symlink to outside (skips cleanly with reason when OS refuses), and no-host-path (`str(exc)`) checks. No guard changes needed. All gates green (323 passed, 4 skipped, ruff, format, mypy).
- **path-guard-and-file-operations** (2026-12-31): Extended `src/coding_agent/workspace.py` with `Workspace._guard_path()` (string, reserved-name, resolve/containment, and symlink/junction checks), `list_files()`, `read_text()`, and `write_text()` (exact-match policy, `r+b`+truncate, UTF-8 without newline translation, NUL rejection, bounded reads/truncation, and chained `OSError` causes), plus comprehensive tests in `tests/test_workspace.py`. All gates green (288 passed, 3 skipped, ruff, format, mypy).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
