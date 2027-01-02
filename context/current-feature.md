# Current Feature: release-and-close-out

## Status

In Progress

## Goals

Spec: `context/specs/42-release-and-close-out.md` (roadmap Task 8.4). Branch `docs/release-and-close-out`, estimate 3 h.

1. **Commit the finished work on the branch** (M1). Stage paths one by one, no AI attribution in messages (spec requirement 1).
2. **Fresh-clone check** (M2): clone the branch into a new temporary folder, create a new `.venv`, follow `context/code-build.md`, rebuild the sandbox image from the clone's `docker/Dockerfile`, then pass `pytest -q`, `ruff check .`, `ruff format --check .`, `mypy src` and `pytest -q -m docker`. The clone takes no file from the original folder. If a file is missing, add it and repeat.
3. **Tracked-file check** (M3): `git ls-files .` shows no `.env`, `.venv/`, `data/` contents or caches; `.env.example` is tracked and holds placeholders only.
4. **Trackers** (M4): mark project 06 done in `context/current-feature.md`, `context/feature-history.md` and the series `../README.md`.
5. **Merge once** into the main branch. Delete branches only after the user says so.

## Notes

- **No code changes**: no new test module, signatures, tool schema or new errors. The gates on the clone are the check.
- **Out of scope**: CI, packaging, new features, pushing to a remote unless the user asks.
- **Permissions**: every commit and the merge need the user's approval. Without it, nothing is committed or merged. Nothing is deleted without confirmation.
- **Secret in history**: stop, tell the user, replace the key. Do not rewrite history without permission.
- **Spec assumptions that do not match the repository** (checked 2027-01-02):
  - The project folder is its own repository, not part of a series-rooted one. Its branch is `main` (not `master`), with remote `origin` on GitHub. So the merge target is `main`, and the tracked-file check is `git ls-files .`; `git ls-files 06-coding-agent` would print nothing here and pass without checking anything.
  - The series folder is a second repository (branch `master`, no remote). `../README.md` lives there, so its update is a separate commit in that repository, not part of the branch or the merge.
  - The series repository already has uncommitted changes, including `06-coding-agent/README.md` and `context/project-overview.md`. Stage only `README.md` there.

## History

- **release-and-close-out** (2027-01-02): Checked tracked files (`git ls-files .`), verified a fresh clone in `%TEMP%\coding-agent-release-check` (`841 passed`, `4 skipped`, ruff, format, `mypy src`, `28 passed` Docker tests with the image rebuilt from the clone), and marked project 06 done. Spec: `context/specs/42-release-and-close-out.md`.
- **results** (2027-01-02): Copied `data/results/experiment.jsonl` to `docs/experiment-runs.jsonl` (verified no key/host path) and updated `docs/results.md` with `Experiment setup`, `Results per task`, `Totals per mode` (`loop` 29/30 = 96.7%, `one-shot` 22/30 = 73.3%), `Suspicious results`, `Conclusion`, and `Limits`.
- **run-the-experiment** (2027-01-02): Completed all 60 measured runs (`10` tasks × `2` modes × `3` runs) in `data/results/experiment.jsonl` (`63` total records: `51` `passed`, `9` `failed`, `3` `error` kept for spec 40), verified `Done: 0, Remaining: 0, Errors: 0`, and recorded setup and review notes in `docs/results.md`.
- **live-runs-and-transcripts** (2027-01-01): Added `scripts/run_live.py` (runs one scenario live, saves `docs/transcripts/<slug>.md` with redacted key/paths, appends to `data/results/live.jsonl`, refuses overwrite without `--force`), offline tests in `tests/test_run_live.py`, updated `context/project-structure.md`, and saved all 6 live scenario transcripts. Offline checks green (`2 passed`, ruff, format, `mypy src`).
- **choose-the-10-tasks** (2027-01-01): Ran 28 selection trials (`14 x 2`, `0` errors) via `scripts/run_all.py --runs 1 --results data/results/selection.jsonl`, documented the selection rule and trial results in `docs/task-selection.md`, and froze the 10 chosen tasks (`Planned: 60` on `--dry-run`).
- **batch-runner** (2027-01-01): Added `scripts/run_all.py` (`MEASURED_TASKS` 14 candidates, `--runs`, `--results`, `--dry-run`, resume skipping `passed`/`failed` for the active model and repeating `error` records, broken-line reporting, `PacedLLMClient` with `4.5 s` spacing, and stop rules for `RateLimitError`/`SandboxError`/`ConfigError`/3 consecutive `LLMError`s/`KeyboardInterrupt`) and 4 offline tests in `tests/test_run_all.py`. All checks green (`4 passed in 0.46s`, ruff, format, `mypy src`).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
