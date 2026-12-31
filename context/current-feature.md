# Current Feature

## Status

Not Started

## Goals

<!-- Define measurable goals and deliverables for the active feature. -->

## Notes

<!-- Design constraints, module boundaries, API behavior, or tool-schema requirements. -->

## History

- **run-tests-tool** (2026-12-31): Added `src/coding_agent/tools/run_tests.py` (`RunCounter` and `run_tests_tool(sandbox, workspace_root, counter, *, max_runs, max_chars) -> ToolFunction` with strict empty-object schema, budget refusal with `No test runs left.`, counter increment before calling the sandbox so `SandboxError` counts and passes through, `clean_text` + `truncate_middle` bounded to `max_chars` including the summary header, empty output returning header only, and safe info logging without test output) and 9 offline unit tests in `tests/test_run_tests.py` using `FakeSandbox`. All checks green (`9 passed in 0.36s`, ruff, format, `mypy src`).
- **write-file-tool** (2026-12-31): Added `src/coding_agent/tools/write_file.py` (`write_file_tool(workspace) -> ToolFunction` with strict `path`+`content` schema, no `maxLength` cap on `path`, NUL rejection before `workspace.write_text(path, content, max_chars=MAX_FILE_CHARS)`, verbatim writes, `Wrote N characters to <path>.` return message, no content in logs/errors) and 21 unit tests in `tests/test_write_file.py`. All checks green (`21 passed in 0.53s`, ruff, format, `mypy src`).
- **read-file-tool** (2026-12-31): Added `src/coding_agent/tools/read_file.py` (`read_file_tool(workspace) -> ToolFunction` with strict `path` schema `minLength: 1`, `maxLength: 200`, `additionalProperties: False`, delegating to `workspace.read_text(path, max_chars=MAX_FILE_CHARS)` + `clean_text`, returning `(empty file)` on empty cleaned result, and letting `ToolExecutionError` propagate untouched) and 20 unit tests in `tests/test_read_file.py`. All checks green (`20 passed in 0.41s`, ruff, format, `mypy src`).
- **list-files-tool** (2026-12-31): Added `src/coding_agent/tools/list_files.py` (`list_files_tool(workspace) -> ToolFunction` with strict empty-object schema, `safe_log_text` sanitization, `No files.` on empty listings, and `ToolExecutionError("the workspace could not be listed")` with no host path on `OSError`/`ToolExecutionError`) and 8 unit tests in `tests/test_list_files.py`. Verified with `pytest -q tests/test_list_files.py` (`8 passed`), `ruff check`, `ruff format --check`, and `mypy src`.
- **text-cleaning-and-log-sanitization** (2026-12-31): Added stdlib-only `src/coding_agent/tools/_text.py` (`clean_text`, `truncate_head`, `truncate_middle` with fixed-point digit-boundary handling and `ValueError` when `max_chars` is too small), verified existing `src/coding_agent/logtext.py` (`safe_log_text`, `MAX_LOG_CHARS = 200`), and added unit tests in `tests/test_text.py` and `tests/test_logtext.py`. All checks green (`526 passed, 4 skipped, 25 deselected`, ruff, format, `mypy src`).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
