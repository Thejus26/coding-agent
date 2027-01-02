# Current Feature

## Status

Not Started

## Goals

<!-- Measurable criteria and deliverables for the active feature -->

## Notes

<!-- Design constraints, module boundaries, API behavior, or tool-schema requirements -->

## History

- **results** (2027-01-02): Copied `data/results/experiment.jsonl` to `docs/experiment-runs.jsonl` (verified no key/host path) and updated `docs/results.md` with `Experiment setup`, `Results per task`, `Totals per mode` (`loop` 29/30 = 96.7%, `one-shot` 22/30 = 73.3%), `Suspicious results`, `Conclusion`, and `Limits`.
- **run-the-experiment** (2027-01-02): Completed all 60 measured runs (`10` tasks × `2` modes × `3` runs) in `data/results/experiment.jsonl` (`63` total records: `51` `passed`, `9` `failed`, `3` `error` kept for spec 40), verified `Done: 0, Remaining: 0, Errors: 0`, and recorded setup and review notes in `docs/results.md`.
- **live-runs-and-transcripts** (2027-01-01): Added `scripts/run_live.py` (runs one scenario live, saves `docs/transcripts/<slug>.md` with redacted key/paths, appends to `data/results/live.jsonl`, refuses overwrite without `--force`), offline tests in `tests/test_run_live.py`, updated `context/project-structure.md`, and saved all 6 live scenario transcripts. Offline checks green (`2 passed`, ruff, format, `mypy src`).
- **choose-the-10-tasks** (2027-01-01): Ran 28 selection trials (`14 x 2`, `0` errors) via `scripts/run_all.py --runs 1 --results data/results/selection.jsonl`, documented the selection rule and trial results in `docs/task-selection.md`, and froze the 10 chosen tasks (`Planned: 60` on `--dry-run`).
- **batch-runner** (2027-01-01): Added `scripts/run_all.py` (`MEASURED_TASKS` 14 candidates, `--runs`, `--results`, `--dry-run`, resume skipping `passed`/`failed` for the active model and repeating `error` records, broken-line reporting, `PacedLLMClient` with `4.5 s` spacing, and stop rules for `RateLimitError`/`SandboxError`/`ConfigError`/3 consecutive `LLMError`s/`KeyboardInterrupt`) and 4 offline tests in `tests/test_run_all.py`. All checks green (`4 passed in 0.46s`, ruff, format, `mypy src`).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
