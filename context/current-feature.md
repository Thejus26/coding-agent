# Current Feature: tool-registry

## Status

In Progress

## Goals

Spec: `context/specs/15-tool-registry.md` (roadmap Sprint 4, task 4.1). Branch: `feature/tool-registry`. Estimate: 4 h.

### Deliverables

1. `src/coding_agent/tools/__init__.py`: package marker with a docstring only (`build_default_registry` is spec 21).
2. `src/coding_agent/tools/registry.py`: copied from `../05-long-term-memory-agent/src/study_buddy/tools/registry.py` and adapted:
   - Imports point to `coding_agent`.
   - `on_new_turn` and `start_turn()` removed.
   - `execute` gains `except CodingAgentError: raise`, so `SandboxError` and other project errors are not turned into tool errors (project 05 catches every `Exception`).
3. `src/coding_agent/logtext.py`: copied from project 05 (`safe_log_text`, `MAX_LOG_CHARS = 200`); the registry needs it (see Notes).
4. `requirements.txt`: add `jsonschema==4.26.0`. `requirements-dev.txt`: add `types-jsonschema==4.26.0.20261220` (project 05's pins). Install both into `.venv`.
5. `tests/test_registry.py`.
6. `context/project-structure.md` section 3: allow `tools/registry.py` to import `logtext`.

### Key signatures

```python
@dataclass(frozen=True)
class ToolFunction:
    schema: ToolSchema            # coding_agent.models: name, description, parameters
    handler: Callable[..., str]

class ToolRegistry:
    def register(self, tool: ToolFunction) -> None: ...
    def schemas(self) -> list[ToolSchema]: ...          # registration order
    def execute(self, name: str, arguments: dict[str, Any] | str) -> str: ...
```

### Errors

| Case | Raised | Seen by |
|---|---|---|
| Duplicate name, invalid schema, no `additionalProperties: false`, non-local `$ref` / `$dynamicRef` | `ValueError` at `register` | developer |
| Unknown name (sanitized) | `UnknownToolError` | model (loop, task 5.3) |
| Arguments not a JSON object, fail the schema, or cannot be validated | `InvalidArgumentsError` | model |
| `ToolError` from a handler | unchanged | model |
| Other `CodingAgentError` (e.g. `SandboxError`) from a handler | unchanged | user; stops the run |
| Any other exception, or a non-`str` result | `ToolExecutionError("Tool execution failed.")`, cause chained | model |

`KeyboardInterrupt` is not caught.

### Test scenarios (`tests/test_registry.py`)

- Valid call returns the handler's result.
- Duplicate name; each refused schema.
- `schemas()` keeps registration order; editing a returned schema does not loosen validation.
- Unknown tool, including a name with control characters.
- Missing (message names the field), wrong-type and extra fields; handler does not run.
- Non-object, unparsable-string and very deeply nested arguments.
- Handler raising `ToolError`, `SandboxError`, `KeyError`; non-string result.
- No message holds a rejected value or a key the model made up.

No LLM is involved, so no fake client is needed.

### Done when

`pytest -q`, `ruff check .`, `ruff format --check .` and `mypy src` pass.

## Notes

- **Imports**: the registry may import `jsonschema`, `models`, `errors`, `logtext`. Never tool modules, `agent` or `llm`.
- **No tool schema in this feature**: the four tools and their schemas are specs 17 to 20.
- **Sequencing gap**: spec 15 sanitizes names with `logtext`, which spec 16 creates and which does not exist yet. Plan: copy `logtext.py` now, unchanged apart from its docstring; spec 16 still adds `tests/test_logtext.py` and `tools/_text.py`.
- **Safety**: no handler runs on unvalidated arguments.
- **Privacy**: model-visible messages hold no argument values or host paths.
- **Not in scope**: catching `ToolError` in the loop (task 5.3).

## History

- **validate-candidate-tasks** (2026-12-31): Added `tests/test_docker_tasks.py` (`pytestmark = pytest.mark.docker`) dynamically parametrized over every folder in `tasks/` to validate each task's starter (must fail) and reference solution (must pass with exact `expected_tests`) inside `DockerSandbox`, verifying <10s per run and byte-for-byte unchanged task folders. All 14 candidate tasks passed (`14 passed in 40.68s`), plus ruff, format, and `mypy src`.

- **isolation-tests** (2026-12-31): Added `tests/test_docker_sandbox.py` with 9 `@pytest.mark.docker` real-container isolation probes (network, read-only mounts/`EROFS`, non-root/`CapEff`, timeout, memory limit, PID limit, output limit under `capsys.disabled()`, host canary env & docker.sock absence, control pass/fail counts) and autouse `docker ps` leftover-container check; added per-file ruff ignore (`S603`, `S607`) in `pyproject.toml`; removed `provisional` notes for confirmed limits (`512m` memory, `1` CPU, `128` PIDs) in `src/coding_agent/config.py`, `docs/sandbox.md`, `context/coding-standards.md`, `context/project-overview.md`, and `context/project-structure.md`. All checks green (`9 passed, 466 deselected` docker; `462 passed, 4 skipped, 9 deselected` offline; ruff, format, `mypy src`).
- **test-result-parsing** (2026-12-31): Added `_clean_output()` (strips ASCII control characters keeping `\n` and `\t`, then removes `/work/`), `_parse_counts()` (parses `passed`, `failed`, `errors`, `skipped` from the last `=`-bordered pytest summary line ending in a duration, ignoring `warnings`/`deselected`/`xfailed`/`xpassed`), and fixed stop lines for timeouts and exit `137` without a timeout in `src/coding_agent/sandbox.py`; added 11 offline scenario tests in `tests/test_sandbox.py`; recorded the fake-summary known limit in `README.md`. All checks green (`83 passed`, ruff, format, `mypy src`).
- **execution-timeout-and-cleanup** (2026-12-31): Implemented `DockerSandbox.run_tests` execution with `subprocess.Popen` (no shell), merged stdout/stderr drained on a background thread into `_BoundedOutputBuffer` (64 KiB `SANDBOX_OUTPUT_LIMIT_BYTES`, head + marker + tail, UTF-8 replace), `docker image inspect` / `docker version` preflight checks, 50 ms polling loop, timeout and `KeyboardInterrupt`/exception cleanup (`docker kill` → stop client → `docker rm -f` → exact-name `docker ps` confirmation), fixed `SandboxError` messages without host paths or Docker output, per-file ruff ignore for `S603`/`S607` in `sandbox.py`, orphaned-container note in `README.md`, and 25 new offline tests in `tests/test_sandbox.py`. All checks green (`35 passed`, ruff, format, `mypy src`).
- **sandbox-protocol-and-command-builder** (2026-12-31): Added `src/coding_agent/sandbox.py` (`Sandbox` protocol and `DockerSandbox` with `_build_command()` and fail-closed `run_tests()`) and `tests/test_sandbox.py` (10 offline unit tests covering exact command list, unique container names, spaces, missing/non-dir/comma rejections without path leaks, canary env var & unsafe flag checks, and `FakeSandbox` protocol conformance). All checks green (`10 passed`, ruff, format, `mypy src`, `MYPYPATH=src mypy tests/test_sandbox.py`).
- **sandbox-image-and-settings-decision** (2026-12-31): Recorded decided image (`python:3.10-slim`) and provisional limits (`512m` memory, `1` CPU, `128` PIDs) in `context/project-overview.md` and `context/project-structure.md`; added `docker/Dockerfile` (`python:3.10.16-slim`, pinned `pytest==8.3.5` and dependencies, non-root `1000:1000`, empty `/work`); added `docs/sandbox.md` with sources and dates. Verified `docker build`, `id -u` (`1000`), `pytest --version` (`pytest 8.3.5` with `--network none`), and all offline gates (`372 passed, 4 skipped`, ruff, format, mypy).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
