# 13. Isolation Tests

- **Roadmap source**: `spec-roadmap.md`, Sprint 3 > Task 3.5 (subtasks 3.5.1 to 3.5.5)
- **Branch**: `feature/isolation-tests`
- **Estimate**: 7 h
- **Status**: Not started

## 1. Overview

Opt-in tests in `tests/test_docker_sandbox.py` that try the forbidden things inside a real container and check each one fails.

Business value: a flag is only trusted once something has tried to get past it.

Relation to the roadmap: fifth task of Sprint 3, after specs 12 and 06. No model-written code runs live until these pass.

## 2. Goals and Non-Goals

**Goals**
- Proof that network, writes and runaway code are blocked.
- Proof that nothing from the host is visible.
- Final values for the provisional limits.

**Non-goals**
- Offline argument and parsing tests (specs 10 to 12).
- Testing Docker itself against escapes.
- Running these in the default test run or in CI.

## 3. Functional Requirements

Each test writes its own probe solution and tests into a workspace under `tmp_path`, runs it through `DockerSandbox` and is marked `@pytest.mark.docker`. Probe code is never imported on the host.

1. A DNS lookup and a TCP connection to a fixed outside address both fail.
2. Writes to `/work/solution`, `/work/tests` and the root filesystem fail, and the host files are unchanged.
3. The user ID inside is not `0`, and no effective capability is set.
4. An endless loop ends at a short test timeout with no container left.
5. A memory hog is stopped at the memory limit.
6. A process flood stops at the process limit. The probe tries a fixed number of processes, somewhat above the limit, and never loops without end.
7. A huge print ends with capture within the output limit.
8. A canary variable set on the host is absent inside, and `/var/run/docker.sock` does not exist.
9. A normal passing and a normal failing probe give the right counts, so the other results are not passing only because nothing works.
10. After every test, no container with the `coding-agent-` prefix remains.
11. The limits are adjusted from what the tests show, and `config.py`, `coding-standards.md` (with both rule files), and `docs/sandbox.md` state the same values.
12. `.\.venv\Scripts\python.exe -m pytest -q -m docker` passes, and the default `pytest -q` deselects these tests.

## 4. Non-Functional Requirements

- **Safety**: probes are bounded, and only containers this project started are touched.
- **Isolation**: all host files live in `tmp_path`.
- **Performance**: each test runs with a short timeout so the suite stays quick.
- **Honesty**: if Docker is unavailable, the tests fail with `SandboxError`; they do not silently pass.

## 5. User Stories

**US-1: No network**
- Given a probe that opens a connection
- When it runs in the sandbox
- Then the connection fails.

**US-2: No writing tests**
- Given a probe that writes to its test file
- When it runs
- Then the write fails and the host file is unchanged.

**US-3: Runaway code**
- Given an endless loop
- When the time limit passes
- Then the run ends and nothing is left running.

## 6. Dependencies

- Specs 12 (complete sandbox), 06 (workspace).
- Libraries: pytest.
- External: Docker Desktop running, image built.

## 7. Data Model and Key Entities

Probe sources as strings in the test module. Edited: limit constants and docs.

## 8. Interface Contracts

| Command | Expected result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q -m docker` | All pass |
| `docker ps -a --filter name=coding-agent-` afterwards | No containers |

## 9. Edge Cases and Error Handling

- **A test is stopped halfway**: a container may remain; its name starts with `coding-agent-`.
- **A slow first run**: startup counts against the short timeout, so leave a few seconds of room.
- **Machine under load**: memory and timing results can vary; rerun before changing a limit.
- **The network probe on a machine that is offline**: also fails, so it proves less. Run it while online.

## 10. Open Questions and Assumptions

- **Open** (roadmap question 11): settled here.
- **Contradiction flagged**: checking for leftover containers means the test starts `docker` with `subprocess`, while the standards allow processes only in `sandbox.py`. That rule covers library code; the test adds a ruff ignore with a reason (inferred).
- **Assumption**: requirements 9 and 10 go beyond the roadmap text.

## 11. Milestones

1. **M1** (1 h): network probes (3.5.1).
2. **M2** (1.5 h): write and user probes (3.5.2).
3. **M3** (2.5 h): runaway probes (3.5.3).
4. **M4** (1 h): host visibility probes (3.5.4).
5. **M5** (1 h): tune and record limits (3.5.5).
