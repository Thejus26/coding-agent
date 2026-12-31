# Current Feature: candidate-practice-tasks

## Status

In Progress

## Goals

Spec: `context/specs/08-candidate-practice-tasks.md` (roadmap task 2.5, 11.5 h). Branch: `feature/candidate-practice-tasks`.

Write 14 small Python tasks plus a reference solution for each. Trial runs (task 7.4) later pick 10.

### Deliverables

- [ ] `tasks/<name>/` for all 14, each with `task.md`, `task.json` (`{"expected_tests": N}`), one starter file in `solution/` and one `tests/test_<module>.py`.
- [ ] `tests/task_solutions/<name>/<module>.py` for all 14.
- [ ] `tests/test_tasks.py`: load, reference-solution and size checks.
- [ ] Offline gates green: pytest, ruff check, ruff format check, mypy.

| Milestone | Task | Module | Tests must check |
|---|---|---|---|
| M1 easier | `roman-numerals` | `roman` | Subtractive forms, range limits |
| M1 | `run-length-encoding` | `rle` | Empty input, runs over 9, round trip |
| M1 | `balanced-brackets` | `brackets` | Nesting, other characters |
| M1 | `word-frequency` | `words` | Case, punctuation, tie order |
| M1 | `merge-intervals` | `intervals` | Unsorted, touching, empty |
| M2 medium | `lru-cache` | `lru` | Eviction order, updates, size 0 |
| M2 | `matrix-spiral` | `spiral` | Single row or column, empty |
| M2 | `semver-compare` | `semver` | Pre-release ordering, build metadata |
| M2 | `csv-line-parser` | `csvline` | Quotes, doubled quotes, empty fields |
| M2 | `bank-ledger` | `ledger` | Overdraft refusal, all-or-nothing transfer |
| M3 harder | `expression-evaluator` | `calc` | Precedence, unary minus, brackets, bad input; `task.md` forbids `eval` |
| M3 | `text-justify` | `justify` | Space spread, last line, long words |
| M3 | `business-days` | `bizdays` | Weekends, holidays (an argument), reversed dates |
| M3 | `toposort-with-cycles` | `toposort` | Stable order, reporting a cycle |

M4: reference solutions. M5: `tests/test_tasks.py`.

### Key signatures

Existing (`src/coding_agent/task.py`, `config.py`):

```python
load_task(path: Path, *, max_file_chars: int) -> Task
# Task(name, root, description, expected_tests, solution_files, test_files)
MAX_FILE_CHARS = 8000
MAX_OBSERVATION_CHARS = 8000
```

The task functions and classes are not named by the spec (only `from roman import to_roman` as an example). Each is fixed when its `task.md` is written.

### Errors

`load_task` raises `TaskError` (safe message with a task-relative path). No new error types, no tool schema.

### Test scenarios (`tests/test_tasks.py`)

- All 14 names are present and load with `load_task(..., max_file_chars=MAX_FILE_CHARS)` (US-1).
- Each has a reference solution with the same file name as its starter, outside the task folder (US-2); nothing under `tests/task_solutions/` is named `test_*.py`.
- Every task file is at most `MAX_OBSERVATION_CHARS` characters; a failure names the file (US-3, shown with an over-limit file in `tmp_path`).
- No task or solution module is imported.

## Notes

### Content rules

- `task.md` states the signatures and every edge case the tests check. No test relies on an unstated rule. A person can solve the task from `task.md` alone.
- A starter defines the signatures and raises `NotImplementedError`, so it fails its tests.
- Tests import by module name (`solution/` will be on the sandbox import path).
- Standard library and `pytest` only: no files, network, clock, randomness or third-party packages.
- `expected_tests` is the number pytest will report, counting each parametrized case. Counted by reading until task 3.6 confirms it.
- Module names must not shadow standard ones (`csvline`, not `csv`).
- Use several cases per rule, since the model can read the tests and hard-code answers.
- No real names or data: task text is sent to Gemini.
- Each task's tests should finish in under 10 s.

### Boundaries

- **Never run or import a starter, task test or reference solution on the host.** Reference solutions written by an assistant are model-written code and run only in the sandbox (task 3.6). So correctness of the tests stays unverified in this feature.
- `pyproject.toml` already limits pytest to `tests/` and excludes `tasks/` from ruff. Never point pytest at `tasks/`. `tests/task_solutions/` is still linted by ruff (static only).
- No changes to `src/`. No new dependencies.
- Out of scope: running tasks (3.6), choosing the final 10 (7.4, the user's decision), hostile and endless-loop tasks (7.2), public benchmarks, other languages.

### Known risks

- `csv` or `graphlib` may do a whole task; trial runs show whether it is too easy.
- A wrong test or count is found only in task 3.6.

## History

- **hostile-path-tests** (2026-12-31): Extended `tests/test_workspace.py` with snapshot-verified hostile-path tables, real outside absolute path, case tricks, shadowing writes, outside-pointing Windows junctions (via `_winapi.CreateJunction`, cleaned up without following), file symlink to outside (skips cleanly with reason when OS refuses), and no-host-path (`str(exc)`) checks. No guard changes needed. All gates green (323 passed, 4 skipped, ruff, format, mypy).
- **path-guard-and-file-operations** (2026-12-31): Extended `src/coding_agent/workspace.py` with `Workspace._guard_path()` (string, reserved-name, resolve/containment, and symlink/junction checks), `list_files()`, `read_text()`, and `write_text()` (exact-match policy, `r+b`+truncate, UTF-8 without newline translation, NUL rejection, bounded reads/truncation, and chained `OSError` causes), plus comprehensive tests in `tests/test_workspace.py`. All gates green (288 passed, 3 skipped, ruff, format, mypy).
- **workspace-copy** (2026-12-31): Added `src/coding_agent/workspace.py` (frozen `Workspace` dataclass and `create_workspace(source, files, workspaces_root, *, run_id=None)` with symlink/junction component checks, path validation before creation, byte-for-byte copies, and non-leaking `TaskError` messages), `tests/test_workspace.py`, and noted in `README.md` that old workspaces pile up under `data/` and are cleared by hand. All gates green (218 passed, 2 skipped, ruff, format, mypy).
- **task-loader** (2026-12-31): Added `src/coding_agent/task.py` (frozen `Task` dataclass and `load_task(path, *, max_file_chars=...)` with symlink/junction checks, required file/dir validation, bounded `utf-8-sig` reads, NUL rejection, strict `expected_tests` parsing, shadowing starter-file rejection, stray-file ignoring, and non-leaking `TaskError` messages) and `tests/test_task.py` (26 tests). All gates green (161 passed, 1 skipped, ruff, format, mypy).
- **shared-types-and-test-harness** (2026-12-31): Added `src/coding_agent/models.py` (frozen dataclasses, stdlib only), `tests/test_models.py`, `tests/fakes.py` (`FakeLLM`, response builders, `FakeSandbox`, ready-made `TestResult`s, `assert_history_valid`), `tests/conftest.py` (`sample_task_dir` fixture and `snapshot_dir` helper), and `tests/test_fakes.py`. All gates green (102 passed, ruff, mypy).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
