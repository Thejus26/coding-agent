# Current Feature: task-loader

## Status

In Progress

## Goals

Source: `context/specs/04-task-loader.md` (roadmap 2.1.1 to 2.1.4). Branch: `feature/task-loader`. Estimate: 5.5 h.

Build `task.py`, which reads a task folder into a `Task` and refuses anything incomplete or unsafe before the model is called.

### Deliverables

- `src/coding_agent/task.py`: `Task` and `load_task`.
- `tests/test_task.py`.

### Key signatures

```python
@dataclass(frozen=True)
class Task:
    name: str                        # folder name
    root: Path                       # task folder path
    description: str                 # text of task.md
    expected_tests: int              # positive integer from task.json
    solution_files: tuple[str, ...]  # "solution/<name>.py", sorted
    test_files: tuple[str, ...]      # "tests/test_<name>.py", sorted

def load_task(path: Path, *, max_file_chars: int) -> Task: ...
```

Existing: `errors.TaskError(CodingAgentError)`, `config.MAX_FILE_CHARS = 8000`, fixture `sample_task_dir` in `tests/conftest.py` (path has a space; `expected_tests` 2; extra `name` key in `task.json`).

### Behaviour

- [ ] Loads `task.md`, `task.json`, `solution/*.py`, `tests/test_*.py`, no subfolders. Never imports or runs them.
- [ ] File names are relative, `/`-separated and sorted.
- [ ] `TaskError` when the folder (or the path is a file), `task.md`, `task.json`, `solution/` or `tests/` is missing, or there is no `*.py` / `test_*.py` file.
- [ ] `TaskError` when `task.json` is not a JSON object or `expected_tests` is not a positive integer (`true` is rejected). Other keys ignored.
- [ ] `TaskError` when a task file is over `max_file_chars` characters, not UTF-8, or contains NUL. Reads no more than the limit needs.
- [ ] A UTF-8 byte order mark is accepted and removed.
- [ ] `TaskError` when the task folder or anything inside it is a symlink or junction (junctions via the reparse-point file attribute; Python 3.10 has no `Path.is_junction`).
- [ ] `TaskError` for a starter file named like a test tool (`pytest.py`, `conftest.py`, `_pytest.py`).
- [ ] Stray files such as `__pycache__`, and `conftest.py` / `__init__.py` in `tests/`, are ignored and not listed.

### Errors

`TaskError` only. It goes to the user (the run is refused); the model is never called. Messages are fixed wording plus a task-relative path. An `OSError` becomes `TaskError` without its text. No absolute host path or file contents in any message.

### Test scenarios (`tests/test_task.py`)

- [ ] The sample task loads with the right description, file lists and `expected_tests`.
- [ ] Each missing part; path is a file; empty `solution/` and `tests/`.
- [ ] Bad JSON, non-object JSON, and `expected_tests` of `0`, `-1`, `"3"`, `2.5`, `true`.
- [ ] Oversized, binary and NUL content (the oversized `task.md` message names `task.md` only); BOM accepted.
- [ ] A link (junction on Windows); a shadowing file name; ignored stray files.
- [ ] No absolute path in any message.

## Notes

- `task.py` imports only the standard library, `models` and `errors`. The limit is passed in as `max_file_chars` because `config.py` may not be imported (contradiction flagged in the spec).
- Assumption: task files use the same limit as model writes.
- `Task` lives in `task.py`, not `models.py`.
- Out of scope: copying the task (spec 05), guarding model paths (spec 06), running task code (Sprint 3), choosing the final 10 tasks.
- A wrong but positive `expected_tests` is not detectable here (spec 08 / roadmap 3.6).
- Gates: pytest, ruff check, ruff format check, `mypy src` (strict), all through `.venv`.
- Milestones: M1 load a valid task, M2 missing and invalid parts, M3 size, text and link refusals, M4 tests.
- No graphify graph exists yet.

## History

- **shared-types-and-test-harness** (2026-12-31): Added `src/coding_agent/models.py` (frozen dataclasses, stdlib only), `tests/test_models.py`, `tests/fakes.py` (`FakeLLM`, response builders, `FakeSandbox`, ready-made `TestResult`s, `assert_history_valid`), `tests/conftest.py` (`sample_task_dir` fixture and `snapshot_dir` helper), and `tests/test_fakes.py`. All gates green (102 passed, ruff, mypy).
- **errors-and-configuration** (2026-12-31): Added `src/coding_agent/errors.py` (exception tree with `MaxIterationsError.iterations` and no package imports), `src/coding_agent/config.py` (named constants, frozen `Settings`, `load_settings()` with `dotenv_values(..., interpolate=False)`, `utf-8-sig`, strict validation, non-leaking `ConfigError`), `tests/test_errors.py`, `tests/test_config.py`, and recorded the `LLM_BASE_URL` host-typo limit in `README.md`. All gates green (47 passed, ruff, mypy).
- **environment-and-tooling** (2026-12-31): Created `.venv` (Python 3.10.7), pinned `requirements.txt` (`python-dotenv==1.2.5`) and `requirements-dev.txt` (`pytest==9.2.0`, `ruff==0.17.8`, `mypy==2.5.0`), added `pyproject.toml`, `src/coding_agent/__init__.py`, `.env.example`, `tests/test_package.py`, local `data/` folder; all four gates green and `guard-python-env.py` verified by hand.

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
