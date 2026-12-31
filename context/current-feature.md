# Current Feature

## Status

Not Started

## Goals

<!-- Run /feature load to populate -->

## Notes

<!-- Design constraints, module boundaries, API behavior, or tool-schema requirements -->

## History

- **system-prompt** (2026-12-31): Added `SYSTEM_PROMPT` and `build_system_prompt(mode, *, max_iterations, max_test_runs)` in `src/coding_agent/agent.py` (naming `run_tests` only in `loop` mode, raising `ValueError` for unknown modes), plus 7 offline unit tests in `tests/test_system_prompt.py`. All checks green (`7 passed in 0.35s`, ruff, format, `mypy --strict src/coding_agent/agent.py`).
- **self-correction-behavior** (2026-12-31): Added 3 offline end-to-end loop tests in `tests/test_self_correction.py` wiring real `Agent`, registry, tools, and workspace with `FakeLLM` and `FakeSandbox` (M1 write/fail/fix/pass with marker check and 2 runs, M2 out-of-runs stopping after 5 sandbox calls, M3 repeated identical and refused writes). No production code changes needed. All checks green (`3 passed in 0.82s`, ruff, format, `mypy src`).
- **structured-logging** (2026-12-31): Added structured step (`step=<turn> requested_tools=<names>`), tool-call (`tool_call name= path= duration_ms= ok= [error=<type>] result_chars=`), and error (`error=<TypeName>`) logging in `src/coding_agent/agent.py`, replacing the old `Tool error for %s: %s` warning and redacting unknown tool names and refused paths. Added 7 offline `caplog` tests in `tests/test_logging.py`. All checks green (`16 passed` for logging + observations, ruff, format, `mypy --strict src/coding_agent/agent.py`).
- **bounded-observations** (2026-12-31): Added `_truncate_observation(text, max_chars)` in `src/coding_agent/agent.py` (standard library only, using `TRUNCATION_TEMPLATE`, no import of `tools._text`) to cap every tool result including `Error: ...` messages at `max_observation_chars` before recording the `tool` message, logging one `WARNING` with `safe_log_text(req.name)` and the dropped count (never result text). Added 8 offline unit tests in `tests/test_agent_observations.py`. All checks green (`8 passed in 0.31s`, ruff, format, `mypy src`).
- **loop-guards-and-error-handling** (2026-12-31): Added 20 offline unit tests in `tests/test_agent_guards.py` covering tool exceptions, unknown tools, invalid/non-object arguments, refused test-file writes with retry, single execution per failing call, `MaxIterationsError` at 15 turns with valid history, final answer on turn 15, multiple requests in one turn, `APIError`/`LLMTimeoutError` propagation, fatal `CodingAgentError` subclasses escaping unchanged, uncaught `KeyboardInterrupt`, and mid-turn `SandboxError` without half-turn recording. `src/coding_agent/agent.py` needed no changes. All checks green (`20 passed in 0.38s`, ruff, format, `mypy src`).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
