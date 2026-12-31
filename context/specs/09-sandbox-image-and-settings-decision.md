# 09. Sandbox Image and Settings Decision

- **Roadmap source**: `spec-roadmap.md`, Sprint 3 > Task 3.1 (subtasks 3.1.1 to 3.1.3)
- **Branch**: `feature/sandbox-image-and-settings-decision`
- **Estimate**: 4 h
- **Status**: Not started

## 1. Overview

Record which image and resource limits the sandbox uses, write `docker/Dockerfile`, and write down how Docker behaves in the cases the sandbox code must handle, in `docs/sandbox.md`.

Business value: model-written code runs only inside this image. Knowing how Docker really behaves avoids trusting a flag that does not do what it seems to.

Relation to the roadmap: first task of Sprint 3, after spec 01. Specs 10 to 14 build on the image and the notes.

## 2. Goals and Non-Goals

**Goals**
- The image and limits recorded in the context docs.
- A small, pinned, non-root image that builds.
- Researched notes on the `docker run` behavior the sandbox relies on.

**Non-goals**
- Building the `docker run` arguments (spec 10) and running containers (spec 11).
- Proving isolation (spec 13).
- Installing packages at the agent's request, or other languages (out of scope).

## 3. Functional Requirements

**Decision (subtask 3.1.1)**

1. The decided image is `python:3.10-slim`, your answer. The limits are memory `512m`, `1` CPU and `128` processes, provisional until spec 13. A different image would change only the `FROM` line, and the tasks would need re-checking (spec 14).
2. `project-overview.md` (open questions) and `project-structure.md` section 6 state the same image and limits.

**Image (subtask 3.1.2)**

3. `docker/Dockerfile` starts from a `python:3.10` slim tag pinned to a patch version, chosen at implementation (inferred).
4. It installs `pytest` and every package `pytest` needs, each pinned with `==`.
5. It creates a non-root user with a fixed numeric ID, used as the default user, and an empty `/work` directory (the path is inferred).
6. It copies no project file, secret or environment variable into the image.
7. `docker build -t coding-agent-sandbox docker/` succeeds. This is the only step that needs network access.

**Research (subtask 3.1.3)**

8. `docs/sandbox.md` (inferred) records, with sources and dates: each flag in `coding-standards.md` section 4.4; `--pull never` and `--memory-swap`; the exit codes of `docker run` for a stopped daemon, a missing image, a bad flag and a killed container; bind mounts on Windows paths with spaces; and killing and removing a container by name.
9. Anything not confirmed from official docs or by trying it is marked "unverified".

## 4. Non-Functional Requirements

- **Reproducibility**: rebuilding gives the same Python and pytest versions.
- **Least privilege**: the image adds only `pytest` to the base and runs as non-root.
- **Privacy**: the image holds nothing from this machine.
- **Honesty**: unverified claims are labeled.

## 5. User Stories

**US-1: Build the image**
- Given Docker Desktop is running
- When the build command runs
- Then the image `coding-agent-sandbox` exists.

**US-2: Run as non-root**
- Given the image
- When `id -u` runs in it
- Then the answer is not `0`.

**US-3: Docker stopped**
- Given Docker Desktop is stopped
- When the build command runs
- Then it fails with Docker's own message, and nothing falls back to the host.

## 6. Dependencies

- Specs 01 (project setup).
- Libraries: `pytest`, inside the image only.
- External: Docker Desktop with Linux containers; network access for the build.

## 7. Data Model and Key Entities

Files: `docker/Dockerfile`, `docs/sandbox.md`, edits to `project-overview.md` and `project-structure.md`.

## 8. Interface Contracts

| Command | Expected result |
|---|---|
| `docker build -t coding-agent-sandbox docker/` | exit 0 |
| `docker run --rm coding-agent-sandbox id -u` | a number other than `0` |
| `docker run --rm --network none coding-agent-sandbox python -m pytest --version` | the pinned version |

`docs/sandbox.md` headings: `Image`, `Run flags`, `Exit codes`, `Windows mounts`, `Stopping a container`, `Unverified`, `Revisit when`.

## 9. Edge Cases and Error Handling

- **Pull fails or is rate limited**: retry later; do not switch to another base without asking.
- **Image already exists under the name**: the build replaces the tag.
- **Docker set to Windows containers**: the build fails; switch to Linux containers.
- **Other images and containers on this machine**: never pruned or removed.

## 10. Open Questions and Assumptions

- **Open** (roadmap question 11): the image is decided, the limits stay provisional until spec 13.
- **Assumption**: the patch version, user ID and `/work` path.
- **Assumption**: pinning by tag is enough. Pinning by digest would be stricter.
- **Revisit when**: a task needs another package, Python 3.10 images stop being updated, or the Docker tests show the limits are wrong.

## 11. Milestones

1. **M1** (0.5 h): decision recorded (3.1.1).
2. **M2** (1.5 h): Dockerfile builds (3.1.2).
3. **M3** (2 h): `docs/sandbox.md` (3.1.3).
