# Current Feature: bounded-observations

## Status

In Progress

## Goals

Spec: `context/specs/25-bounded-observations.md` (roadmap Sprint 5, task 5.4). Branch `feature/bounded-observations`, estimate 2.5 h.
A last safety net in `agent.py`: no tool result enters the history longer than the observation limit.

### Deliverables

1. `src/coding_agent/agent.py` (5.4.1): cap every tool result, including `Error: ...` results, before it goes into the `tool` message.
   - A result over `max_observation_chars` is cut to its head and ends with `... [truncated, N more characters]`. The marker counts inside the limit and `N` is the number of original characters dropped.
   - A result at or under the limit is unchanged.
   - Each cut logs one `WARNING` with the tool name and the number of characters dropped, never the result text.
   - Several results in one turn are capped separately.
2. `tests/test_agent_observations.py` (5.4.2): offline tests with a fake LLM.

### Key signatures (existing)

- `Agent.__init__(llm, registry, *, system_prompt: str, max_iterations: int, max_observation_chars: int)`
- `Agent.run(task_text: str) -> str`: the result is set at `registry.execute(...)` or `f"Error: {exc}"`, then appended as `Message(role="tool", content=result, tool_call_id=req.id)`. The cap goes between the two.
- Already in `agent.py` and unused so far: `TRUNCATION_TEMPLATE`, `MIN_OBSERVATION_CHARS`, and the constructor `ValueError` for a smaller limit (so the "limit too small" edge case is done and tested in `test_agent.py`).
- Method to copy (not import): `truncate_head(text: str, max_chars: int) -> str` in `tools/_text.py`.
- `config.MAX_OBSERVATION_CHARS = 8000`.

### Errors

No new `CodingAgentError` subclasses. A `ToolError` still becomes `Error: <message>`, now capped as well.

### Tool schema

Not applicable: no tool is added or changed.

### Test scenarios

- Result under the limit: unchanged, no warning.
- Result exactly at the limit (8000): unchanged, no warning.
- Result one over the limit: length is 8000, ends with the marker, `N` matches the characters dropped.
- Huge result (50,000 characters): history holds 8000 characters with the marker.
- Long `ToolError` message: the `Error: ...` result is capped.
- Output already capped by `run_tests` (via `FakeSandbox`) and by `read_file`: passes unchanged, last line still there.
- History and the next LLM call both hold the cut text.
- Two large results in one turn: each capped separately.
- Warning names the tool and the dropped count, and holds no result text.

## Notes

- **Boundaries**: change `agent.py` only. It must not import `tools._text`. Standard library only.
- **Limit**: the cap counts characters, not tokens. The total over one turn can exceed 8000.
- **Head only, on purpose**: standards section 6 asks for head and tail for test output. `run_tests` does that cut first, so test output never reaches this net.
- **Logging**: tool names come from the model, so pass them through `safe_log_text`.
- **Out of scope**: head-and-tail cutting (spec 20), file and container output limits (specs 06 and 11), summarizing, token counting.
- **Checks**: `pytest -q`, `ruff check .`, `ruff format --check .`, `mypy src` (strict), all through `.venv`.

## History

- **loop-guards-and-error-handling** (2026-12-31): Added 20 offline unit tests in `tests/test_agent_guards.py` covering tool exceptions, unknown tools, invalid/non-object arguments, refused test-file writes with retry, single execution per failing call, `MaxIterationsError` at 15 turns with valid history, final answer on turn 15, multiple requests in one turn, `APIError`/`LLMTimeoutError` propagation, fatal `CodingAgentError` subclasses escaping unchanged, uncaught `KeyboardInterrupt`, and mid-turn `SandboxError` without half-turn recording. `src/coding_agent/agent.py` needed no changes. All checks green (`20 passed in 0.38s`, ruff, format, `mypy src`).
- **agent-loop-core** (2026-12-31): Added `src/coding_agent/agent.py` (`Agent` with constructor/run `ValueError` checks, single bounded tool-calling loop, `ToolError` converted to `Error: <message>`, `LLMError`/`SandboxError` escaping cleanly with no half turns, `MaxIterationsError` when the last allowed reply requests tools, token sum tracking, and deep-copied `history`) and 15 offline unit tests in `tests/test_agent.py` and `tests/test_agent_history.py`. All checks green (`15 passed`, ruff, format, `mypy --strict src/coding_agent/agent.py`).
- **llm-client** (2026-12-31): Added `docs/llm-provider.md` (adapted from project 05 with unverified items marked), `httpx==0.29.0` in `requirements.txt`, `src/coding_agent/llm.py` (`LLMClient`, `build_llm_client`, `quiet_http_client_loggers`, strict parsing, bounded body reads, thought signature replay, capped `Retry-After` retries, token usage parsing for `prompt_tokens`/`completion_tokens`, and no chained `httpx` errors or secret logging), and 17 offline unit tests in `tests/test_llm.py`. All checks green (`17 passed in 0.19s`, ruff, format, `mypy src`).
- **default-registry** (2026-12-31): Added frozen dataclass `ToolLimits` (`max_file_chars`, `max_observation_chars`, `max_test_runs`) and `build_default_registry(workspace, sandbox, mode, limits, *, counter=None) -> ToolRegistry` in `src/coding_agent/tools/__init__.py` (registering `list_files`, `read_file`, `write_file`, and in `loop` mode `run_tests` in order; `ValueError` on unknown mode), added `max_chars: int = MAX_FILE_CHARS` keyword parameter to `read_file_tool` and `write_file_tool`, updated `context/project-structure.md`, and added 7 offline unit tests in `tests/test_default_registry.py`. All checks green (`80 passed in 1.78s`, ruff, format, `mypy src`).
- **run-tests-tool** (2026-12-31): Added `RunCounter` and `run_tests_tool(sandbox, workspace_root, counter, *, max_runs, max_chars) -> ToolFunction` with strict empty-object schema, budget refusal with `No test runs left.`, counter increment before calling the sandbox so `SandboxError` counts and passes through, `clean_text` + `truncate_middle` bounded to `max_chars` including the summary header, empty output returning header only, and safe info logging without test output) and 9 offline unit tests in `tests/test_run_tests.py` using `FakeSandbox`. All checks green (`9 passed in 0.36s`, ruff, format, `mypy src`).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
