# Current Feature

## Status

Not Started

## Goals

<!-- Measurable criteria and deliverables for the active feature -->

## Notes

<!-- Design constraints, module boundaries, API behavior, or tool-schema requirements -->

## History

- **safety-review-before-live-use** (2027-01-01): Reviewed `src/coding_agent/workspace.py`, `sandbox.py`, and `tools/` at commit `32bc2f7` with no security or safety findings; confirmed `subprocess` appears only in `sandbox.py` with no other forbidden patterns; added `docs/safety-review.md` and updated `context/project-structure.md`. Offline suite green (`776 passed, 4 skipped, 25 deselected`, ruff, format, `mypy src`); `pytest -q -m docker` not run against a live daemon (Docker not running on host).
- **cli** (2027-01-01): Added `src/coding_agent/cli.py` (`main(argv)` with `--mode`, `-v`/`-vv`, `--results`, quiet `argparse` usage errors, `coding_agent` stderr logging, relative workspace display, and exit codes `0`/`1`/`2`/`3`/`4`/`5`/`6`/`130`), `src/coding_agent/__main__.py`, 16 offline tests in `tests/test_cli.py`, and `--results` docs in `context/code-build.md`. All checks green (`16 passed in 0.62s`, ruff, format, `mypy src`).
- **run-records** (2026-12-31): Added `append_record(result, path, *, model)` in `src/coding_agent/runner.py` (stdlib only, explicit 12-field UTF-8 JSONL, UTC ISO 8601 `timestamp`, `null` for missing token counts, parent dir creation, `ConfigError` with fixed message on `OSError`), updated the field list in `context/coding-standards.md`, `.agents/rules/python-standards.md`, and `.claude/rules/python-standards.md`, and added 6 offline tests in `tests/test_runner.py`. All checks green (`28 passed`, ruff, format, `mypy src`).
- **runner-and-grading** (2026-12-31): Added `RunLimits`, `RunResult`, and `run_task` in `src/coding_agent/runner.py` (loads task, copies only `task.md`, `solution_files`, and `test_files`, wires `Agent` and `RunCounter`, grades directly with `sandbox.run_tests`, records and re-raises `LLMError`/`SandboxError`), updated `context/project-structure.md` section 3 to allow `runner.py` to import `llm` (`LLMClient`), and added 13 offline tests in `tests/test_runner.py`. All checks green (`13 passed`, ruff, format, `mypy --strict src/coding_agent/runner.py`).
- **system-prompt** (2026-12-31): Added `SYSTEM_PROMPT` and `build_system_prompt(mode, *, max_iterations, max_test_runs)` in `src/coding_agent/agent.py` (naming `run_tests` only in `loop` mode, raising `ValueError` for unknown modes), plus 7 offline unit tests in `tests/test_system_prompt.py`. All checks green (`7 passed in 0.35s`, ruff, format, `mypy --strict src/coding_agent/agent.py`).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
