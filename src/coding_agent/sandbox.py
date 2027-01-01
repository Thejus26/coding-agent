"""Sandbox protocol and Docker runner for isolated test execution."""

from __future__ import annotations

import logging
import os
import re
import secrets
import stat
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from coding_agent.errors import SandboxError
from coding_agent.models import TestResult

_TMPFS_SIZE = "64m"
_CONTAINER_USER = "1000:1000"
_MEMORY_PATTERN = re.compile(r"[1-9][0-9]*[bkmg]?")
# The Docker CLI copies the proxies in its config file into every new container,
# credentials included. An explicit empty value on the command line overrides them.
_PROXY_VARIABLES = ("HTTP_PROXY", "HTTPS_PROXY", "FTP_PROXY", "NO_PROXY", "ALL_PROXY")

_POLL_INTERVAL_SECONDS = 0.05
_CHECK_TIMEOUT_SECONDS = 10.0
_CLEANUP_TIMEOUT_SECONDS = 10.0
_READ_CHUNK_BYTES = 4096
# The in-container limit fires this long after the host one, so the host stays primary.
_CONTAINER_TIMEOUT_MARGIN_SECONDS = 10
_READ_JOIN_TIMEOUT_SECONDS = 2.0
# `--rm` removes a container asynchronously, so one check can be too early.
_REMOVAL_ATTEMPTS = 5
_REMOVAL_RETRY_SECONDS = 0.5
_CLEANUP_DEADLINE_SECONDS = 30.0
_MIN_CLIENT_WAIT_SECONDS = 0.1
_TRUNCATION_MARKER = b"\n... [output truncated] ...\n"
_SESSION_HEADER_RE = re.compile(r"^=+ test session starts =+", re.MULTILINE)
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
# Literal single spaces: overlapping \s+ groups backtrack badly on output the tests control.
_SUMMARY_LINE_RE = re.compile(
    r"^=+ ([^\n]*?) in [0-9]+(?:\.[0-9]+)?s(?: \([^()\n]*\))? =+$",
    re.MULTILINE,
)
# Bounded digits: int() raises ValueError on a very long digit string.
_COUNT_ITEM_RE = re.compile(r"\b([0-9]{1,9}) (passed|failed|errors?|skipped)\b")
_TIMEOUT_STOP_LINE = "[sandbox stopped: test run timed out]"
_KILLED_STOP_LINE = "[sandbox stopped: process was killed (exit code 137)]"

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class _ProcessResult:
    """Raw bounded output and exit status from a single sandbox process run."""

    exit_code: int
    output: str
    timed_out: bool


class _BoundedOutputBuffer:
    """Retains at most ``limit_bytes`` of a byte stream (head + marker + tail)."""

    def __init__(self, limit_bytes: int) -> None:
        self._limit = limit_bytes
        self._marker = _TRUNCATION_MARKER if len(_TRUNCATION_MARKER) < limit_bytes else b""
        available = limit_bytes - len(self._marker)
        self._head_limit = (available + 1) // 2
        self._tail_limit = available - self._head_limit
        self._head = bytearray()
        self._tail = bytearray()
        self._truncated = False
        self.read_failed = False
        self._lock = threading.Lock()

    @property
    def truncated(self) -> bool:
        """Whether any output was dropped."""
        return self._truncated

    def mark_read_failed(self) -> None:
        """Record that the output stream broke, so the captured text is incomplete."""
        self.read_failed = True

    def append(self, chunk: bytes) -> None:
        """Append bytes while keeping total retained size within ``limit_bytes``."""
        if not chunk:
            return
        with self._lock:
            self._append_locked(chunk)

    def _append_locked(self, chunk: bytes) -> None:
        if not self._truncated and len(self._head) + len(chunk) <= self._limit:
            self._head.extend(chunk)
            return

        if not self._truncated:
            self._truncated = True
            existing = bytes(self._head) + chunk
            del self._head[:]
            self._head.extend(existing[: self._head_limit])
            remainder = existing[self._head_limit :]
            if self._tail_limit > 0:
                self._tail.extend(remainder[-self._tail_limit :])
            return

        if self._tail_limit > 0:
            self._tail.extend(chunk)
            if len(self._tail) > self._tail_limit:
                del self._tail[: len(self._tail) - self._tail_limit]

    def decode(self) -> str:
        """Decode the retained bytes as UTF-8, replacing invalid sequences."""
        with self._lock:
            combined = bytes(self._head)
            if self._truncated:
                combined += self._marker + bytes(self._tail)
        return combined.decode("utf-8", errors="replace")


class Sandbox(Protocol):
    """Interface for running a task's test suite in an isolated environment."""

    def run_tests(self, workspace: Path) -> TestResult:
        """Run tests for the given workspace and return the parsed result."""
        ...


class DockerSandbox:
    """Builds and runs the locked-down ``docker run`` command for task tests.

    Never executes solution code on the host. Any Docker failure or unconfirmed
    container cleanup raises ``SandboxError`` with a fixed message.
    """

    def __init__(
        self,
        *,
        image: str,
        timeout_seconds: int,
        memory: str,
        cpus: int,
        pids_limit: int,
        output_limit_bytes: int,
    ) -> None:
        """Store the limits, refusing any value that would disable or bypass one."""
        if not image or image.startswith("-"):
            raise SandboxError("Sandbox image name is invalid.")
        if _MEMORY_PATTERN.fullmatch(memory) is None:
            raise SandboxError("Sandbox memory limit is invalid.")
        if min(timeout_seconds, cpus, pids_limit, output_limit_bytes) < 1:
            raise SandboxError("Sandbox limits must be positive.")
        self.image = image
        self.timeout_seconds = timeout_seconds
        self.memory = memory
        self.cpus = cpus
        self.pids_limit = pids_limit
        self.output_limit_bytes = output_limit_bytes

    def run_tests(self, workspace: Path) -> TestResult:
        """Validate mounts, verify Docker/image, run tests with timeout, and clean up."""
        cmd = self._build_command(workspace)
        container_name = cmd[cmd.index("--name") + 1]
        self._check_docker_ready(container_name)

        started = time.monotonic()
        result: _ProcessResult | None = None
        try:
            result = self._run_process(cmd, container_name)
        finally:
            logger.info(
                "Sandbox run finished: container=%s exit_code=%s timed_out=%s duration=%.3fs",
                container_name,
                None if result is None else result.exit_code,
                None if result is None else result.timed_out,
                time.monotonic() - started,
            )

        cleaned = _clean_output(result.output)
        header = _SESSION_HEADER_RE.search(cleaned)
        if header is None and (result.exit_code != 0 or result.timed_out):
            raise _failure(
                "the sandbox could not run", container_name, result.exit_code, result.timed_out
            )

        # Anything before the header came from the docker client and may name host paths.
        output = cleaned if header is None else cleaned[header.start() :]
        # A timed-out run never reached a real summary, so any match in it is not evidence.
        counts = (0, 0, 0, 0) if result.timed_out else _parse_counts(output)
        passed, failed, errors, skipped = counts
        stop_line: str | None = None
        if result.timed_out:
            stop_line = _TIMEOUT_STOP_LINE
        elif result.exit_code == 137:
            stop_line = _KILLED_STOP_LINE
        if stop_line is not None:
            separator = "\n" if output and not output.endswith("\n") else ""
            output = f"{output}{separator}{stop_line}"

        return TestResult(
            exit_code=result.exit_code,
            passed=passed,
            failed=failed,
            errors=errors,
            skipped=skipped,
            timed_out=result.timed_out,
            output=output,
        )

    def _check_docker_ready(self, container_name: str) -> None:
        """Verify Docker CLI/daemon availability and that the sandbox image exists."""
        inspect_ok: bool | None = None
        try:
            proc = subprocess.run(
                ["docker", "image", "inspect", self.image],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=_CHECK_TIMEOUT_SECONDS,
                check=False,
            )
            inspect_ok = proc.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            inspect_ok = None

        if inspect_ok is None:
            raise _failure("Docker is not available", container_name)
        if inspect_ok:
            return

        daemon_ok = False
        try:
            version_proc = subprocess.run(
                ["docker", "version"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=_CHECK_TIMEOUT_SECONDS,
                check=False,
            )
            daemon_ok = version_proc.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            daemon_ok = False

        if not daemon_ok:
            raise _failure("Docker is not available", container_name)
        raise _failure("the sandbox image is missing", container_name)

    def _run_process(self, cmd: list[str], container_name: str) -> _ProcessResult:
        """Start ``cmd``, capture bounded output, enforce timeout, and guarantee cleanup."""
        buffer = _BoundedOutputBuffer(self.output_limit_bytes)
        proc: subprocess.Popen[bytes] | None = None
        reader: threading.Thread | None = None
        timed_out = False
        removed = True
        outlived_client = False
        interrupt: KeyboardInterrupt | None = None

        # One handler covers everything from process start to confirmed removal, so no
        # failure or interrupt in between can skip the cleanup.
        try:
            try:
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            except OSError:
                pass  # Raised below, so the host path in the OSError is not attached.

            if proc is not None:
                reader = threading.Thread(target=_drain_stdout, args=(proc, buffer), daemon=True)
                reader.start()
                timed_out = self._wait(proc)
                if timed_out:
                    logger.warning("Sandbox run timed out: container=%s", container_name)
                    removed, interrupt = _ensure_removed(container_name, proc)
                elif not _confirm_removed(container_name):
                    # The client exited but the container is still there. Unless the
                    # kill is refused, assume it was running: the exit code is then
                    # not the tests'. No answer counts as running.
                    kill = _run_quiet(["docker", "kill", container_name])
                    outlived_client = kill is None or kill.returncode == 0
                    removed, interrupt = _ensure_removed(container_name, proc)
        except BaseException as exc:
            _, again = _ensure_removed(container_name, proc)
            _join_reader(reader)
            if again is not None:
                raise again from None
            if isinstance(exc, Exception):
                # Anything else would reach the model as an ordinary tool error and the
                # run would carry on, possibly beside a container that is still there.
                logger.warning("Sandbox run broke: error=%s", type(exc).__name__)
                raise _failure("the sandbox could not run", container_name) from None
            raise

        # Raised here, outside the handler, so a finished cleanup is not repeated.
        if interrupt is not None:
            _join_reader(reader)
            raise interrupt

        if proc is None:
            raise _failure("Docker is not available", container_name)

        _join_reader(reader)
        if buffer.truncated:
            logger.warning("Sandbox output truncated: container=%s", container_name)
        exit_code = proc.returncode if proc.returncode is not None else -1
        if not removed:
            raise _failure(
                "the sandbox could not be cleaned up", container_name, exit_code, timed_out
            )
        if outlived_client:
            raise _failure("the sandbox could not run", container_name, exit_code, timed_out)
        if buffer.read_failed:
            # A lost summary line would grade a correct solution as failed.
            raise _failure(
                "the sandbox output could not be read", container_name, exit_code, timed_out
            )
        return _ProcessResult(exit_code=exit_code, output=buffer.decode(), timed_out=timed_out)

    def _wait(self, proc: subprocess.Popen[bytes]) -> bool:
        """Wait in short slices for ``proc`` to exit; return True if the time limit passed."""
        deadline = time.monotonic() + self.timeout_seconds
        while proc.poll() is None:
            if time.monotonic() >= deadline:
                return True
            time.sleep(_POLL_INTERVAL_SECONDS)
        return False

    def _build_command(self, workspace: Path) -> list[str]:
        """Build the exact ``docker run`` argv list for ``workspace``."""
        solution_source = _validate_mount_dir(workspace / "solution", "solution")
        tests_source = _validate_mount_dir(workspace / "tests", "tests")
        container_name = f"coding-agent-{secrets.token_hex(6)}"
        proxy_overrides = [
            item
            for name in _PROXY_VARIABLES
            for variable in (name, name.lower())
            for item in ("--env", f"{variable}=")
        ]

        return [
            "docker",
            "run",
            "--rm",
            "--pull",
            "never",
            "--name",
            container_name,
            # The client still receives attached output; the daemon stores none of it,
            # so a flood of output cannot fill the Docker disk.
            "--log-driver",
            "none",
            "--network",
            "none",
            "--read-only",
            "--tmpfs",
            f"/tmp:rw,size={_TMPFS_SIZE}",  # noqa: S108
            "--user",
            _CONTAINER_USER,
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
            "--memory",
            self.memory,
            "--memory-swap",
            self.memory,
            "--cpus",
            str(self.cpus),
            "--pids-limit",
            str(self.pids_limit),
            "--mount",
            f"type=bind,source={solution_source},target=/work/solution,readonly",
            "--mount",
            f"type=bind,source={tests_source},target=/work/tests,readonly",
            "--workdir",
            "/work",
            "--env",
            "PYTHONPATH=/work/solution",
            "--env",
            "PYTHONDONTWRITEBYTECODE=1",
            "--env",
            "PYTHONUNBUFFERED=1",
            *proxy_overrides,
            self.image,
            # Ends the run even if this process dies and never kills the container.
            "timeout",
            "--signal=KILL",
            str(self.timeout_seconds + _CONTAINER_TIMEOUT_MARGIN_SECONDS),
            "python",
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "--color=no",
            "tests",
        ]


def _drain_stdout(proc: subprocess.Popen[bytes], buffer: _BoundedOutputBuffer) -> None:
    """Read merged stdout/stderr from ``proc`` into ``buffer`` until EOF."""
    stream = proc.stdout
    if stream is None:
        return
    # read1 returns what is available; read would wait for a full chunk or EOF.
    read = getattr(stream, "read1", stream.read)
    try:
        while True:
            chunk = read(_READ_CHUNK_BYTES)
            if not chunk:
                break
            buffer.append(chunk)
    except OSError as exc:
        # Type name only: the message of an OSError can hold a host path.
        logger.warning("Sandbox output read failed: error=%s", type(exc).__name__)
        buffer.mark_read_failed()
    finally:
        try:
            stream.close()
        except OSError:
            pass


def _join_reader(reader: threading.Thread | None) -> None:
    """Wait briefly for the output reader, warning if the pipe is still open."""
    if reader is None or reader.ident is None:  # never started
        return
    reader.join(timeout=_READ_JOIN_TIMEOUT_SECONDS)
    if reader.is_alive():
        logger.warning("Sandbox output reader did not finish; output may be incomplete")


def _ensure_removed(
    container_name: str, proc: subprocess.Popen[bytes] | None
) -> tuple[bool, KeyboardInterrupt | None]:
    """Remove the container, finishing the job even if Ctrl+C is pressed meanwhile.

    One deadline covers every restart, so a hung daemon cannot hold the program.
    Returns whether removal is confirmed, and any interrupt for the caller to raise.
    """
    deadline = time.monotonic() + _CLEANUP_DEADLINE_SECONDS
    interrupt: KeyboardInterrupt | None = None
    while True:
        try:
            removed = _remove_container(container_name, proc, deadline)
            break
        except KeyboardInterrupt as exc:
            interrupt = exc  # Start over; the deadline still applies.
    if not removed:
        logger.warning("Failed to confirm removal of sandbox container: %s", container_name)
    return removed, interrupt


def _remove_container(
    container_name: str, proc: subprocess.Popen[bytes] | None, deadline: float
) -> bool:
    """Kill the container, stop the client, then force-remove until removal is confirmed."""
    _run_quiet(["docker", "kill", container_name], deadline=deadline)
    if proc is not None:
        _stop_client_process(proc, deadline)
    for attempt in range(_REMOVAL_ATTEMPTS):
        if time.monotonic() >= deadline:
            break
        if attempt:
            time.sleep(_REMOVAL_RETRY_SECONDS)
        _run_quiet(["docker", "rm", "-f", container_name], deadline=deadline)
        if _confirm_removed(container_name, deadline=deadline):
            return True
    return False


def _time_left(deadline: float | None) -> float:
    """Return the timeout for one cleanup step, never past ``deadline``."""
    if deadline is None:
        return _CLEANUP_TIMEOUT_SECONDS
    return min(_CLEANUP_TIMEOUT_SECONDS, deadline - time.monotonic())


def _stop_client_process(proc: subprocess.Popen[bytes], deadline: float) -> None:
    """Stop the local ``docker run`` client process if it is still running."""
    if proc.poll() is not None:
        return
    for stop in (proc.terminate, proc.kill):
        try:
            stop()
        except OSError:
            pass
        try:
            proc.wait(timeout=max(_time_left(deadline), _MIN_CLIENT_WAIT_SECONDS))
            return
        except subprocess.TimeoutExpired:
            pass


def _run_quiet(
    cmd: list[str], *, deadline: float | None = None, capture: bool = False
) -> subprocess.CompletedProcess[bytes] | None:
    """Run a short cleanup/check command; None means it gave no answer.

    Output is captured only when needed, because a pipe makes Windows start a thread.
    """
    timeout = _time_left(deadline)
    if timeout <= 0:
        return None
    try:
        return subprocess.run(
            cmd,
            stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
            check=False,
            # Windows only: keeps a console Ctrl+C from killing the cleanup command.
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        return None


def _confirm_removed(container_name: str, *, deadline: float | None = None) -> bool:
    """Return True only when Docker confirms no container has ``container_name``."""
    check = _run_quiet(
        [
            "docker",
            "ps",
            "-a",
            "--filter",
            f"name=^/{container_name}$",
            "--format",
            "{{.Names}}",
        ],
        deadline=deadline,
        capture=True,
    )
    if check is None or check.returncode != 0:
        return False
    names = check.stdout.decode("utf-8", errors="replace").splitlines()
    return container_name not in (line.strip() for line in names)


def _validate_mount_dir(path: Path, label: str) -> str:
    """Validate a bind-mount directory and return its absolute string path.

    Docker does not reliably fail on missing mount sources across platforms, so
    we validate before starting any process and omit host paths from errors.
    """
    absolute = path.absolute()
    info: os.stat_result | None = None
    try:
        info = absolute.lstat()
    except OSError:
        pass
    # Raised outside the except block so the OSError, which holds the host path,
    # is not attached as context.
    if info is None:
        raise _refuse(label, f"Sandbox mount directory '{label}' is missing or unreadable.")
    # A link or junction would mount whatever it points at.
    attributes = getattr(info, "st_file_attributes", 0)
    if stat.S_ISLNK(info.st_mode) or attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise _refuse(label, f"Sandbox mount path '{label}' must not be a link.")
    if not stat.S_ISDIR(info.st_mode):
        raise _refuse(label, f"Sandbox mount path '{label}' is not a directory.")
    source = str(absolute)
    if "," in source:
        raise _refuse(label, f"Sandbox mount path '{label}' must not contain a comma.")
    return source


def _failure(
    message: str,
    container_name: str,
    exit_code: int | None = None,
    timed_out: bool | None = None,
) -> SandboxError:
    """Log why a run failed, without its output, and return the error to raise."""
    logger.warning(
        "Sandbox run failed: %s: container=%s exit_code=%s timed_out=%s",
        message,
        container_name,
        exit_code,
        timed_out,
    )
    return SandboxError(message)


def _refuse(label: str, message: str) -> SandboxError:
    """Log a refused mount without its path and return the error to raise."""
    logger.warning("Refused sandbox mount: %s", label)
    return SandboxError(message)


def _clean_output(output: str) -> str:
    """Remove control characters (keeping newlines and tabs), then remove '/work/'."""
    return _CONTROL_CHARS_RE.sub("", output).replace("/work/", "")


def _parse_counts(output: str) -> tuple[int, int, int, int]:
    """Parse (passed, failed, errors, skipped) from the last pytest summary line."""
    matches = _SUMMARY_LINE_RE.findall(output)
    if not matches:
        return (0, 0, 0, 0)

    passed = 0
    failed = 0
    errors = 0
    skipped = 0
    for count_text, label in _COUNT_ITEM_RE.findall(matches[-1]):
        count = int(count_text)
        if label == "passed":
            passed += count
        elif label == "failed":
            failed += count
        elif label in ("error", "errors"):
            errors += count
        elif label == "skipped":
            skipped += count
    return (passed, failed, errors, skipped)
