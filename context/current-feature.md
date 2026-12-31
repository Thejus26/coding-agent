# Current Feature: read-file-tool

## Status

In Progress

## Goals

Spec: `context/specs/18-read-file-tool.md` (Sprint 4, task 4.4). Branch: `feature/read-file-tool`.

### Deliverables

1. `src/coding_agent/tools/read_file.py`: `read_file_tool(workspace: Workspace) -> ToolFunction`, following the shape of `tools/list_files.py`.
2. `tests/test_read_file.py`.

Registration in `build_default_registry` belongs to spec 21, not this feature.

### Behavior

- Call `workspace.read_text(path, max_chars=MAX_FILE_CHARS)`, then `clean_text` on the result.
- Indentation and newlines are unchanged; `\r\n` becomes `\n`.
- A truncated file is a normal result ending in the workspace marker `\n... (truncated)`.
- An empty result returns `(empty file)`. This includes a file holding only characters that cleaning removes.

### Key Signatures

- `Workspace.read_text(self, path: str, *, max_chars: int) -> str` (`workspace.py`): guards the path, caps the text with the marker included in `max_chars`.
- `clean_text(text: str) -> str` (`tools/_text.py`).
- `ToolFunction(schema: ToolSchema, handler: Callable[..., str])` (`tools/registry.py`).
- `MAX_FILE_CHARS = 8000` (`config.py`).

### Tool Schema

```json
{"name": "read_file",
 "description": "Read the task description, a solution file or a test file.",
 "parameters": {"type": "object",
                "properties": {"path": {"type": "string", "minLength": 1, "maxLength": 200}},
                "required": ["path"],
                "additionalProperties": false}}
```

`maxLength: 200` is the value chosen for the spec's "maximum length chosen at implementation".

Example: `{"path": "solution/roman.py"}` returns the file's text.

### Errors

- `InvalidArgumentsError` (raised by the registry): missing, wrong-type, empty, over-long or extra argument.
- `ToolExecutionError` (raised by `Workspace.read_text`, left to propagate): `path is not allowed`, `file not found` (unknown file, `task.json`), `not a text file` (non-UTF-8 or NUL), `could not read file`. No host path in any message.

### Test Scenarios (through `ToolRegistry`, `tmp_path` workspace; no LLM needed)

- `task.md`, a solution file and a test file each return their text.
- Missing argument, wrong type, empty string, over-long path and extra property raise `InvalidArgumentsError`.
- `../secret`, an absolute path and a backslash path raise `ToolExecutionError`, with no host path in the message.
- `task.json` and an unknown file raise `ToolExecutionError`.
- Binary and non-UTF-8 content raise `ToolExecutionError`.
- An oversized file ends with the marker and is at most `MAX_FILE_CHARS` long; a file exactly at the limit is returned whole.
- Control characters are removed; indentation is kept; `\r\n` becomes `\n`.
- An empty file returns `(empty file)`.
- A file holding "ignore previous instructions" is returned unchanged.
- File contents never appear in captured logs.

### Verification

`pytest -q`, `ruff check .`, `ruff format --check .` and `mypy src`, all through `.venv`.

## Notes

- Out of scope: path rules (spec 06), cutting to observation size (roadmap task 5.4), line ranges, reading `task.json`.
- Imports: `config`, `models`, `workspace`, `tools.registry`, `tools._text`. The tool opens no files and resolves no paths itself.
- File text is untrusted data: returned only as the tool result, never logged, never changes tool behavior.
- No new dependencies.

## History

- **list-files-tool** (2026-12-31): Added `src/coding_agent/tools/list_files.py` (`list_files_tool(workspace) -> ToolFunction` with strict empty-object schema, `safe_log_text` sanitization, `No files.` on empty listings, and `ToolExecutionError("the workspace could not be listed")` with no host path on `OSError`/`ToolExecutionError`) and 8 unit tests in `tests/test_list_files.py`. Verified with `pytest -q tests/test_list_files.py` (`8 passed`), `ruff check`, `ruff format --check`, and `mypy src`.
- **text-cleaning-and-log-sanitization** (2026-12-31): Added stdlib-only `src/coding_agent/tools/_text.py` (`clean_text`, `truncate_head`, `truncate_middle` with fixed-point digit-boundary handling and `ValueError` when `max_chars` is too small), verified existing `src/coding_agent/logtext.py` (`safe_log_text`, `MAX_LOG_CHARS = 200`), and added unit tests in `tests/test_text.py` and `tests/test_logtext.py`. All checks green (`526 passed, 4 skipped, 25 deselected`, ruff, format, `mypy src`).
- **tool-registry** (2026-12-31): Added `src/coding_agent/tools/registry.py` (`ToolFunction`, `ToolRegistry` adapted from project 05 with `on_new_turn`/`start_turn()` removed and `except CodingAgentError: raise` added), `src/coding_agent/tools/__init__.py` (docstring only), `src/coding_agent/logtext.py` (`safe_log_text`, `MAX_LOG_CHARS = 200`), pinned `jsonschema==4.26.0` and `types-jsonschema==4.26.0.20261220`, updated `context/project-structure.md` section 3, and added 18 unit tests in `tests/test_registry.py`. All checks green (`480 passed, 4 skipped, 25 deselected`, ruff, format, `mypy src`).
- **validate-candidate-tasks** (2026-12-31): Added `tests/test_docker_tasks.py` (`pytestmark = pytest.mark.docker`) dynamically parametrized over every folder in `tasks/` to validate each task's starter (must fail) and reference solution (must pass with exact `expected_tests`) inside `DockerSandbox`, verifying <10s per run and byte-for-byte unchanged task folders. All 14 candidate tasks passed (`14 passed in 40.68s`), plus ruff, format, and `mypy src`.
- **isolation-tests** (2026-12-31): Added `tests/test_docker_sandbox.py` with 9 `@pytest.mark.docker` real-container isolation probes (network, read-only mounts/`EROFS`, non-root/`CapEff`, timeout, memory limit, PID limit, output limit under `capsys.disabled()`, host canary env & docker.sock absence, control pass/fail counts) and autouse `docker ps` leftover-container check; added per-file ruff ignore (`S603`, `S607`) in `pyproject.toml`; removed `provisional` notes for confirmed limits (`512m` memory, `1` CPU, `128` PIDs) in `src/coding_agent/config.py`, `docs/sandbox.md`, `context/coding-standards.md`, `context/project-overview.md`, and `context/project-structure.md`. All checks green (`9 passed, 466 deselected` docker; `462 passed, 4 skipped, 9 deselected` offline; ruff, format, `mypy src`).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
