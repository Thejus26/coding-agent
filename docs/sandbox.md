# Sandbox Notes

Research notes for the Docker sandbox (`docker/Dockerfile` and specs 10–13).

Each claim names a source. **Local run** means it was tried on 2026-12-31 with Docker 29.8.1 (Docker Desktop, Linux containers) from Windows PowerShell 5.1. Web pages were read on 2026-12-31. Anything confirmed by neither is listed under [Unverified](#unverified).

## Image

- **Base image**: `python:3.10.22-slim`. The decision is `python:3.10-slim`, pinned to a patch version in `docker/Dockerfile`. (Source: spec 09; local run: `python --version` prints `3.10.22`)
- **End of life**: Python 3.10 reached end of life on 2026-10-01, so it no longer receives security fixes. Moving to a newer minor version is an open choice; the tasks would need re-checking (spec 14). (Source: https://devguide.python.org/versions/)
- **Installed packages**: `pytest==8.3.5` with `iniconfig==2.0.0`, `packaging==24.2`, `pluggy==1.5.0`, `exceptiongroup==1.2.2` and `tomli==2.2.1`, all pinned with `==`. (Source: `docker/Dockerfile`; local run: `pytest --version` prints `8.3.5`)
- **User**: `sandbox`, UID and GID `1000`, no home directory, `nologin` shell, set with `USER 1000:1000`. (Source: `docker/Dockerfile`, https://docs.docker.com/reference/dockerfile/#user; local run: `id -u` prints `1000`)
- **Working directory**: empty `/work`, owned by `1000:1000`. (Source: `docker/Dockerfile`; local run)
- **Privacy**: no project file, secret or environment variable is copied in. Only the build needs network access. (Source: `docker/Dockerfile`, spec 09)
- **Tagging**: built as `coding-agent-sandbox`; rebuilding replaces the tag. Pinning by digest (`@sha256:...`) would be stricter than a patch tag. (Source: spec 09)

## Run flags

The flags in `context/coding-standards.md` section 4.4, plus `--pull never` and `--memory-swap`.

"Reference" below is https://docs.docker.com/reference/cli/docker/container/run/.

| Flag | Purpose | Source |
|---|---|---|
| `--network none` | No networking; only the loopback interface exists. | Reference `#network` (the flag); local run: `/sys/class/net` lists only `lo` |
| `--read-only` | Root filesystem is read-only. | Reference `#read-only`; local run: writing to `/` is refused |
| `--tmpfs /tmp` | Writable in-memory `/tmp` for pytest and Python while `/` stays read-only. | Reference `#tmpfs`; local run: writing to `/tmp` works |
| `--mount type=bind,src=...,dst=...,readonly` | Mounts `solution/` and `tests/` only, read-only. See [Windows mounts](#windows-mounts). | https://docs.docker.com/engine/storage/bind-mounts/; local run: writing to the mount is refused |
| `--user 1000:1000` | Non-root UID/GID (also the image default). | https://docs.docker.com/engine/containers/run/#user |
| `--cap-drop ALL` | Drops all Linux capabilities. | https://docs.docker.com/engine/containers/run/#runtime-privilege-and-linux-capabilities; local run: `CapEff` and `CapBnd` are all zeros |
| `--security-opt no-new-privileges` | Processes cannot gain privileges. | Reference `#security-opt`; local run: `NoNewPrivs: 1` |
| `--memory 512m` | Hard memory limit. | https://docs.docker.com/engine/containers/resource_constraints/; local run: `memory.max` is `536870912` |
| `--memory-swap 512m` | Equal to `--memory`, so the container has no swap. | https://docs.docker.com/engine/containers/resource_constraints/#prevent-a-container-from-using-swap; local run: `memory.swap.max` is `0` |
| `--cpus 1` | At most one CPU. | https://docs.docker.com/engine/containers/resource_constraints/#cpu; local run: `cpu.max` is `100000 100000` |
| `--pids-limit 128` | Caps the number of processes, against fork bombs. | Reference (options table); local run: `pids.max` is `128` |
| `--pull never` | Never pulls, even if the image is missing. | Reference `#pull`; local run: missing image fails |
| `--name <unique>` | Lets the runner kill and remove this container. | Reference `#name` |
| `--rm` | Removes the container when it exits. | Reference `#rm` |
| `--log-driver none` | The daemon stores no container output; the attached client still receives it. | Local run: `tests/test_docker_sandbox.py` |

**Proxy variables.** The Docker CLI copies the `proxies` entry of its config file into new containers, including any password in the URL. `--env NAME=` for `HTTP_PROXY`, `HTTPS_PROXY`, `FTP_PROXY`, `NO_PROXY` and `ALL_PROXY`, in upper and lower case, overrides it with an empty value. (Local run on 2026-12-31 with a throwaway config: the values appeared without the overrides and were empty with them; https://docs.docker.com/engine/cli/proxy/)

Not used by design: `--privileged`, the Docker socket, and host environment variables. (Source: `context/coding-standards.md` section 4.4)

## Exit codes

**An exit code does not show who failed.** The container command's exit code is passed through, so solution code can produce any of these: `os._exit(125)` made `docker run` exit `125` (local run). The sandbox must record its own timeout, and needs other evidence (such as pytest's output) to tell a Docker failure from a program exit.

| Scenario | Exit code | Source |
|---|---|---|
| Container command exits by itself | its own code | https://docs.docker.com/engine/containers/run/#exit-status |
| Bad flag or invalid flag value | `125` | Same page; local run |
| Missing image with `--pull never` | `125` | Local run (`No such image`) |
| Docker daemon unreachable | `1`, **not** `125` | Local run, simulated with `-H` and an unused pipe; `docker build` also gave `1` |
| Command cannot be invoked | `126` | Exit status page |
| Command not found | `127` | Exit status page |
| `docker kill` | `137` | Local run |
| Out-of-memory kill of the main process | `137` | Local run |
| `docker stop` on a running Python script | `137` | Local run: Python as PID 1 did not exit on `SIGTERM`, so Docker killed it |

pytest's own codes (https://docs.pytest.org/en/stable/reference/exit-codes.html):

| Code | Meaning |
|---|---|
| `0` | All collected tests passed |
| `1` | Some tests failed |
| `2` | Interrupted (collection errors end this way) |
| `3` | Internal error |
| `4` | Command line usage error, including a `conftest.py` that fails to import |
| `5` | No tests collected |

## Windows mounts

- Passing `docker run` as an argument list (`shell=False`) needs no shell quoting, so a path with spaces stays one argument. (Source: https://docs.python.org/3/library/subprocess.html)
- A source path with spaces mounts correctly. (Local run)
- A comma breaks `--mount`, whose options are comma-separated: a path containing `, x` failed with exit `125`. (Source: https://docs.docker.com/engine/storage/bind-mounts/; local run)
- **A missing source folder does not fail here.** Docker's bind mounts page says `--mount` errors when the source does not exist, but in the local run the container started, exit `0`, and the folder was created on the host. `sandbox.py` must therefore check that `solution/` and `tests/` exist before `docker run`.

## Stopping a container

- Killing only the host `docker` client is not relied on to stop the container. Give each container a unique `--name` and act on that name. (Source: `context/coding-standards.md` section 4.4)
- On timeout: `docker kill <name>` (sends `SIGKILL`; the container exits `137`), then `docker rm -f <name>` in case `--rm` did not remove it. (Sources: https://docs.docker.com/reference/cli/docker/container/kill/, https://docs.docker.com/reference/cli/docker/container/rm/; local run)
- If the container is already gone, `docker kill` exits `1` with `No such container`, which is expected and not a sandbox failure. `docker rm -f` exits `0`. (Local run)
- Only stop or remove containers this project started, by exact name. Never prune. (Source: `context/ai-interaction.md`)

- The command inside the container is wrapped in `timeout --signal=KILL`, set 10 s above the host limit, so the run ends even if the host program has died. (Local run: `tests/test_docker_sandbox.py`)

## Isolation tests

`tests/test_docker_sandbox.py` (local run on 2026-12-31, `pytest -q -m docker`) tries the forbidden things in a real container. With `512m` memory, `1` CPU, `128` processes and a `64m` `/tmp`, the memory hog was killed (exit `137`), the process flood was refused and the other probes were blocked. No limit was changed. This shows that the limits stop these probes, not that every task fits inside them.

## Unverified

1. The exit code and message when Docker Desktop itself is stopped. Only an unreachable pipe was tried.
2. Whether killing the host `docker` client leaves the container running.
3. What `docker rm -f` reports while `--rm` is still removing the same container.
4. Whether `512m`, `1` CPU, `128` processes and a `64m` `/tmp` are enough for all 14 practice tasks (spec 14).
5. Mounting a path with other unusual characters, or on a network drive.

## Revisit when

- A task needs a package other than `pytest`.
- The end of life of Python 3.10 matters enough to move to a newer minor version.
- Spec 13 shows that the limits are too tight or do not stop a hostile test.
- We decide to pin the base image by digest.
