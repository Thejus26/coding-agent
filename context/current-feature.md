# Current Feature: validate-candidate-tasks

## Status

In Progress

## Goals

Spec: `context/specs/14-validate-candidate-tasks.md` (Task 3.6, estimate 5 h, branch `feature/validate-candidate-tasks`).

Run all 14 candidate tasks in the sandbox with the starter and with the reference solution, and fix what is wrong, before any model call.

**Deliverables**

1. `tests/test_docker_tasks.py` (new), `pytestmark = pytest.mark.docker`, parametrized over every folder found in `tasks/` (no hand-written list).
2. Per task: `load_task` -> `create_workspace` under `tmp_path` -> run the starter; it must not pass (exit code not `0`, or `passed < expected_tests`).
3. Then write the reference (`tests/task_solutions/<task>/<file>`, read with `read_text`) into the workspace with `Workspace.write_text` and run again: exit code `0` and `passed == expected_tests`.
4. A task with no reference solution fails the check and is named.
5. The original task folder is byte-for-byte unchanged afterwards.
6. Each run takes under 10 seconds (inferred bound).
7. Fix wrong tests, unclear `task.md` files or wrong `expected_tests` under `tasks/` and `tests/task_solutions/`. `task.md` decides what is correct: never bend a test to a wrong reference. A starter that passes means the tests are too weak.
8. `.\.venv\Scripts\python.exe -m pytest -q -m docker` passes with these tests included.

**Key signatures**

- `load_task(path: Path, *, max_file_chars: int) -> Task` (`name`, `root`, `description`, `expected_tests`, `solution_files`, `test_files`; file paths like `solution/roman.py`)
- `create_workspace(source: Path, files: Sequence[str], workspaces_root: Path, *, run_id: str | None = None) -> Workspace` (`root`, `run_id`, `files`)
- `Workspace.write_text(path: str, content: str, *, max_chars: int) -> int`
- `DockerSandbox(*, image, timeout_seconds, memory, cpus, pids_limit, output_limit_bytes).run_tests(workspace: Path) -> TestResult` (`exit_code`, `passed`, `failed`, `errors`, `skipped`, `timed_out`, `output`)

**Errors**

- `TaskError` (bad task folder) and `SandboxError` (Docker or image unavailable) are not caught: the check fails, nothing runs on the host.
- Every assertion message names the task and the run (`starter` or `reference`).

**Tool schema**: none, no tool is added.

**Test scenarios**

- `roman-numerals`: starter fails, reference passes (US-1).
- `expected_tests` too high: the reference run fails and names the task (US-2).
- A new folder in `tasks/` is picked up without editing the test (US-3).
- Running the check twice gives the same results.

## Notes

- Never import or run task or reference code on the host; read it as text only.
- Workspaces live in `tmp_path`, not `data/`.
- Sandbox config from `coding_agent.config`: `DEFAULT_SANDBOX_IMAGE`, `SANDBOX_MEMORY`, `SANDBOX_CPUS`, `SANDBOX_PIDS_LIMIT`, `SANDBOX_OUTPUT_LIMIT_BYTES`; `MAX_FILE_CHARS` for load and write. Follow `_make_sandbox` in `tests/test_docker_sandbox.py`.
- The 10 s bound includes `DockerSandbox` preflight checks and container start on Windows. Time `run_tests` with `time.monotonic()`.
- No new tasks, packages or `src/` changes expected. Choosing the final 10 tasks is out of scope (roadmap 7.4).
- `tests/test_tasks.py` keeps its own hand-written `EXPECTED_TASKS` list, so a 15th task would fail that offline test. US-3 applies to the Docker check only.
- Needs Docker running and the `coding-agent-sandbox` image built.
- No `graphify-out/graph.json`, so signatures above come from reading the source.

## History

- **isolation-tests** (2026-12-31): Added `tests/test_docker_sandbox.py` with 9 `@pytest.mark.docker` real-container isolation probes (network, read-only mounts/`EROFS`, non-root/`CapEff`, timeout, memory limit, PID limit, output limit under `capsys.disabled()`, host canary env & docker.sock absence, control pass/fail counts) and autouse `docker ps` leftover-container check; added per-file ruff ignore (`S603`, `S607`) in `pyproject.toml`; removed `provisional` notes for confirmed limits (`512m` memory, `1` CPU, `128` PIDs) in `src/coding_agent/config.py`, `docs/sandbox.md`, `context/coding-standards.md`, `context/project-overview.md`, and `context/project-structure.md`. All checks green (`9 passed, 466 deselected` docker; `462 passed, 4 skipped, 9 deselected` offline; ruff, format, `mypy src`).
- **test-result-parsing** (2026-12-31): Added `_clean_output()` (strips ASCII control characters keeping `\n` and `\t`, then removes `/work/`), `_parse_counts()` (parses `passed`, `failed`, `errors`, `skipped` from the last `=`-bordered pytest summary line ending in a duration, ignoring `warnings`/`deselected`/`xfailed`/`xpassed`), and fixed stop lines for timeouts and exit `137` without a timeout in `src/coding_agent/sandbox.py`; added 11 offline scenario tests in `tests/test_sandbox.py`; recorded the fake-summary known limit in `README.md`. All checks green (`83 passed`, ruff, format, `mypy src`).
- **execution-timeout-and-cleanup** (2026-12-31): Implemented `DockerSandbox.run_tests` execution with `subprocess.Popen` (no shell), merged stdout/stderr drained on a background thread into `_BoundedOutputBuffer` (64 KiB `SANDBOX_OUTPUT_LIMIT_BYTES`, head + marker + tail, UTF-8 replace), `docker image inspect` / `docker version` preflight checks, 50 ms polling loop, timeout and `KeyboardInterrupt`/exception cleanup (`docker kill` → stop client → `docker rm -f` → exact-name `docker ps` confirmation), fixed `SandboxError` messages without host paths or Docker output, per-file ruff ignore for `S603`/`S607` in `sandbox.py`, orphaned-container note in `README.md`, and 25 new offline tests in `tests/test_sandbox.py`. All checks green (`35 passed`, ruff, format, `mypy src`).
- **sandbox-protocol-and-command-builder** (2026-12-31): Added `src/coding_agent/sandbox.py` (`Sandbox` protocol and `DockerSandbox` with `_build_command()` and fail-closed `run_tests()`) and `tests/test_sandbox.py` (10 offline unit tests covering exact command list, unique container names, spaces, missing/non-dir/comma rejections without path leaks, canary env var & unsafe flag checks, and `FakeSandbox` protocol conformance). All checks green (`10 passed`, ruff, format, `mypy src`, `MYPYPATH=src mypy tests/test_sandbox.py`).
- **sandbox-image-and-settings-decision** (2026-12-31): Recorded decided image (`python:3.10-slim`) and provisional limits (`512m` memory, `1` CPU, `128` PIDs) in `context/project-overview.md` and `context/project-structure.md`; added `docker/Dockerfile` (`python:3.10.16-slim`, pinned `pytest==8.3.5` and dependencies, non-root `1000:1000`, empty `/work`); added `docs/sandbox.md` with sources and dates. Verified `docker build`, `id -u` (`1000`), `pytest --version` (`pytest 8.3.5` with `--network none`), and all offline gates (`372 passed, 4 skipped`, ruff, format, mypy).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
