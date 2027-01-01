# Current Feature

## Status

Not Started

## Goals

<!-- Measurable criteria and deliverables for the active feature -->

## Notes

<!-- Design constraints, module boundaries, API behavior, or tool-schema requirements -->

## History

- **offline-end-to-end-tests** (2027-01-01): Added 8 offline end-to-end tests in `tests/test_end_to_end.py` through `cli.main` with real `runner`, `tools`, `workspace`, `load_settings`, `FakeLLM`, and `FakeSandbox` (fix run, refused test write, missing file/unknown tool, timeout, grading failure, Docker unavailable, oversized output truncation, and prompt injection containment). All checks green (`8 passed in 2.71s`, ruff, format, `mypy src`).
- **first-live-run** (2027-01-01): Added `@pytest.mark.live` smoke test in `tests/test_live_llm.py` (`1 passed, 810 deselected in 5.16s`), ran `tasks\roman-numerals` in `loop` (`passed`, 1 test run, 6 turns) and `one-shot` (`failed`, 0 test runs, 5 turns) modes with zero HTTP 400s, and documented results in `docs/first-live-run.md`. Offline suite green (`780 passed, 4 skipped, 27 deselected`, ruff, format, `mypy src`).
- **safety-review-before-live-use** (2027-01-01): Reviewed `src/coding_agent/workspace.py`, `sandbox.py`, and `tools/` at commit `32bc2f7` with no security or safety findings; confirmed `subprocess` appears only in `sandbox.py` with no other forbidden patterns; added `docs/safety-review.md` and updated `context/project-structure.md`. Offline suite green (`776 passed, 4 skipped, 25 deselected`, ruff, format, `mypy src`); `pytest -q -m docker` not run against a live daemon (Docker not running on host).
- **cli** (2027-01-01): Added `src/coding_agent/cli.py` (`main(argv)` with `--mode`, `-v`/`-vv`, `--results`, quiet `argparse` usage errors, `coding_agent` stderr logging, relative workspace display, and exit codes `0`/`1`/`2`/`3`/`4`/`5`/`6`/`130`), `src/coding_agent/__main__.py`, 16 offline tests in `tests/test_cli.py`, and `--results` docs in `context/code-build.md`. All checks green (`16 passed in 0.62s`, ruff, format, `mypy src`).
- **run-records** (2026-12-31): Added `append_record(result, path, *, model)` in `src/coding_agent/runner.py` (stdlib only, explicit 12-field UTF-8 JSONL, UTC ISO 8601 `timestamp`, `null` for missing token counts, parent dir creation, `ConfigError` with fixed message on `OSError`), updated the field list in `context/coding-standards.md`, `.agents/rules/python-standards.md`, and `.claude/rules/python-standards.md`, and added 6 offline tests in `tests/test_runner.py`. All checks green (`28 passed`, ruff, format, `mypy src`).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
