# Current Feature

## Status

Not Started

## Goals

<!-- Define measurable goals and deliverables when loading a feature -->

## Notes

<!-- Design constraints, module boundaries, API behavior, or tool-schema requirements -->

## History

- **path-guard-and-file-operations** (2026-12-31): Extended `src/coding_agent/workspace.py` with `Workspace._guard_path()` (string, reserved-name, resolve/containment, and symlink/junction checks), `list_files()`, `read_text()`, and `write_text()` (exact-match policy, `r+b`+truncate, UTF-8 without newline translation, NUL rejection, bounded reads/truncation, and chained `OSError` causes), plus comprehensive tests in `tests/test_workspace.py`. All gates green (288 passed, 3 skipped, ruff, format, mypy).
- **workspace-copy** (2026-12-31): Added `src/coding_agent/workspace.py` (frozen `Workspace` dataclass and `create_workspace(source, files, workspaces_root, *, run_id=None)` with symlink/junction component checks, path validation before creation, byte-for-byte copies, and non-leaking `TaskError` messages), `tests/test_workspace.py`, and noted in `README.md` that old workspaces pile up under `data/` and are cleared by hand. All gates green (218 passed, 2 skipped, ruff, format, mypy).
- **task-loader** (2026-12-31): Added `src/coding_agent/task.py` (frozen `Task` dataclass and `load_task(path, *, max_file_chars=...)` with symlink/junction checks, required file/dir validation, bounded `utf-8-sig` reads, NUL rejection, strict `expected_tests` parsing, shadowing starter-file rejection, stray-file ignoring, and non-leaking `TaskError` messages) and `tests/test_task.py` (26 tests). All gates green (161 passed, 1 skipped, ruff, format, mypy).
- **shared-types-and-test-harness** (2026-12-31): Added `src/coding_agent/models.py` (frozen dataclasses, stdlib only), `tests/test_models.py`, `tests/fakes.py` (`FakeLLM`, response builders, `FakeSandbox`, ready-made `TestResult`s, `assert_history_valid`), `tests/conftest.py` (`sample_task_dir` fixture and `snapshot_dir` helper), and `tests/test_fakes.py`. All gates green (102 passed, ruff, mypy).
- **errors-and-configuration** (2026-12-31): Added `src/coding_agent/errors.py` (exception tree with `MaxIterationsError.iterations` and no package imports), `src/coding_agent/config.py` (named constants, frozen `Settings`, `load_settings()` with `dotenv_values(..., interpolate=False)`, `utf-8-sig`, strict validation, non-leaking `ConfigError`), `tests/test_errors.py`, `tests/test_config.py`, and recorded the `LLM_BASE_URL` host-typo limit in `README.md`. All gates green (47 passed, ruff, mypy).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
