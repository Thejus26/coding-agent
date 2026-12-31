# Current Feature: workspace-copy

## Status

In Progress

## Goals

Spec: `context/specs/05-workspace-copy.md` (roadmap Sprint 2, Task 2.2). Branch: `feature/workspace-copy`. Estimate: 3.5 h.

Every run gets a fresh copy of the task under `<workspaces_root>/<run-id>/`; the original is only ever read.

### Deliverables

1. `src/coding_agent/workspace.py`: frozen `Workspace` dataclass and `create_workspace()`.
2. `tests/test_workspace.py`.
3. `README.md`: a note that old workspaces pile up under `data/` and are cleared by hand.

### Key Signatures

```python
@dataclass(frozen=True)
class Workspace:
    root: Path              # resolved run folder
    run_id: str
    files: frozenset[str]   # the copied relative paths

def create_workspace(
    source: Path,
    files: Sequence[str],
    workspaces_root: Path,
    *,
    run_id: str | None = None,
) -> Workspace: ...
```

The caller (later the runner) passes `task.md`, `task.json`, `task.solution_files` and `task.test_files` (`/`-separated paths from `load_task`).

### Behaviour

- Copy exactly the listed files, as bytes. Stray files (`__pycache__`, `conftest.py`, notes) stay behind.
- Missing `run_id`: UTC timestamp plus random suffix. Given `run_id`: a plain folder name only.
- Every listed path is relative, stays inside both folders and is not a link. All paths are checked before anything is created.
- `workspaces_root` is created if missing; a root inside the source folder is refused. No hard-coded `data/` path.
- An existing run folder is never reused or overwritten. A partly made one is left in place.
- The module never deletes or renames, and opens the source for reading only.

### Errors

`TaskError` only, for a bad `run_id`, a bad or linked listed path, a root inside the source, an existing run folder and any copy failure (disk full, permission denied). Messages carry no absolute host path and no `OSError` text, including as cause or context. It reaches the user through the runner or CLI, not the model.

### Test Scenarios (all inside `tmp_path`, using the `sample_task_dir` fixture and `snapshot_dir`)

- The copy holds exactly the listed files, byte for byte (CRLF and BOM kept); stray files are absent.
- Generated run IDs differ between two calls; a missing `workspaces_root` is created.
- A second call with the same `run_id` raises `TaskError` and leaves the folder unchanged.
- Escaping (`..`), absolute, missing and linked listed paths raise `TaskError` and nothing is copied.
- An invalid `run_id` and a `workspaces_root` inside the source are refused.
- Writing to the copy leaves the original's hashes unchanged.
- A forced copy failure raises `TaskError` with no host path.
- Paths containing spaces work.

No fake LLM is needed: this feature makes no model calls. No tool schema: it adds no tool.

## Notes

- `workspace.py` imports only the standard library and `coding_agent.errors` (`project-structure.md` section 3), so it takes a file list, not a `Task`.
- Out of scope: list, read and write inside the workspace (spec 06), task loading (spec 04), deleting old workspaces.
- Python 3.10 has no `Path.is_junction`; detect links with `lstat` and the reparse-point attribute, as `_is_link` in `task.py` does. That helper is private and cannot be imported here.
- Check every path component for links, not only the file, so a linked `solution/` is refused.
- `mypy --strict` must pass. No new dependencies. No config values, timeouts or limits.
- Assumptions from the spec: `TaskError` covers copy failures; `task.json` is copied and spec 06 hides it from the model.

## History

- **task-loader** (2026-12-31): Added `src/coding_agent/task.py` (frozen `Task` dataclass and `load_task(path, *, max_file_chars=...)` with symlink/junction checks, required file/dir validation, bounded `utf-8-sig` reads, NUL rejection, strict `expected_tests` parsing, shadowing starter-file rejection, stray-file ignoring, and non-leaking `TaskError` messages) and `tests/test_task.py` (26 tests). All gates green (161 passed, 1 skipped, ruff, format, mypy).
- **shared-types-and-test-harness** (2026-12-31): Added `src/coding_agent/models.py` (frozen dataclasses, stdlib only), `tests/test_models.py`, `tests/fakes.py` (`FakeLLM`, response builders, `FakeSandbox`, ready-made `TestResult`s, `assert_history_valid`), `tests/conftest.py` (`sample_task_dir` fixture and `snapshot_dir` helper), and `tests/test_fakes.py`. All gates green (102 passed, ruff, mypy).
- **errors-and-configuration** (2026-12-31): Added `src/coding_agent/errors.py` (exception tree with `MaxIterationsError.iterations` and no package imports), `src/coding_agent/config.py` (named constants, frozen `Settings`, `load_settings()` with `dotenv_values(..., interpolate=False)`, `utf-8-sig`, strict validation, non-leaking `ConfigError`), `tests/test_errors.py`, `tests/test_config.py`, and recorded the `LLM_BASE_URL` host-typo limit in `README.md`. All gates green (47 passed, ruff, mypy).
- **environment-and-tooling** (2026-12-31): Created `.venv` (Python 3.10.7), pinned `requirements.txt` (`python-dotenv==1.2.5`) and `requirements-dev.txt` (`pytest==9.2.0`, `ruff==0.17.8`, `mypy==2.5.0`), added `pyproject.toml`, `src/coding_agent/__init__.py`, `.env.example`, `tests/test_package.py`, local `data/` folder; all four gates green and `guard-python-env.py` verified by hand.

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
