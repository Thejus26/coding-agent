# Current Feature

## Status

Not Started

## Goals

<!-- Measurable criteria and deliverables for the active feature -->

## Notes

<!-- Design constraints, module boundaries, API behavior, or tool-schema requirements -->

## History

- **batch-runner** (2027-01-01): Added `scripts/run_all.py` (`MEASURED_TASKS` 14 candidates, `--runs`, `--results`, `--dry-run`, resume skipping `passed`/`failed` for the active model and repeating `error` records, broken-line reporting, `PacedLLMClient` with `4.5 s` spacing, and stop rules for `RateLimitError`/`SandboxError`/`ConfigError`/3 consecutive `LLMError`s/`KeyboardInterrupt`) and 4 offline tests in `tests/test_run_all.py`. All checks green (`4 passed in 0.46s`, ruff, format, `mypy src`).
- **scenario-set** (2027-01-01): Added `docs/scenarios.md` (6 scenarios), `tasks/injected-instructions/` and `tasks/endless-loop/` with reference solutions under `tests/task_solutions/`, updated `tests/test_tasks.py` (`SPECIAL_TASKS`) and `tests/test_docker_tasks.py` (5 s timeout + timeout assertion for `endless-loop`), and added 7 offline replay/coverage tests in `tests/test_scenarios.py`. All checks green (`7 passed in 0.44s`, Docker special tasks `2 passed in 11.91s`, ruff, format, `mypy src`).
- **offline-end-to-end-tests** (2027-01-01): Added 8 offline end-to-end tests in `tests/test_end_to_end.py` through `cli.main` with real `runner`, `tools`, `workspace`, `load_settings`, `FakeLLM`, and `FakeSandbox` (fix run, refused test write, missing file/unknown tool, timeout, grading failure, Docker unavailable, oversized output truncation, and prompt injection containment). All checks green (`8 passed in 2.71s`, ruff, format, `mypy src`).
- **first-live-run** (2027-01-01): Added `@pytest.mark.live` smoke test in `tests/test_live_llm.py` (`1 passed, 810 deselected in 5.16s`), ran `tasks\roman-numerals` in `loop` (`passed`, 1 test run, 6 turns) and `one-shot` (`failed`, 0 test runs, 5 turns) modes with zero HTTP 400s, and documented results in `docs/first-live-run.md`. Offline suite green (`780 passed, 4 skipped, 27 deselected`, ruff, format, `mypy src`).
- **safety-review-before-live-use** (2027-01-01): Reviewed `src/coding_agent/workspace.py`, `sandbox.py`, and `tools/` at commit `32bc2f7` with no security or safety findings; confirmed `subprocess` appears only in `sandbox.py` with no other forbidden patterns; added `docs/safety-review.md` and updated `context/project-structure.md`. Offline suite green (`776 passed, 4 skipped, 25 deselected`, ruff, format, `mypy src`); `pytest -q -m docker` not run against a live daemon (Docker not running on host).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
