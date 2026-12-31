# Current Feature: run-tests-tool

## Status

In Progress

## Goals

Spec: `context/specs/20-run-tests-tool.md` (roadmap Task 4.6). Branch: `feature/run-tests-tool`. Estimate: 4.5 h.

### Deliverables

- `src/coding_agent/tools/run_tests.py`: `RunCounter` and the `run_tests` tool factory.
- `tests/test_run_tests.py`: offline tests with `FakeSandbox`.

### Key signatures

New (proposed):

```python
@dataclass
class RunCounter:
    used: int = 0

def run_tests_tool(
    sandbox: Sandbox,
    workspace_root: Path,
    counter: RunCounter,
    *,
    max_runs: int,
    max_chars: int,
) -> ToolFunction: ...
```

Existing:

- `Sandbox.run_tests(workspace: Path) -> TestResult` (`sandbox.py`); pass `Workspace.root`.
- `TestResult(exit_code, passed, failed, errors, skipped, timed_out, output)` (`models.py`).
- `clean_text(text)`, `truncate_middle(text, max_chars)` (`tools/_text.py`).
- `ToolFunction(schema, handler)` (`tools/registry.py`).

### Tool schema

```json
{"name": "run_tests", "parameters": {"type": "object", "properties": {}, "additionalProperties": false}}
```

Description (proposed): "Run the task's tests in the sandbox and return the counts and output."
Example call: `run_tests` with `{}`. Example result:

```
2 passed, 1 failed, 0 errors, 0 skipped. Exit code 1. Test runs left: 4.
<test output>
```

### Behaviour

- [ ] A call that reaches the sandbox increments `counter.used`, including one that raises `SandboxError`.
- [ ] Once `max_runs` is used, return `No test runs left.` as a normal result, with no sandbox call and no increment.
- [ ] First line: counts, exit code, runs left. Then the output. Empty output gives the first line only.
- [ ] Output goes through `clean_text`, then `truncate_middle`; the **whole** result (first line included) is at most `max_chars`.
- [ ] Failing tests, syntax errors and timeouts are normal results.
- [ ] Log counts, exit code, timed-out flag, duration and run number; never the output.

### Errors

- `SandboxError`: passes through the handler and registry unchanged; the run stops.
- `InvalidArgumentsError`: raised by `ToolRegistry.execute` for any extra argument; reaches the model as `Error: ...`.

### Test scenarios

- [ ] Pass, failure, syntax error and timeout each return the right first line and output.
- [ ] Long output: result is within the cap, with the first and last failure kept.
- [ ] Control characters are removed.
- [ ] Sixth call is refused; `FakeSandbox.calls` has exactly five entries.
- [ ] `SandboxError` passes through `ToolRegistry.execute`.
- [ ] Extra arguments are refused without a sandbox call.
- [ ] Empty output returns only the first line.
- [ ] Logs contain no test output.
- [ ] `pytest`, `ruff check`, `ruff format --check` and `mypy src` pass.

## Notes

- `run_tests.py` must not import `config`. The caller passes `MAX_TEST_RUNS` (default 5, env-overridable up to 20) and `MAX_OBSERVATION_CHARS` (8000).
- Stdlib only; no new dependency. The module starts no process (only `sandbox.py` does).
- `RunCounter` is the proposed way for the runner (roadmap task 6.3) to read the number of runs; no source defines it.
- Assumed by the spec: the first line's format and the refusal wording.
- Out of scope: registration in `build_default_registry` (spec 21, loop mode only), container running and parsing (specs 10 to 12), final grading (task 6.2), running single tests.
- Test fakes already exist in `tests/fakes.py`: `FakeSandbox`, `passing_test_result`, `failing_test_result`, `syntax_error_test_result`, `timeout_test_result`.

## History

- **write-file-tool** (2026-12-31): Added `src/coding_agent/tools/write_file.py` (`write_file_tool(workspace) -> ToolFunction` with strict `path`+`content` schema, no `maxLength` cap on `path`, NUL rejection before `workspace.write_text(path, content, max_chars=MAX_FILE_CHARS)`, verbatim writes, `Wrote N characters to <path>.` return message, no content in logs/errors) and 21 unit tests in `tests/test_write_file.py`. All checks green (`21 passed in 0.53s`, ruff, format, `mypy src`).
- **read-file-tool** (2026-12-31): Added `src/coding_agent/tools/read_file.py` (`read_file_tool(workspace) -> ToolFunction` with strict `path` schema `minLength: 1`, `maxLength: 200`, `additionalProperties: False`, delegating to `workspace.read_text(path, max_chars=MAX_FILE_CHARS)` + `clean_text`, returning `(empty file)` on empty cleaned result, and letting `ToolExecutionError` propagate untouched) and 20 unit tests in `tests/test_read_file.py`. All checks green (`20 passed in 0.41s`, ruff, format, `mypy src`).
- **list-files-tool** (2026-12-31): Added `src/coding_agent/tools/list_files.py` (`list_files_tool(workspace) -> ToolFunction` with strict empty-object schema, `safe_log_text` sanitization, `No files.` on empty listings, and `ToolExecutionError("the workspace could not be listed")` with no host path on `OSError`/`ToolExecutionError`) and 8 unit tests in `tests/test_list_files.py`. Verified with `pytest -q tests/test_list_files.py` (`8 passed`), `ruff check`, `ruff format --check`, and `mypy src`.
- **text-cleaning-and-log-sanitization** (2026-12-31): Added stdlib-only `src/coding_agent/tools/_text.py` (`clean_text`, `truncate_head`, `truncate_middle` with fixed-point digit-boundary handling and `ValueError` when `max_chars` is too small), verified existing `src/coding_agent/logtext.py` (`safe_log_text`, `MAX_LOG_CHARS = 200`), and added unit tests in `tests/test_text.py` and `tests/test_logtext.py`. All checks green (`526 passed, 4 skipped, 25 deselected`, ruff, format, `mypy src`).
- **tool-registry** (2026-12-31): Added `src/coding_agent/tools/registry.py` (`ToolFunction`, `ToolRegistry` adapted from project 05 with `on_new_turn`/`start_turn()` removed and `except CodingAgentError: raise` added), `src/coding_agent/tools/__init__.py` (docstring only), `src/coding_agent/logtext.py` (`safe_log_text`, `MAX_LOG_CHARS = 200`), pinned `jsonschema==4.26.0` and `types-jsonschema==4.26.0.20261220`, updated `context/project-structure.md` section 3, and added 18 unit tests in `tests/test_registry.py`. All checks green (`480 passed, 4 skipped, 25 deselected`, ruff, format, `mypy src`).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
