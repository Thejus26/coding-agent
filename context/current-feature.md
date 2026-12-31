# Current Feature

## Status

Not Started

## Goals

<!-- Run /feature load <spec> to load a feature. -->

## Notes

<!-- Design constraints, module boundaries, API behavior, or tool-schema requirements. -->

## History

- **tool-registry** (2026-12-31): Added `src/coding_agent/tools/registry.py` (`ToolFunction`, `ToolRegistry` adapted from project 05 with `on_new_turn`/`start_turn()` removed and `except CodingAgentError: raise` added), `src/coding_agent/tools/__init__.py` (docstring only), `src/coding_agent/logtext.py` (`safe_log_text`, `MAX_LOG_CHARS = 200`), pinned `jsonschema==4.26.0` and `types-jsonschema==4.26.0.20261220`, updated `context/project-structure.md` section 3, and added 18 unit tests in `tests/test_registry.py`. All checks green (`480 passed, 4 skipped, 25 deselected`, ruff, format, `mypy src`).
- **validate-candidate-tasks** (2026-12-31): Added `tests/test_docker_tasks.py` (`pytestmark = pytest.mark.docker`) dynamically parametrized over every folder in `tasks/` to validate each task's starter (must fail) and reference solution (must pass with exact `expected_tests`) inside `DockerSandbox`, verifying <10s per run and byte-for-byte unchanged task folders. All 14 candidate tasks passed (`14 passed in 40.68s`), plus ruff, format, and `mypy src`.
- **isolation-tests** (2026-12-31): Added `tests/test_docker_sandbox.py` with 9 `@pytest.mark.docker` real-container isolation probes (network, read-only mounts/`EROFS`, non-root/`CapEff`, timeout, memory limit, PID limit, output limit under `capsys.disabled()`, host canary env & docker.sock absence, control pass/fail counts) and autouse `docker ps` leftover-container check; added per-file ruff ignore (`S603`, `S607`) in `pyproject.toml`; removed `provisional` notes for confirmed limits (`512m` memory, `1` CPU, `128` PIDs) in `src/coding_agent/config.py`, `docs/sandbox.md`, `context/coding-standards.md`, `context/project-overview.md`, and `context/project-structure.md`. All checks green (`9 passed, 466 deselected` docker; `462 passed, 4 skipped, 9 deselected` offline; ruff, format, `mypy src`).
- **test-result-parsing** (2026-12-31): Added `_clean_output()` (strips ASCII control characters keeping `\n` and `\t`, then removes `/work/`), `_parse_counts()` (parses `passed`, `failed`, `errors`, `skipped` from the last `=`-bordered pytest summary line ending in a duration, ignoring `warnings`/`deselected`/`xfailed`/`xpassed`), and fixed stop lines for timeouts and exit `137` without a timeout in `src/coding_agent/sandbox.py`; added 11 offline scenario tests in `tests/test_sandbox.py`; recorded the fake-summary known limit in `README.md`. All checks green (`83 passed`, ruff, format, `mypy src`).
- **execution-timeout-and-cleanup** (2026-12-31): Implemented `DockerSandbox.run_tests` execution with `subprocess.Popen` (no shell), merged stdout/stderr drained on a background thread into `_BoundedOutputBuffer` (64 KiB `SANDBOX_OUTPUT_LIMIT_BYTES`, head + marker + tail, UTF-8 replace), `docker image inspect` / `docker version` preflight checks, 50 ms polling loop, timeout and `KeyboardInterrupt`/exception cleanup (`docker kill` → stop client → `docker rm -f` → exact-name `docker ps` confirmation), fixed `SandboxError` messages without host paths or Docker output, per-file ruff ignore for `S603`/`S607` in `sandbox.py`, orphaned-container note in `README.md`, and 25 new offline tests in `tests/test_sandbox.py`. All checks green (`35 passed`, ruff, format, `mypy src`).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
