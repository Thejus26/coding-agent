# Current Feature: test-result-parsing

## Status

In Progress

## Goals

Spec: `context/specs/12-test-result-parsing.md` (roadmap 3.4, branch `feature/test-result-parsing`, 7 h).

Turn a run's captured output and exit code into a `TestResult` whose text is safe to show the model.

### Deliverables

- [x] `src/coding_agent/sandbox.py`: parse counts and clean output, replacing the zero placeholders in `DockerSandbox.run_tests`.
  - `passed`, `failed`, `errors`, `skipped` come from the **last** `=`-bordered summary line that ends in a duration. Accept singular and plural (`error` / `errors`).
  - Ignore other words (`warnings`, `deselected`, `xfailed`, `xpassed`). `xpassed` must not count as `passed`.
  - A missing or unreadable summary (including `no tests ran`) gives zero counts, whatever the exit code.
  - `exit_code` and `timed_out` are kept unchanged.
- [x] Output cleaning: remove control characters (keep `\n` and `\t`), then remove `/work/`.
- [x] A timeout, or exit `137` without a timeout, appends one fixed line saying why the run stopped.
- [x] `tests/test_sandbox.py`: tests from saved sample outputs of real runs of harmless code.
- [x] `README.md`: record the known limit (a fake summary printed at exit with exit code `0` can fake a pass).

### Key signatures

- Existing, unchanged: `DockerSandbox.run_tests(self, workspace: Path) -> TestResult`
- Existing: `TestResult(exit_code, passed, failed, errors, skipped, timed_out, output)` in `models.py`
- Proposed private helpers in `sandbox.py`: `_parse_counts(output: str) -> tuple[int, int, int, int]`, `_clean_output(output: str) -> str`

### Errors

- No new errors. Collection and syntax errors, no tests, `137` and timeout return a `TestResult`.
- The existing rule stays: no pytest session header plus a non-zero exit or a timeout raises `SandboxError`.

### Test scenarios

1. All passed.
2. Mixed counts, with ignored words (2 passed, 1 failed).
3. Syntax error (errors counted).
4. Import error (errors counted).
5. No tests collected (exit `5`, zero counts).
6. Exit `137` without a timeout: normal result with the stop line.
7. Timeout: stop line, zero passed.
8. Exit `0` with no summary (early exit): zero passed.
9. Fake summary before the real one: only the last counts.
10. Very long output with the dropped-middle marker: the summary still parses.
11. `/work/` and control characters removed, newlines and tabs kept.

## Notes

- **Boundaries:** all in `sandbox.py`; standard library only; no new config. `logtext.py` does not exist yet and belongs to spec 16, so do not build it here.
- **Out of scope:** pass/fail against `expected_tests` (6.2), cutting to observation size (4.6), stopping deliberately faked results inside pytest.
- **Parsing order:** clean first, then parse the capped text. Cleaning control characters before `/work/` stops a split path from re-forming.
- **pytest command:** pinned `pytest==8.3.5`, `--color=no`, no `-q`, so the summary has `=` borders. Long runs add `(0:01:05)` after the duration.
- **Header rule vs spec:** the spec says `137` and timeout give a `TestResult`; this holds only after the session header was seen (spec section 8).
- **Rootdir line:** `rootdir: /work` has no trailing slash, so requirement 7 leaves it. It is a container path, not a host path.
- **Sample outputs:** capturing them needs Docker running and the `coding-agent-sandbox` image.

## History

- **execution-timeout-and-cleanup** (2026-12-31): Implemented `DockerSandbox.run_tests` execution with `subprocess.Popen` (no shell), merged stdout/stderr drained on a background thread into `_BoundedOutputBuffer` (64 KiB `SANDBOX_OUTPUT_LIMIT_BYTES`, head + marker + tail, UTF-8 replace), `docker image inspect` / `docker version` preflight checks, 50 ms polling loop, timeout and `KeyboardInterrupt`/exception cleanup (`docker kill` → stop client → `docker rm -f` → exact-name `docker ps` confirmation), fixed `SandboxError` messages without host paths or Docker output, per-file ruff ignore for `S603`/`S607` in `sandbox.py`, orphaned-container note in `README.md`, and 25 new offline tests in `tests/test_sandbox.py`. All checks green (`35 passed`, ruff, format, `mypy src`).
- **sandbox-protocol-and-command-builder** (2026-12-31): Added `src/coding_agent/sandbox.py` (`Sandbox` protocol and `DockerSandbox` with `_build_command()` and fail-closed `run_tests()`) and `tests/test_sandbox.py` (10 offline unit tests covering exact command list, unique container names, spaces, missing/non-dir/comma rejections without path leaks, canary env var & unsafe flag checks, and `FakeSandbox` protocol conformance). All checks green (`10 passed`, ruff, format, `mypy src`, `MYPYPATH=src mypy tests/test_sandbox.py`).
- **sandbox-image-and-settings-decision** (2026-12-31): Recorded decided image (`python:3.10-slim`) and provisional limits (`512m` memory, `1` CPU, `128` PIDs) in `context/project-overview.md` and `context/project-structure.md`; added `docker/Dockerfile` (`python:3.10.16-slim`, pinned `pytest==8.3.5` and dependencies, non-root `1000:1000`, empty `/work`); added `docs/sandbox.md` with sources and dates. Verified `docker build`, `id -u` (`1000`), `pytest --version` (`pytest 8.3.5` with `--network none`), and all offline gates (`372 passed, 4 skipped`, ruff, format, mypy).
- **candidate-practice-tasks** (2026-12-31): Added 14 candidate practice tasks under `tasks/<name>/` (M1: `roman-numerals`, `run-length-encoding`, `balanced-brackets`, `word-frequency`, `merge-intervals`; M2: `lru-cache`, `matrix-spiral`, `semver-compare`, `csv-line-parser`, `bank-ledger`; M3: `expression-evaluator`, `text-justify`, `business-days`, `toposort-with-cycles`), 14 static reference solutions under `tests/task_solutions/<name>/<module>.py`, and `tests/test_tasks.py` (load, reference-solution placement, and size checks without importing task/solution code). Fixed `B905` in `semver.py`. All offline gates green (372 passed, 4 skipped, ruff, format, mypy).
- **hostile-path-tests** (2026-12-31): Extended `tests/test_workspace.py` with snapshot-verified hostile-path tables, real outside absolute path, case tricks, shadowing writes, outside-pointing Windows junctions (via `_winapi.CreateJunction`, cleaned up without following), file symlink to outside (skips cleanly with reason when OS refuses), and no-host-path (`str(exc)`) checks. No guard changes needed. All gates green (323 passed, 4 skipped, ruff, format, mypy).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
