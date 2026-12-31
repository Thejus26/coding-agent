# 11. Execution, Timeout and Cleanup

- **Roadmap source**: `spec-roadmap.md`, Sprint 3 > Task 3.3 (subtasks 3.3.1 to 3.3.5)
- **Branch**: `feature/execution-timeout-and-cleanup`
- **Estimate**: 8 h
- **Status**: Not started

## 1. Overview

Make `DockerSandbox` run the command: capture bounded output, stop it on time, remove the container every time, and turn Docker's own failures into `SandboxError`.

Business value: a fix loop will meet endless loops and endless printing. Neither may hang the agent or fill the computer's memory.

Relation to the roadmap: third task of Sprint 3, after spec 10. Spec 12 turns the captured output into a `TestResult`.

## 2. Goals and Non-Goals

**Goals**
- Every run ends within the time limit.
- No container left behind.
- Output capture bounded in memory.
- Docker failures separated from test results.

**Non-goals**
- Reading counts from the output (spec 12).
- Isolation tests against real Docker (spec 13).
- Retrying a failed run, or running tests on the host (never).

## 3. Functional Requirements

1. `sandbox.py` starts `docker` with `subprocess.Popen` and the argument list, without a shell. It is the only module that imports `subprocess`. Ruff `S603`/`S607` are ignored for this file only, with a comment saying why.
2. Standard output and error are read as one stream while the process runs, not after it ends.
3. Capture keeps at most the output limit in bytes: the first part and the last part, with a marker for what was dropped. The limit is chosen at implementation and recorded in `config.py`.
4. Bytes are decoded as UTF-8 with replacement characters.
5. After the timeout (`60` seconds by default) it kills the container by name, stops the `docker` client process, then removes the container by name once more. The last step covers a container that was still being created.
6. Each cleanup command has its own short timeout.
7. Cleanup also runs on `KeyboardInterrupt` and any other exception, and the exception is then raised again.
8. If a container cannot be confirmed removed, it logs a `WARNING` with the container name and raises `SandboxError` (inferred).
9. It only ever kills or removes the name it created. It never prunes.
10. It raises `SandboxError` when `docker` is not found; when the daemon is not running or the image is missing, checked with `docker image inspect <image>` before the run (inferred); and when the run ends nonzero without the pytest session header, including a timeout with no header.
11. `SandboxError` messages are fixed wording with no host path or Docker output. No failure leads to running on the host.
12. It logs duration, exit code, timed-out flag and container name, never the output.
13. `tests/test_sandbox.py` replaces `Popen` with a fake and covers: timeout with its kill and remove order, `KeyboardInterrupt`, output over the limit, non-UTF-8 bytes, `docker` not found, daemon stopped, missing image, exit 125 without a header, failed removal, and no other module importing `subprocess`.

## 4. Non-Functional Requirements

- **Boundedness**: time, memory and cleanup are all capped.
- **Safety**: fail closed; no host fallback.
- **Privacy**: no output or host path in logs or errors.
- **Portability**: works on Windows, where pipes cannot be polled with `select`.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Endless loop**
- Given a solution that loops forever
- When the time limit passes
- Then the container is gone and the result says it timed out.

**US-2: Docker stopped**
- Given the daemon is off
- When a run is requested
- Then `SandboxError` is raised and nothing runs.

**US-3: Endless printing**
- Given a solution that prints without end
- When it runs
- Then capture stays within the limit.

## 6. Dependencies

- Specs 10 (argument list and protocol).
- Libraries: standard library.
- External: Docker for manual checks only.

## 7. Data Model and Key Entities

The captured result of one process: exit code, output text, timed-out flag. New constant: the output byte limit.

## 8. Interface Contracts

| Situation | Outcome |
|---|---|
| pytest ran and ended | A result for spec 12 |
| Time limit, header seen | A result with `timed_out` |
| Time limit, no header | `SandboxError` |
| Nonzero exit, no header | `SandboxError` |
| Client exited, container still running (or `docker kill` gave no answer) | `SandboxError` |
| Exit 0, no header | A result for spec 12, which counts nothing as passed |

`SandboxError` messages (inferred): `Docker is not available`, `the sandbox image is missing`, `the sandbox could not run`, `the sandbox could not be cleaned up`.

## 9. Edge Cases and Error Handling

- **Container startup time**: counts against the time limit.
- **Daemon dies mid-run**: no header or failed cleanup gives `SandboxError`.
- **Solution calls `os._exit(125)` after pytest starts**: a normal failing result, not a Docker error.
- **The Python process is force-killed**: cleanup cannot run. `--rm` removes the container when it ends, but a looping one stays; remove it by hand. Record in `README.md`.
- **`DOCKER_HOST` points to another machine**: the mounts would fail. Not supported.

## 10. Open Questions and Assumptions

- **Assumption**: the session header as proof that the container ran pytest. Exit code alone cannot tell a stopped Docker from a failing test.
- **Assumption**: the image check before each run.
- **Assumption**: exit codes and `docker` behavior are confirmed against `docs/sandbox.md` (spec 09) before coding.
- **Open** (roadmap question 6, resolved): 60 seconds per run.

## 11. Milestones

1. **M1** (1 h): process start and lint exception (3.3.1).
2. **M2** (2 h): timeout and removal (3.3.2).
3. **M3** (2.5 h): bounded capture (3.3.3).
4. **M4** (1 h): interrupt cleanup (3.3.4).
5. **M5** (1.5 h): Docker failure mapping (3.3.5).
