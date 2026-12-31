"""Sandbox protocol and Docker command builder for isolated test execution."""

from __future__ import annotations

import logging
import os
import re
import secrets
import stat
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

logger = logging.getLogger(__name__)


class Sandbox(Protocol):
    """Interface for running a task's test suite in an isolated environment."""

    def run_tests(self, workspace: Path) -> TestResult:
        """Run tests for the given workspace and return the parsed result."""
        ...


class DockerSandbox:
    """Builds the locked-down ``docker run`` command for running task tests.

    Process execution, timeouts, and cleanup are implemented separately; this
    class validates mount sources and never executes code on the host.
    """

    def __init__(
        self,
        *,
        image: str,
        timeout_seconds: int,
        memory: str,
        cpus: int,
        pids_limit: int,
        output_limit_chars: int,
    ) -> None:
        """Store the limits, refusing any value that would disable or bypass one."""
        if not image or image.startswith("-"):
            raise SandboxError("Sandbox image name is invalid.")
        if _MEMORY_PATTERN.fullmatch(memory) is None:
            raise SandboxError("Sandbox memory limit is invalid.")
        if min(timeout_seconds, cpus, pids_limit, output_limit_chars) < 1:
            raise SandboxError("Sandbox limits must be positive.")
        self.image = image
        self.timeout_seconds = timeout_seconds
        self.memory = memory
        self.cpus = cpus
        self.pids_limit = pids_limit
        self.output_limit_chars = output_limit_chars

    def run_tests(self, workspace: Path) -> TestResult:
        """Validate mount sources and build the command; fails closed until execution exists."""
        self._build_command(workspace)
        raise SandboxError("Docker sandbox execution is not implemented yet.")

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
            "python",
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "--color=no",
            "tests",
        ]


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


def _refuse(label: str, message: str) -> SandboxError:
    """Log a refused mount without its path and return the error to raise."""
    logger.warning("Refused sandbox mount: %s", label)
    return SandboxError(message)
