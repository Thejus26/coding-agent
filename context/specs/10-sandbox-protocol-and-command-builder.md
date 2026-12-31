# 10. Sandbox Protocol and Command Builder

- **Roadmap source**: `spec-roadmap.md`, Sprint 3 > Task 3.2 (subtasks 3.2.1 to 3.2.5)
- **Branch**: `feature/sandbox-protocol-and-command-builder`
- **Estimate**: 6.5 h
- **Status**: Not started

## 1. Overview

Start `sandbox.py`: the `Sandbox` protocol and the exact `docker run` argument list that locks a test run down.

Business value: the worst failure of this project is model code reaching the host. The argument list is where that is prevented.

Relation to the roadmap: second task of Sprint 3, after specs 09 and 03. Spec 11 executes the list, spec 13 proves it, and `run_tests` (roadmap task 4.6) calls the protocol.

## 2. Goals and Non-Goals

**Goals**
- A small protocol that a fake can satisfy.
- One argument list, checked exactly by an offline test.
- pytest working on a read-only filesystem.

**Non-goals**
- Starting processes, timeouts and cleanup (spec 11).
- Parsing results (spec 12).
- Any shell or arbitrary command tool (out of scope).

## 3. Functional Requirements

1. `sandbox.py` defines the protocol `Sandbox` with `run_tests(workspace: Path) -> TestResult`. `FakeSandbox` from spec 03 satisfies it under mypy.
2. `DockerSandbox` receives the image, timeout, memory, CPU, process and output limits as constructor arguments. `sandbox.py` does not import `config`.
3. A private builder returns a list of strings that starts `docker`, `run`. No value is ever passed through a shell.
4. The list includes `--rm`, `--name`, `--network none`, `--read-only`, a size-limited `--tmpfs /tmp` (size chosen at implementation), `--user` with the non-root ID, `--cap-drop ALL`, `--security-opt no-new-privileges`, `--memory`, `--cpus` and `--pids-limit`.
5. It includes `--pull never` and `--memory-swap` equal to the memory limit (inferred).
6. It mounts only `<workspace>/solution` at `/work/solution` and `<workspace>/tests` at `/work/tests`, both `readonly`, using `--mount type=bind`.
7. It sets the working directory to `/work` and passes only these variables: `PYTHONPATH=/work/solution`, `PYTHONDONTWRITEBYTECODE=1`, `PYTHONUNBUFFERED=1` (inferred). No host variable is passed. It also sets `HTTP_PROXY`, `HTTPS_PROXY`, `FTP_PROXY`, `NO_PROXY` and `ALL_PROXY`, in upper and lower case, to empty values, because the Docker CLI otherwise copies the proxy settings in its config file into the container.
8. The command is `python -m pytest -p no:cacheprovider --color=no tests` (inferred). It does not use `-q`, so the session header is printed (spec 12 relies on it).
9. The container name is `coding-agent-` plus a random hex suffix, new for every run.
10. No list contains `--privileged`, the Docker socket or `--env-file`.
11. A mount source that is missing or unreadable, is a link or junction, is not a directory or contains a comma raises `SandboxError` before any process starts.
12. `tests/test_sandbox.py` compares the whole list with an expected list, checks two runs get different names, a path with spaces stays one argument, a comma path and a missing folder are refused, and a canary host variable appears nowhere in the list.

## 4. Non-Functional Requirements

- **Safety**: model-controlled text never becomes an argument.
- **Boundedness**: every resource limit is set; none is optional.
- **Privacy**: no host environment variable and no file outside the two folders reaches the container.
- **Isolation**: `sandbox.py` imports only the standard library, `models` and `errors`.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Build a locked-down run**
- Given a workspace
- When the builder runs
- Then the list matches the expected one exactly.

**US-2: Refuse an unsafe path**
- Given a workspace path with a comma
- When a run is requested
- Then `SandboxError` is raised and nothing starts.

**US-3: Fake in tests**
- Given `FakeSandbox`
- When code typed against `Sandbox` receives it
- Then mypy accepts it.

## 6. Dependencies

- Specs 09 (image, limits, notes), 03 (`TestResult`, `FakeSandbox`).
- Libraries: standard library.
- External: none for the offline tests.

## 7. Data Model and Key Entities

`Sandbox` protocol and `DockerSandbox` in `src/coding_agent/sandbox.py`; `tests/test_sandbox.py`.

## 8. Interface Contracts

```python
class Sandbox(Protocol):
    def run_tests(self, workspace: Path) -> TestResult: ...
```

Shape of the list, with example values:

```
docker run --rm --pull never --name coding-agent-<hex>
  --network none --read-only --tmpfs /tmp:rw,size=<chosen>
  --user <uid>:<gid> --cap-drop ALL --security-opt no-new-privileges
  --memory 512m --memory-swap 512m --cpus 1 --pids-limit 128
  --mount type=bind,source=<ws>/solution,target=/work/solution,readonly
  --mount type=bind,source=<ws>/tests,target=/work/tests,readonly
  --workdir /work --env PYTHONPATH=/work/solution
  --env PYTHONDONTWRITEBYTECODE=1 --env PYTHONUNBUFFERED=1
  --env HTTP_PROXY= --env http_proxy= ... (same for HTTPS, FTP, NO and ALL)
  coding-agent-sandbox
  python -m pytest -p no:cacheprovider --color=no tests
```

Errors: `SandboxError`.

## 9. Edge Cases and Error Handling

- **Project path with spaces** (this one has two): handled by the argument list.
- **A task whose tests need another file**, such as `conftest.py`: not copied into the workspace, so not available.
- **`/tmp` use counts against the memory limit**: expected.
- **A solution file named like a standard module**: it can shadow it inside the container only.

## 10. Open Questions and Assumptions

- **Assumption**: this confirms the `run_tests(workspace)` signature that spec 03 assumed.
- **Assumption**: container paths, environment variables, pytest flags and the name prefix.
- **Open** (roadmap question 11): the limit values may change after spec 13.

## 11. Milestones

1. **M1** (1 h): protocol and fake check (3.2.1).
2. **M2** (2 h): core argument list (3.2.2).
3. **M3** (1 h): pull, swap and removal flags (3.2.3).
4. **M4** (1.5 h): pytest on a read-only filesystem (3.2.4).
5. **M5** (1 h): mount source refusals (3.2.5).
