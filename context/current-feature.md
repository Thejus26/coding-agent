# Current Feature

## Status

Not Started

## Goals

<!-- Paste goals from context/specs/ or describe the next feature with /feature load -->

## Notes

<!-- Design constraints, module boundaries, API behavior, or tool-schema requirements -->

## History

- **loop-guards-and-error-handling** (2026-12-31): Added 20 offline unit tests in `tests/test_agent_guards.py` covering tool exceptions, unknown tools, invalid/non-object arguments, refused test-file writes with retry, single execution per failing call, `MaxIterationsError` at 15 turns with valid history, final answer on turn 15, multiple requests in one turn, `APIError`/`LLMTimeoutError` propagation, fatal `CodingAgentError` subclasses escaping unchanged, uncaught `KeyboardInterrupt`, and mid-turn `SandboxError` without half-turn recording. `src/coding_agent/agent.py` needed no changes. All checks green (`20 passed in 0.38s`, ruff, format, `mypy src`).
- **agent-loop-core** (2026-12-31): Added `src/coding_agent/agent.py` (`Agent` with constructor/run `ValueError` checks, single bounded tool-calling loop, `ToolError` converted to `Error: <message>`, `LLMError`/`SandboxError` escaping cleanly with no half turns, `MaxIterationsError` when the last allowed reply requests tools, token sum tracking, and deep-copied `history`) and 15 offline unit tests in `tests/test_agent.py` and `tests/test_agent_history.py`. All checks green (`15 passed`, ruff, format, `mypy --strict src/coding_agent/agent.py`).
- **llm-client** (2026-12-31): Added `docs/llm-provider.md` (adapted from project 05 with unverified items marked), `httpx==0.29.0` in `requirements.txt`, `src/coding_agent/llm.py` (`LLMClient`, `build_llm_client`, `quiet_http_client_loggers`, strict parsing, bounded body reads, thought signature replay, capped `Retry-After` retries, token usage parsing for `prompt_tokens`/`completion_tokens`, and no chained `httpx` errors or secret logging), and 17 offline unit tests in `tests/test_llm.py`. All checks green (`17 passed in 0.19s`, ruff, format, `mypy src`).
- **default-registry** (2026-12-31): Added frozen dataclass `ToolLimits` (`max_file_chars`, `max_observation_chars`, `max_test_runs`) and `build_default_registry(workspace, sandbox, mode, limits, *, counter=None) -> ToolRegistry` in `src/coding_agent/tools/__init__.py` (registering `list_files`, `read_file`, `write_file`, and in `loop` mode `run_tests` in order; `ValueError` on unknown mode), added `max_chars: int = MAX_FILE_CHARS` keyword parameter to `read_file_tool` and `write_file_tool`, updated `context/project-structure.md`, and added 7 offline unit tests in `tests/test_default_registry.py`. All checks green (`80 passed in 1.78s`, ruff, format, `mypy src`).
- **run-tests-tool** (2026-12-31): Added `RunCounter` and `run_tests_tool(sandbox, workspace_root, counter, *, max_runs, max_chars) -> ToolFunction` with strict empty-object schema, budget refusal with `No test runs left.`, counter increment before calling the sandbox so `SandboxError` counts and passes through, `clean_text` + `truncate_middle` bounded to `max_chars` including the summary header, empty output returning header only, and safe info logging without test output) and 9 offline unit tests in `tests/test_run_tests.py` using `FakeSandbox`. All checks green (`9 passed in 0.36s`, ruff, format, `mypy src`).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
