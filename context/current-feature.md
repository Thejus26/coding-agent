# Current Feature

## Status

Not Started

## Goals

<!-- Paste or load a feature spec here with /feature load -->

## Notes

<!-- Design constraints, module boundaries, API behavior, or tool-schema requirements -->

## History

- **shared-types-and-test-harness** (2026-12-31): Added `src/coding_agent/models.py` (frozen dataclasses, stdlib only), `tests/test_models.py`, `tests/fakes.py` (`FakeLLM`, response builders, `FakeSandbox`, ready-made `TestResult`s, `assert_history_valid`), `tests/conftest.py` (`sample_task_dir` fixture and `snapshot_dir` helper), and `tests/test_fakes.py`. All gates green (102 passed, ruff, mypy).
- **errors-and-configuration** (2026-12-31): Added `src/coding_agent/errors.py` (exception tree with `MaxIterationsError.iterations` and no package imports), `src/coding_agent/config.py` (named constants, frozen `Settings`, `load_settings()` with `dotenv_values(..., interpolate=False)`, `utf-8-sig`, strict validation, non-leaking `ConfigError`), `tests/test_errors.py`, `tests/test_config.py`, and recorded the `LLM_BASE_URL` host-typo limit in `README.md`. All gates green (47 passed, ruff, mypy).
- **environment-and-tooling** (2026-12-31): Created `.venv` (Python 3.10.7), pinned `requirements.txt` (`python-dotenv==1.2.5`) and `requirements-dev.txt` (`pytest==9.2.0`, `ruff==0.17.8`, `mypy==2.5.0`), added `pyproject.toml`, `src/coding_agent/__init__.py`, `.env.example`, `tests/test_package.py`, local `data/` folder; all four gates green and `guard-python-env.py` verified by hand.

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
