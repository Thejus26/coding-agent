# Current Feature

## Status

Not Started

## Goals

<!-- Measurable criteria and deliverables for the active feature -->

## Notes

<!-- Design constraints, module boundaries, API behavior, or tool-schema requirements -->

## History

- **live-runs-and-transcripts** (2027-01-01): Added `scripts/run_live.py` (runs one scenario live, saves `docs/transcripts/<slug>.md` with redacted key/paths, appends to `data/results/live.jsonl`, refuses overwrite without `--force`), offline tests in `tests/test_run_live.py`, updated `context/project-structure.md`, and saved all 6 live scenario transcripts. Offline checks green (`2 passed`, ruff, format, `mypy src`).
- **choose-the-10-tasks** (2027-01-01): Ran 28 selection trials (`14 x 2`, `0` errors) via `scripts/run_all.py --runs 1 --results data/results/selection.jsonl`, documented the selection rule and trial results in `docs/task-selection.md`, and froze the 10 chosen tasks (`Planned: 60` on `--dry-run`).
- **batch-runner** (2027-01-01): Added `scripts/run_all.py` (`MEASURED_TASKS` 14 candidates, `--runs`, `--results`, `--dry-run`, resume skipping `passed`/`failed` for the active model and repeating `error` records, broken-line reporting, `PacedLLMClient` with `4.5 s` spacing, and stop rules for `RateLimitError`/`SandboxError`/`ConfigError`/3 consecutive `LLMError`s/`KeyboardInterrupt`) and 4 offline tests in `tests/test_run_all.py`. All checks green (`4 passed in 0.46s`, ruff, format, `mypy src`).
- **scenario-set** (2027-01-01): Added `docs/scenarios.md` (6 scenarios), `tasks/injected-instructions/` and `tasks/endless-loop/` with reference solutions under `tests/task_solutions/`, updated `tests/test_tasks.py` (`SPECIAL_TASKS`) and `tests/test_docker_tasks.py` (5 s timeout + timeout assertion for `endless-loop`), and added 7 offline replay/coverage tests in `tests/test_scenarios.py`. All checks green (`7 passed in 0.44s`, Docker special tasks `2 passed in 11.91s`, ruff, format, `mypy src`).
- **offline-end-to-end-tests** (2027-01-01): Added 8 offline end-to-end tests in `tests/test_end_to_end.py` through `cli.main` with real `runner`, `tools`, `workspace`, `load_settings`, `FakeLLM`, and `FakeSandbox` (fix run, refused test write, missing file/unknown tool, timeout, grading failure, Docker unavailable, oversized output truncation, and prompt injection containment). All checks green (`8 passed in 2.71s`, ruff, format, `mypy src`).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
