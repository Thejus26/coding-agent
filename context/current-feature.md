# Current Feature: agent-loop-core

## Status

In Progress

## Goals

Spec: `context/specs/23-agent-loop-core.md` (roadmap 5.2.1 to 5.2.5). Branch: `feature/agent-loop-core`. Estimate: 7 h.

### Deliverables

1. `src/coding_agent/agent.py`: `Agent`, adapted from `05-long-term-memory-agent/src/study_buddy/agent.py`.
2. `tests/test_agent.py`: answers, dispatch, counts and argument checks.
3. `tests/test_agent_history.py`: history validity, ordering, copies and interruption.

### Key signatures

```python
class Agent:
    def __init__(self, llm: LLMClient, registry: ToolRegistry, *, system_prompt: str,
                 max_iterations: int, max_observation_chars: int) -> None: ...
    def run(self, task_text: str) -> str: ...
    @property
    def history(self) -> tuple[Message, ...]: ...   # deep copy
    @property
    def turns(self) -> int: ...                     # model replies received
    @property
    def prompt_tokens(self) -> int | None: ...      # sum of reported counts, None if none
    @property
    def completion_tokens(self) -> int | None: ...
```

Existing interfaces used:

- `LLMClient.send(messages: Sequence[Message], tools: Sequence[ToolSchema], system: str) -> LLMResponse`
- `ToolRegistry.schemas() -> list[ToolSchema]`; `ToolRegistry.execute(name: str, arguments: dict[str, Any] | str) -> str` (no `start_turn`)
- `LLMResponse(text, tool_requests, prompt_tokens, completion_tokens)`; `ToolRequest(id, name, arguments, thought_signature)`; `Message(role, content, tool_requests, tool_call_id)`
- Fakes: `FakeLLM`, `FakeSandbox`, `text_response`, `tool_call_response`, `tool_calls_response`, `assert_history_valid`

### Behaviour

- `ValueError`: blank system prompt, `max_iterations < 1`, observation limit too small for the truncation marker, blank task text, second `run` on the same agent.
- The task text is the user message. Tool output goes only in the `tool` role.
- A reply with no tool request is appended and its text returned.
- Otherwise run every request in order, then append the assistant turn (text and `tool_requests` unchanged, so thought signatures survive) and all results together, before the next model call.
- An exception that leaves the loop appends no half turn. History is never rolled back.

### Errors

- `ToolError` (includes `UnknownToolError`): becomes the result `Error: <message>`.
- `LLMError`, `SandboxError`: leave `run` unchanged.
- `MaxIterationsError(max_iterations)`: raised when the last allowed reply still asked for tools.

### Test scenarios

- Direct answer: text returned, `turns == 1`.
- One tool call; two calls in one reply (same order, matching IDs); several turns.
- List, read, write, run, answer using `build_default_registry` with `FakeSandbox` and `tmp_path`.
- Text alongside tool requests is kept; the same call repeated runs twice.
- `run_tests` in one-shot mode gives an unknown-tool result.
- `SandboxError` mid-turn (including on the second of two requests): escapes, no half turn.
- `APIError` on a later call: earlier history kept.
- Thought signature unchanged in the history and in the next `send`.
- Token sums: all reported, some reported, none reported.
- `history` changes by the caller do not affect the agent.
- Each `ValueError` case.
- `assert_history_valid` after every run.

## Notes

- `agent.py` imports only `llm`, `logtext`, `models`, `tools.registry` and `errors` from the project. `mypy --strict` passes.
- Remove project 05's memory profile, date line, history trimming and `max_history_turns`.
- Out of scope: truncation (spec 25; here only the constructor check), logging (spec 26), system prompt text, runner and grading.
- **Overlap with spec 24:** spec 23 leaves limits and error handling to spec 24, but its one-shot edge case needs `ToolError` turned into a result, and the loop must be bounded. So the `ToolError` catch and the `max_iterations` bound go in now (both exist in the project 05 code). Spec 24 then adds its guard tests.

## History

- **llm-client** (2026-12-31): Added `docs/llm-provider.md` (adapted from project 05 with unverified items marked), `httpx==0.29.0` in `requirements.txt`, `src/coding_agent/llm.py` (`LLMClient`, `build_llm_client`, `quiet_http_client_loggers`, strict parsing, bounded body reads, thought signature replay, capped `Retry-After` retries, token usage parsing for `prompt_tokens`/`completion_tokens`, and no chained `httpx` errors or secret logging), and 17 offline unit tests in `tests/test_llm.py`. All checks green (`17 passed in 0.19s`, ruff, format, `mypy src`).
- **default-registry** (2026-12-31): Added frozen dataclass `ToolLimits` (`max_file_chars`, `max_observation_chars`, `max_test_runs`) and `build_default_registry(workspace, sandbox, mode, limits, *, counter=None) -> ToolRegistry` in `src/coding_agent/tools/__init__.py` (registering `list_files`, `read_file`, `write_file`, and in `loop` mode `run_tests` in order; `ValueError` on unknown mode), added `max_chars: int = MAX_FILE_CHARS` keyword parameter to `read_file_tool` and `write_file_tool`, updated `context/project-structure.md`, and added 7 offline unit tests in `tests/test_default_registry.py`. All checks green (`80 passed in 1.78s`, ruff, format, `mypy src`).
- **run-tests-tool** (2026-12-31): Added `src/coding_agent/tools/run_tests.py` (`RunCounter` and `run_tests_tool(sandbox, workspace_root, counter, *, max_runs, max_chars) -> ToolFunction` with strict empty-object schema, budget refusal with `No test runs left.`, counter increment before calling the sandbox so `SandboxError` counts and passes through, `clean_text` + `truncate_middle` bounded to `max_chars` including the summary header, empty output returning header only, and safe info logging without test output) and 9 offline unit tests in `tests/test_run_tests.py` using `FakeSandbox`. All checks green (`9 passed in 0.36s`, ruff, format, `mypy src`).
- **write-file-tool** (2026-12-31): Added `src/coding_agent/tools/write_file.py` (`write_file_tool(workspace) -> ToolFunction` with strict `path`+`content` schema, no `maxLength` cap on `path`, NUL rejection before `workspace.write_text(path, content, max_chars=MAX_FILE_CHARS)`, verbatim writes, `Wrote N characters to <path>.` return message, no content in logs/errors) and 21 unit tests in `tests/test_write_file.py`. All checks green (`21 passed in 0.53s`, ruff, format, `mypy src`).
- **read-file-tool** (2026-12-31): Added `src/coding_agent/tools/read_file.py` (`read_file_tool(workspace) -> ToolFunction` with strict `path` schema `minLength: 1`, `maxLength: 200`, `additionalProperties: False`, delegating to `workspace.read_text(path, max_chars=MAX_FILE_CHARS)` + `clean_text`, returning `(empty file)` on empty cleaned result, and letting `ToolExecutionError` propagate untouched) and 20 unit tests in `tests/test_read_file.py`. All checks green (`20 passed in 0.41s`, ruff, format, `mypy src`).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
