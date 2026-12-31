# Current Feature: list-files-tool

## Status

In Progress

## Goals

Spec: `context/specs/17-list-files-tool.md` (roadmap Sprint 4, Task 4.3). Branch: `feature/list-files-tool`. Estimate: 2.5 h.

### Deliverables

1. `src/coding_agent/tools/list_files.py`: the `list_files` tool (schema and handler).
2. `tests/test_list_files.py`.

### Key signatures

- Existing: `Workspace.list_files(self) -> list[tuple[str, int]]` (sorted, `task.json` excluded; raises `ToolExecutionError("could not list files")` when a file cannot be stat'ed).
- Existing: `ToolFunction(schema: ToolSchema, handler: Callable[..., str])`; `ToolRegistry.register(tool)` / `execute(name, arguments) -> str`.
- Existing: `safe_log_text(text: str) -> str` (`coding_agent.logtext`, caps at `MAX_LOG_CHARS = 200`).
- New (proposed name, the spec gives none): `list_files_tool(workspace: Workspace) -> ToolFunction`.

### Behaviour

- One line per file, `<path> (<size> bytes)`, in the workspace's sorted order; each path goes through `safe_log_text`.
- An empty listing returns `No files.` as a normal result.
- The tool only reads and calls no `Path` or `os` function itself.

### Errors

- `ToolExecutionError("the workspace could not be listed")` for an `OSError` or missing workspace, with no host path. The tool must also catch the workspace's own `ToolExecutionError` to give this message.
- `InvalidArgumentsError` for any argument, raised by the registry from the schema.

### Tool schema

```json
{"name": "list_files", "parameters": {"type": "object", "properties": {}, "additionalProperties": false}}
```

Example call `{}` returns:

```
solution/roman.py (120 bytes)
task.md (540 bytes)
tests/test_roman.py (610 bytes)
```

### Test scenarios

No LLM is involved, so no fake client is needed; use `tmp_path` workspaces.

- Sample workspace lists `task.md`, the solution and the test, sorted, with correct sizes.
- `task.json` is absent.
- `{"path": ".."}` through the registry raises `InvalidArgumentsError`.
- An unusual file name (format character, over 200 characters if the OS allows) is cleaned and capped.
- A removed workspace raises `ToolExecutionError` with the fixed message and no host path.
- An empty listing returns `No files.`.
- A file deleted during the run gives the safe error, not a crash.
- Repeated calls return the same result.

## Notes

- Imports allowed: `coding_agent.workspace`, `tools.registry`, `models`, `errors`, `logtext`. Never `agent`, `llm` or `sandbox`.
- No new dependency and no config value. `mypy --strict` must pass.
- Registration in `build_default_registry` is spec 21, not this feature.
- Known limit: `safe_log_text` also collapses whitespace runs, so a name with repeated or edge spaces is shown differently from the real one, and a later `read_file` with the shown name would not match.

## History

- **text-cleaning-and-log-sanitization** (2026-12-31): Added stdlib-only `src/coding_agent/tools/_text.py` (`clean_text`, `truncate_head`, `truncate_middle` with fixed-point digit-boundary handling and `ValueError` when `max_chars` is too small), verified existing `src/coding_agent/logtext.py` (`safe_log_text`, `MAX_LOG_CHARS = 200`), and added unit tests in `tests/test_text.py` and `tests/test_logtext.py`. All checks green (`526 passed, 4 skipped, 25 deselected`, ruff, format, `mypy src`).
- **tool-registry** (2026-12-31): Added `src/coding_agent/tools/registry.py` (`ToolFunction`, `ToolRegistry` adapted from project 05 with `on_new_turn`/`start_turn()` removed and `except CodingAgentError: raise` added), `src/coding_agent/tools/__init__.py` (docstring only), `src/coding_agent/logtext.py` (`safe_log_text`, `MAX_LOG_CHARS = 200`), pinned `jsonschema==4.26.0` and `types-jsonschema==4.26.0.20261220`, updated `context/project-structure.md` section 3, and added 18 unit tests in `tests/test_registry.py`. All checks green (`480 passed, 4 skipped, 25 deselected`, ruff, format, `mypy src`).
- **validate-candidate-tasks** (2026-12-31): Added `tests/test_docker_tasks.py` (`pytestmark = pytest.mark.docker`) dynamically parametrized over every folder in `tasks/` to validate each task's starter (must fail) and reference solution (must pass with exact `expected_tests`) inside `DockerSandbox`, verifying <10s per run and byte-for-byte unchanged task folders. All 14 candidate tasks passed (`14 passed in 40.68s`), plus ruff, format, and `mypy src`.
- **isolation-tests** (2026-12-31): Added `tests/test_docker_sandbox.py` with 9 `@pytest.mark.docker` real-container isolation probes (network, read-only mounts/`EROFS`, non-root/`CapEff`, timeout, memory limit, PID limit, output limit under `capsys.disabled()`, host canary env & docker.sock absence, control pass/fail counts) and autouse `docker ps` leftover-container check; added per-file ruff ignore (`S603`, `S607`) in `pyproject.toml`; removed `provisional` notes for confirmed limits (`512m` memory, `1` CPU, `128` PIDs) in `src/coding_agent/config.py`, `docs/sandbox.md`, `context/coding-standards.md`, `context/project-overview.md`, and `context/project-structure.md`. All checks green (`9 passed, 466 deselected` docker; `462 passed, 4 skipped, 9 deselected` offline; ruff, format, `mypy src`).
- **test-result-parsing** (2026-12-31): Added `_clean_output()` (strips ASCII control characters keeping `\n` and `\t`, then removes `/work/`), `_parse_counts()` (parses `passed`, `failed`, `errors`, `skipped` from the last `=`-bordered pytest summary line ending in a duration, ignoring `warnings`/`deselected`/`xfailed`/`xpassed`), and fixed stop lines for timeouts and exit `137` without a timeout in `src/coding_agent/sandbox.py`; added 11 offline scenario tests in `tests/test_sandbox.py`; recorded the fake-summary known limit in `README.md`. All checks green (`83 passed`, ruff, format, `mypy src`).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
