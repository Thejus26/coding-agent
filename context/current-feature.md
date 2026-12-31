# Current Feature: sandbox-protocol-and-command-builder

## Status

In Progress

## Goals

Spec: `context/specs/10-sandbox-protocol-and-command-builder.md` (roadmap task 3.2, branch `feature/sandbox-protocol-and-command-builder`).

**Deliverables**

1. `src/coding_agent/sandbox.py`: `Sandbox` protocol and `DockerSandbox` with a private command builder. No processes are started.
2. `tests/test_sandbox.py`: offline tests (no Docker).

**Key signatures**

```python
class Sandbox(Protocol):
    def run_tests(self, workspace: Path) -> TestResult: ...

class DockerSandbox:
    def __init__(self, *, image: str, timeout_seconds: int, memory: str, cpus: int,
                 pids_limit: int, output_limit_chars: int) -> None: ...
    def run_tests(self, workspace: Path) -> TestResult: ...
    def _build_command(self, workspace: Path) -> list[str]: ...
```

Existing: `models.TestResult` (`src/coding_agent/models.py`), `errors.SandboxError`, `FakeSandbox(script)` in `tests/fakes.py`.

**Command list** (exact order, as in spec section 8)

`docker run --rm --pull never --name coding-agent-<hex> --network none --read-only --tmpfs /tmp:rw,size=<size> --user 1000:1000 --cap-drop ALL --security-opt no-new-privileges --memory <m> --memory-swap <m> --cpus <c> --pids-limit <n> --mount type=bind,source=<ws>/solution,target=/work/solution,readonly --mount type=bind,source=<ws>/tests,target=/work/tests,readonly --workdir /work --env PYTHONPATH=/work/solution --env PYTHONDONTWRITEBYTECODE=1 --env PYTHONUNBUFFERED=1 <empty proxy variables> <image> python -m pytest -p no:cacheprovider --color=no tests`

Each flag and its value are separate list items.

**Errors**

`SandboxError` when a mount source is missing or unreadable, is a link, is not a directory or its path contains a comma, and when a constructor value is invalid. Raised before any process starts, with no host path in the message.

**Test scenarios**

- Whole list equals the expected list (name suffix checked by pattern).
- Two builds give different container names.
- A workspace path with spaces stays one argument per mount.
- Comma path, missing `solution/`, missing `tests/` and a file in place of a folder each raise `SandboxError`.
- A canary host environment variable (name and value) appears nowhere in the list.
- No item contains `--privileged`, `docker.sock` or `--env-file`.
- `FakeSandbox` passed where `Sandbox` is expected; checked with `$env:MYPYPATH='src'; .\.venv\Scripts\python.exe -m mypy src tests/test_sandbox.py`, since `mypy src` does not cover `tests/`.

## Notes

- Imports: standard library, `models`, `errors` only. Not `config`; limits arrive as constructor arguments, all required.
- Never `shell=True`; model-controlled text never becomes an argument.
- Mount only `<workspace>/solution` and `<workspace>/tests`, both `readonly`, `--mount type=bind`.
- Docker does not reliably fail on a missing mount source (`docs/sandbox.md`, Windows mounts), so the builder checks it.
- Container user is `1000:1000`, matching `docker/Dockerfile`.
- Timeout and output limit are stored only; spec 11 enforces them.
- Proposed, not fixed by the spec:
  - `/tmp` tmpfs size `64m` (spec leaves it to implementation; spec 13 may change it).
  - `run_tests` builds the command (so refusals apply), then raises `SandboxError` saying execution is not implemented until spec 11. It fails closed and never runs on the host.
  - A relative workspace path is made absolute with `Path.absolute()`, since `--mount` needs an absolute source.
- Out of scope: starting processes, timeouts, cleanup (spec 11), result parsing (spec 12), isolation proof (spec 13).

<!-- Design constraints, module boundaries, API behavior, or tool-schema requirements -->

## History

- **sandbox-image-and-settings-decision** (2026-12-31): Recorded decided image (`python:3.10-slim`) and provisional limits (`512m` memory, `1` CPU, `128` PIDs) in `context/project-overview.md` and `context/project-structure.md`; added `docker/Dockerfile` (`python:3.10.16-slim`, pinned `pytest==8.3.5` and dependencies, non-root `1000:1000`, empty `/work`); added `docs/sandbox.md` with sources and dates. Verified `docker build`, `id -u` (`1000`), `pytest --version` (`pytest 8.3.5` with `--network none`), and all offline gates (`372 passed, 4 skipped`, ruff, format, mypy).
- **candidate-practice-tasks** (2026-12-31): Added 14 candidate practice tasks under `tasks/<name>/` (M1: `roman-numerals`, `run-length-encoding`, `balanced-brackets`, `word-frequency`, `merge-intervals`; M2: `lru-cache`, `matrix-spiral`, `semver-compare`, `csv-line-parser`, `bank-ledger`; M3: `expression-evaluator`, `text-justify`, `business-days`, `toposort-with-cycles`), 14 static reference solutions under `tests/task_solutions/<name>/<module>.py`, and `tests/test_tasks.py` (load, reference-solution placement, and size checks without importing task/solution code). Fixed `B905` in `semver.py`. All offline gates green (372 passed, 4 skipped, ruff, format, mypy).
- **hostile-path-tests** (2026-12-31): Extended `tests/test_workspace.py` with snapshot-verified hostile-path tables, real outside absolute path, case tricks, shadowing writes, outside-pointing Windows junctions (via `_winapi.CreateJunction`, cleaned up without following), file symlink to outside (skips cleanly with reason when OS refuses), and no-host-path (`str(exc)`) checks. No guard changes needed. All gates green (323 passed, 4 skipped, ruff, format, mypy).
- **path-guard-and-file-operations** (2026-12-31): Extended `src/coding_agent/workspace.py` with `Workspace._guard_path()` (string, reserved-name, resolve/containment, and symlink/junction checks), `list_files()`, `read_text()`, and `write_text()` (exact-match policy, `r+b`+truncate, UTF-8 without newline translation, NUL rejection, bounded reads/truncation, and chained `OSError` causes), plus comprehensive tests in `tests/test_workspace.py`. All gates green (288 passed, 3 skipped, ruff, format, mypy).
- **workspace-copy** (2026-12-31): Added `src/coding_agent/workspace.py` (frozen `Workspace` dataclass and `create_workspace(source, files, workspaces_root, *, run_id=None)` with symlink/junction component checks, path validation before creation, byte-for-byte copies, and non-leaking `TaskError` messages), `tests/test_workspace.py`, and noted in `README.md` that old workspaces pile up under `data/` and are cleared by hand. All gates green (218 passed, 2 skipped, ruff, format, mypy).

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
