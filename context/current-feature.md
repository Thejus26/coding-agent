# Current Feature: write-file-tool

## Status

In Progress

## Goals

Source: `context/specs/19-write-file-tool.md` (roadmap Task 4.5). Branch: `feature/write-file-tool`.

### Deliverables

1. `src/coding_agent/tools/write_file.py`: `write_file_tool(workspace: Workspace) -> ToolFunction`, the only tool that changes anything.
2. `tests/test_write_file.py`.

### Key Signatures

- `Workspace.write_text(path: str, content: str, *, max_chars: int) -> int` (existing; returns characters written)
- `ToolFunction(schema=ToolSchema(...), handler=...)` from `tools/registry.py`
- `MAX_FILE_CHARS = 8000` from `config.py`
- Pattern to follow: `tools/read_file.py`

### Behaviour

- Calls `workspace.write_text(path, content, max_chars=MAX_FILE_CHARS)`; content is not cleaned or reformatted, newlines written as sent.
- Success returns `Wrote N characters to <path>.`
- Empty content is allowed.
- Content is never logged or put in errors.

### Errors

All refusals leave the workspace unchanged and reach the model as a tool result.

- `ToolExecutionError` from `write_text` (propagate untouched): tests, `task.md`, `task.json`, new files, outside paths, content over the limit, content not encodable as UTF-8, failed disk write (file may be partly written).
- `ToolExecutionError` from the tool: content holding a NUL character.
- `InvalidArgumentsError` from the registry: missing, extra or wrong-type arguments.

### Tool Schema

Name `write_file`. Description says the whole file is replaced (a fragment will not patch it).

```json
{"type": "object", "properties": {"path": {"type": "string", "minLength": 1}, "content": {"type": "string"}}, "required": ["path", "content"], "additionalProperties": false}
```

Example: `{"path": "solution/roman.py", "content": "def to_roman(n): ..."}` -> `Wrote 212 characters to solution/roman.py.`

### Test Scenarios (tmp_path task, no LLM or Docker)

- Multi-line round trip with tabs and `\r\n`, byte for byte.
- Each refusal (test file, `task.md`, `task.json`, new file, outside path, too large, non-UTF-8, NUL) leaves the workspace unchanged.
- Exactly `MAX_FILE_CHARS` succeeds; one over is refused.
- Empty content succeeds; shorter content leaves no old tail.
- Missing and extra arguments raise `InvalidArgumentsError`.
- Content absent from logs and errors.
- Original task folder unchanged.

## Notes

- Boundaries: the tool imports `config`, `models`, `tools.registry` and `workspace`. Path rules stay in `workspace.py` (spec 06). Registration is spec 21.
- Non-goals: partial edits, search and replace, create, delete, rename, checking code correctness.
- Written code is never imported or run on the host.
- NUL check stays in the tool (requirement 7). Spec 06 `write_text` does not refuse NUL although `read_text` does; moving the check there is the alternative.
- `read_file` caps `path` at `maxLength: 200`; spec 19's schema has no cap. Follow spec 19.
- The LLM client's argument byte limit may reject very large or non-ASCII content before the tool sees it.

## History

- **read-file-tool** (2026-12-31): Added `src/coding_agent/tools/read_file.py` (`read_file_tool(workspace) -> ToolFunction` with strict `path` schema `minLength: 1`, `maxLength: 200`, `additionalProperties: False`, delegating to `workspace.read_text(path, max_chars=MAX_FILE_CHARS)` + `clean_text`, returning `(empty file)` on empty cleaned result, and letting `ToolExecutionError` propagate untouched) and 20 unit tests in `tests/test_read_file.py`. All checks green (`20 passed in 0.41s`, ruff, format, `mypy src`).
- **list-files-tool** (2026-12-31): Added `src/coding_agent/tools/list_files.py` (`list_files_tool(workspace) -> ToolFunction` with strict empty-object schema, `safe_log_text` sanitization, `No files.` on empty listings, and `ToolExecutionError("the workspace could not be listed")` with no host path on `OSError`/`ToolExecutionError`) and 8 unit tests in `tests/test_list_files.py`. Verified with `pytest -q tests/test_list_files.py` (`8 passed`), `ruff check`, `ruff format --check`, and `mypy src`.
- **text-cleaning-and-log-sanitization** (2026-12-31): Added stdlib-only `src/coding_agent/tools/_text.py` (`clean_text`, `truncate_head`, `truncate_middle` with fixed-point digit-boundary handling and `ValueError` when `max_chars` is too small), verified existing `src/coding_agent/logtext.py` (`safe_log_text`, `MAX_LOG_CHARS = 200`), and added unit tests in `tests/test_text.py` and `tests/test_logtext.py`. All checks green (`526 passed, 4 skipped, 25 deselected`, ruff, format, `mypy src`).
- **tool-registry** (2026-12-31): Added `src/coding_agent/tools/registry.py` (`ToolFunction`, `ToolRegistry` adapted from project 05 with `on_new_turn`/`start_turn()` removed and `except CodingAgentError: raise` added), `src/coding_agent/tools/__init__.py` (docstring only), `src/coding_agent/logtext.py` (`safe_log_text`, `MAX_LOG_CHARS = 200`), pinned `jsonschema==4.26.0` and `types-jsonschema==4.26.0.20261220`, updated `context/project-structure.md` section 3, and added 18 unit tests in `tests/test_registry.py`. All checks green (`480 passed, 4 skipped, 25 deselected`, ruff, format, `mypy src`).
- **validate-candidate-tasks** (2026-12-31): Added `tests/test_docker_tasks.py` (`pytestmark = pytest.mark.docker`) dynamically parametrized over every folder in `tasks/` to validate each task's starter (must fail) and reference solution (must pass with exact `expected_tests`) inside `DockerSandbox`, verifying <10s per run and byte-for-byte unchanged task folders. All 14 candidate tasks passed (`14 passed in 40.68s`), plus ruff, format, and `mypy src`.

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
