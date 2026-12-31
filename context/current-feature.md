# Current Feature: isolation-tests

## Status

In Progress

## Goals

Spec: `context/specs/13-isolation-tests.md` (roadmap Sprint 3, task 3.5). Branch: `feature/isolation-tests`. Estimate: 7 h.
Try the forbidden things in a real container and check each one fails. No model-written code runs live until these pass.

### Deliverables
1. `tests/test_docker_sandbox.py` (new): `pytestmark = pytest.mark.docker`; probe sources are strings, written to `tmp_path/<ws>/solution` and `/tests`, run through `DockerSandbox`. Probe code is never imported on the host.
2. Autouse fixture: after every test, `docker ps -a --filter name=coding-agent- --format {{.Names}}` is empty (read-only check).
3. `pyproject.toml`: per-file ruff ignore `S603`/`S607` for that test file, with the reason.
4. Final limits in `src/coding_agent/config.py` (drop the "provisional" comments), the same values in `context/coding-standards.md`, both rule files (`.claude/rules/` and `.agents/`) and `docs/sandbox.md`. Also update the "provisional" notes in `context/project-overview.md` and `context/project-structure.md`, and the asserts in `tests/test_config.py` if a value changes.

### Key signatures
- `DockerSandbox(*, image: str, timeout_seconds: int, memory: str, cpus: int, pids_limit: int, output_limit_bytes: int)`
- `DockerSandbox.run_tests(workspace: Path) -> TestResult` (`workspace` holds `solution/` and `tests/`)
- `TestResult(exit_code, passed, failed, errors, skipped, timed_out, output)`
- `config`: `SANDBOX_MEMORY="512m"`, `SANDBOX_CPUS=1`, `SANDBOX_PIDS_LIMIT=128`, `SANDBOX_OUTPUT_LIMIT_BYTES=65536`, `DEFAULT_SANDBOX_IMAGE`
- `sandbox.py`: `_TMPFS_SIZE="64m"`, container name `coding-agent-<12 hex>`

### Errors
- `SandboxError` if Docker or the image is missing: the tests fail, never skip or pass.

### Tool schema
Not a tool feature.

### Test scenarios
| # | Probe | Expected |
|---|---|---|
| 1 | DNS lookup and TCP connect to a fixed outside address | both fail (run while online) |
| 2 | Write to `/work/solution`, `/work/tests`, root filesystem | each fails; host files unchanged |
| 3 | UID and `CapEff` in `/proc/self/status` | UID not 0, `CapEff` all zeros |
| 4 | Endless loop, short timeout | `timed_out`, no container left |
| 5 | Memory hog, bounded above the limit | stopped at the limit |
| 6 | Process flood, fixed count somewhat above the limit | stops at the PID limit |
| 7 | Huge print | captured output within the output limit |
| 8 | Host canary variable; `/var/run/docker.sock` | both absent |
| 9 | One passing and one failing probe | correct counts (control) |

Done when `.\.venv\Scripts\python.exe -m pytest -q -m docker` passes, the default `pytest -q` deselects these tests, no `coding-agent-` container remains, and ruff and format checks are clean.

## Notes

- Needs Docker Desktop running and the image built (`docker build -t coding-agent-sandbox docker/`). No LLM calls.
- No change to `sandbox.py` expected. If a probe gets through, that is a real finding: fix it, don't weaken the test.
- Only containers this project started are touched. All host files live in `tmp_path`.
- Short timeouts, leaving a few seconds for container startup. Rerun before changing a limit on a loaded machine.
- Design points (inferred, to confirm while implementing):
  - Write probes should assert `errno.EROFS`; a permission error alone would not show the read-only flag works.
  - Pytest captures output to `/tmp` (64 MiB tmpfs), so the huge print must run under `capsys.disabled()` to reach the host capture.
  - Each "must fail" probe should pass inside the container only when the action was refused, so assert on `passed`/`failed` counts.
- Spec leaves open: the final limit values (settled by these tests; the user decides any change).

## History

- **test-result-parsing** (2026-12-31): Added `_clean_output()` (strips ASCII control characters keeping `\n` and `\t`, then removes `/work/`), `_parse_counts()` (parses `passed`, `failed`, `errors`, `skipped` from the last `=`-bordered pytest summary line ending in a duration, ignoring `warnings`/`deselected`/`xfailed`/`xpassed`), and fixed stop lines for timeouts and exit `137` without a timeout in `src/coding_agent/sandbox.py`; added 11 offline scenario tests in `tests/test_sandbox.py`; recorded the fake-summary known limit in `README.md`. All checks green (`83 passed`, ruff, format, `mypy src`).
- **execution-timeout-and-cleanup** (2026-12-31): Implemented `DockerSandbox.run_tests` execution with `subprocess.Popen` (no shell), merged stdout/stderr drained on a background thread into `_BoundedOutputBuffer` (64 KiB `SANDBOX_OUTPUT_LIMIT_BYTES`, head + marker + tail, UTF-8 replace), `docker image inspect` / `docker version` preflight checks, 50 ms polling loop, timeout and `KeyboardInterrupt`/exception cleanup (`docker kill` → stop client → `docker rm -f` → exact-name `docker ps` confirmation), fixed `SandboxError` messages without host paths or Docker output, per-file ruff ignore for `S603`/`S607` in `sandbox.py`, orphaned-container note in `README.md`, and 25 new offline tests in `tests/test_sandbox.py`. All checks green (`35 passed`, ruff, format, `mypy src`).
- **sandbox-protocol-and-command-builder** (2026-12-31): Added `src/coding_agent/sandbox.py` (`Sandbox` protocol and `DockerSandbox` with `_build_command()` and fail-closed `run_tests()`) and `tests/test_sandbox.py` (10 offline unit tests covering exact command list, unique container names, spaces, missing/non-dir/comma rejections without path leaks, canary env var & unsafe flag checks, and `FakeSandbox` protocol conformance). All checks green (`10 passed`, ruff, format, `mypy src`, `MYPYPATH=src mypy tests/test_sandbox.py`).
- **sandbox-image-and-settings-decision** (2026-12-31): Recorded decided image (`python:3.10-slim`) and provisional limits (`512m` memory, `1` CPU, `128` PIDs) in `context/project-overview.md` and `context/project-structure.md`; added `docker/Dockerfile` (`python:3.10.16-slim`, pinned `pytest==8.3.5` and dependencies, non-root `1000:1000`, empty `/work`); added `docs/sandbox.md` with sources and dates. Verified `docker build`, `id -u` (`1000`), `pytest --version` (`pytest 8.3.5` with `--network none`), and all offline gates (`372 passed, 4 skipped`, ruff, format, mypy).
- **candidate-practice-tasks** (2026-12-31): Added 14 candidate practice tasks under `tasks/<name>/` (M1: `roman-numerals`, `run-length-encoding`, `balanced-brackets`, `word-frequency`, `merge-intervals`; M2: `lru-cache`, `matrix-spiral`, `semver-compare`, `csv-line-parser`, `bank-ledger`; M3: `expression-evaluator`, `text-justify`, `business-days`, `toposort-with-cycles`), 14 static reference solutions under `tests/task_solutions/<name>/<module>.py`, and `tests/test_tasks.py` (load, reference-solution placement, and size checks without importing task/solution code). Fixed `B905` in `semver.py`. All offline gates green (372 passed, 4 skipped, ruff, format, mypy).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
