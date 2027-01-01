"""Offline unit tests for the Sandbox protocol and DockerSandbox command builder."""

from __future__ import annotations

import io
import logging
import os
import re
import subprocess
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any

import pytest

from coding_agent.errors import SandboxError
from coding_agent.models import TestResult
from coding_agent.sandbox import (
    _SESSION_HEADER_RE,
    DockerSandbox,
    Sandbox,
    _BoundedOutputBuffer,
)
from tests.fakes import FakeSandbox

if sys.platform == "win32":
    import _winapi


def _make_workspace(base: Path, name: str = "ws") -> Path:
    ws = base / name
    (ws / "solution").mkdir(parents=True)
    (ws / "tests").mkdir(parents=True)
    return ws


def _make_sandbox(
    *,
    image: str = "coding-agent-sandbox",
    timeout_seconds: int = 30,
    memory: str = "512m",
    cpus: int = 1,
    pids_limit: int = 128,
    output_limit_bytes: int = 20_000,
) -> DockerSandbox:
    return DockerSandbox(
        image=image,
        timeout_seconds=timeout_seconds,
        memory=memory,
        cpus=cpus,
        pids_limit=pids_limit,
        output_limit_bytes=output_limit_bytes,
    )


def test_build_command_exact_list(tmp_path: Path) -> None:
    ws = _make_workspace(tmp_path)
    sandbox = _make_sandbox()

    cmd = sandbox._build_command(ws)

    assert re.fullmatch(r"coding-agent-[0-9a-f]{12}", cmd[6]) is not None
    expected = [
        "docker",
        "run",
        "--rm",
        "--pull",
        "never",
        "--name",
        cmd[6],
        "--log-driver",
        "none",
        "--network",
        "none",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,size=64m",  # noqa: S108
        "--user",
        "1000:1000",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges",
        "--memory",
        "512m",
        "--memory-swap",
        "512m",
        "--cpus",
        "1",
        "--pids-limit",
        "128",
        "--mount",
        f"type=bind,source={(ws / 'solution').absolute()},target=/work/solution,readonly",
        "--mount",
        f"type=bind,source={(ws / 'tests').absolute()},target=/work/tests,readonly",
        "--workdir",
        "/work",
        "--env",
        "PYTHONPATH=/work/solution",
        "--env",
        "PYTHONDONTWRITEBYTECODE=1",
        "--env",
        "PYTHONUNBUFFERED=1",
        "--env",
        "HTTP_PROXY=",
        "--env",
        "http_proxy=",
        "--env",
        "HTTPS_PROXY=",
        "--env",
        "https_proxy=",
        "--env",
        "FTP_PROXY=",
        "--env",
        "ftp_proxy=",
        "--env",
        "NO_PROXY=",
        "--env",
        "no_proxy=",
        "--env",
        "ALL_PROXY=",
        "--env",
        "all_proxy=",
        "coding-agent-sandbox",
        "timeout",
        "--signal=KILL",
        "40",
        "python",
        "-m",
        "pytest",
        "-p",
        "no:cacheprovider",
        "--color=no",
        "tests",
    ]
    assert cmd == expected


def test_build_command_unique_container_names(tmp_path: Path) -> None:
    ws = _make_workspace(tmp_path)
    sandbox = _make_sandbox()

    first = sandbox._build_command(ws)
    second = sandbox._build_command(ws)

    assert first[6] != second[6]


def test_build_command_workspace_with_spaces(tmp_path: Path) -> None:
    ws = _make_workspace(tmp_path, name="my task workspace")
    sandbox = _make_sandbox()

    cmd = sandbox._build_command(ws)

    assert cmd[29] == (
        f"type=bind,source={(ws / 'solution').absolute()},target=/work/solution,readonly"
    )
    assert cmd[31] == f"type=bind,source={(ws / 'tests').absolute()},target=/work/tests,readonly"


def _assert_refused(sandbox: DockerSandbox, workspace: Path, message: str) -> None:
    with pytest.raises(SandboxError) as exc_info:
        sandbox._build_command(workspace)
    assert str(exc_info.value) == message
    assert exc_info.value.__cause__ is None
    assert exc_info.value.__context__ is None


def test_build_command_uses_constructor_values(tmp_path: Path) -> None:
    ws = _make_workspace(tmp_path)
    sandbox = _make_sandbox(image="other:1", memory="256m", cpus=3, pids_limit=7)

    cmd = sandbox._build_command(ws)

    assert cmd[cmd.index("--memory") + 1] == "256m"
    assert cmd[cmd.index("--memory-swap") + 1] == "256m"
    assert cmd[cmd.index("--cpus") + 1] == "3"
    assert cmd[cmd.index("--pids-limit") + 1] == "7"
    assert cmd[cmd.index("timeout") - 1] == "other:1"
    assert sandbox.timeout_seconds == 30
    assert sandbox.output_limit_bytes == 20_000


def test_build_command_makes_relative_workspace_absolute(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _make_workspace(tmp_path)
    monkeypatch.chdir(tmp_path)

    cmd = _make_sandbox()._build_command(Path("ws"))

    for name in ("solution", "tests"):
        source = Path.cwd() / "ws" / name
        assert f"type=bind,source={source},target=/work/{name},readonly" in cmd


def test_build_command_rejects_comma_in_path(tmp_path: Path) -> None:
    ws = _make_workspace(tmp_path, name="bad,workspace")

    _assert_refused(_make_sandbox(), ws, "Sandbox mount path 'solution' must not contain a comma.")


@pytest.mark.parametrize(("present", "missing"), [("tests", "solution"), ("solution", "tests")])
def test_build_command_rejects_missing_dir(tmp_path: Path, present: str, missing: str) -> None:
    ws = tmp_path / "ws"
    (ws / present).mkdir(parents=True)

    _assert_refused(
        _make_sandbox(), ws, f"Sandbox mount directory '{missing}' is missing or unreadable."
    )


def test_build_command_rejects_file_in_place_of_dir(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    (ws / "solution").mkdir(parents=True)
    (ws / "tests").write_text("not a dir", encoding="utf-8")

    _assert_refused(_make_sandbox(), ws, "Sandbox mount path 'tests' is not a directory.")


def test_build_command_rejects_linked_mount_dir(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    (ws / "tests").mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    link = ws / "solution"
    if sys.platform == "win32":
        _winapi.CreateJunction(str(outside), str(link))
    else:
        link.symlink_to(outside, target_is_directory=True)

    try:
        _assert_refused(_make_sandbox(), ws, "Sandbox mount path 'solution' must not be a link.")
    finally:
        # Remove the link itself, never what it points at.
        if sys.platform == "win32":
            link.rmdir()
        else:
            link.unlink()


def test_build_command_wraps_os_errors(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ws = _make_workspace(tmp_path)

    def deny(self: Path) -> None:
        raise PermissionError(13, "denied", str(self))

    monkeypatch.setattr(Path, "lstat", deny)

    _assert_refused(
        _make_sandbox(), ws, "Sandbox mount directory 'solution' is missing or unreadable."
    )


def test_refused_mount_is_logged_without_path(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING), pytest.raises(SandboxError):
        _make_sandbox()._build_command(tmp_path / "absent")

    assert [r.getMessage() for r in caplog.records] == ["Refused sandbox mount: solution"]


@pytest.mark.parametrize(
    "overrides",
    [
        {"image": ""},
        {"image": "--privileged"},
        {"memory": "0"},
        {"memory": ""},
        {"cpus": 0},
        {"pids_limit": -1},
        {"timeout_seconds": 0},
        {"output_limit_bytes": 0},
    ],
)
def test_constructor_rejects_unsafe_values(overrides: dict[str, Any]) -> None:
    with pytest.raises(SandboxError):
        _make_sandbox(**overrides)


def test_build_command_does_not_leak_host_env_or_unsafe_flags(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    canary_name = "CODING_AGENT_CANARY_KEY"
    canary_value = "super-secret-canary-value-12345"
    monkeypatch.setenv(canary_name, canary_value)

    ws = _make_workspace(tmp_path)
    cmd = _make_sandbox()._build_command(ws)

    joined = "\n".join(cmd)
    assert canary_name not in joined
    assert canary_value not in joined
    assert "--privileged" not in joined
    assert "docker.sock" not in joined
    assert "--env-file" not in joined


def test_run_tests_bad_mount_never_starts_a_process(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    started: list[object] = []

    def record(*args: object, **kwargs: object) -> None:
        started.append(args)
        raise AssertionError("no process may start")

    monkeypatch.setattr(subprocess, "Popen", record)
    monkeypatch.setattr(subprocess, "run", record)
    sandbox = _make_sandbox()

    with pytest.raises(SandboxError, match="comma"):
        sandbox.run_tests(_make_workspace(tmp_path, name="bad,workspace"))
    assert started == []


class _FakePopen:
    """Minimal fake ``subprocess.Popen`` for offline sandbox tests."""

    def __init__(
        self,
        *,
        output: bytes = (
            b"============================= test session starts ==============================\n"
        ),
        exit_code: int | None = 0,
        calls: list[str] | None = None,
    ) -> None:
        self.stdout = io.BytesIO(output)
        self.returncode: int | None = exit_code
        self._calls = calls if calls is not None else []
        self._polls = 0

    def poll(self) -> int | None:
        self._polls += 1
        return self.returncode

    def terminate(self) -> None:
        self._calls.append("stop_client")
        self.returncode = -15

    def kill(self) -> None:
        self._calls.append("kill_client")
        self.returncode = -9

    def wait(self, timeout: float | None = None) -> int:
        if self.returncode is None:
            self.returncode = -15
        return self.returncode


def _fake_run_ok(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
    return subprocess.CompletedProcess(cmd, 0, stdout=b"", stderr=b"")


def test_timeout_kills_stops_client_removes_in_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    events: list[str] = []
    header = b"============================= test session starts ==============================\n"
    fake_proc = _FakePopen(output=header, exit_code=None, calls=events)

    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        if cmd[:2] == ["docker", "image"]:
            return subprocess.CompletedProcess(cmd, 0, stdout=b"", stderr=b"")
        if cmd[:2] == ["docker", "kill"]:
            events.append("kill")
            return subprocess.CompletedProcess(cmd, 0, stdout=b"", stderr=b"")
        if cmd[:2] == ["docker", "rm"]:
            events.append("rm")
            return subprocess.CompletedProcess(cmd, 0, stdout=b"", stderr=b"")
        if cmd[:2] == ["docker", "ps"]:
            events.append("ps")
            return subprocess.CompletedProcess(cmd, 0, stdout=b"", stderr=b"")
        return subprocess.CompletedProcess(cmd, 0, stdout=b"", stderr=b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **kw: fake_proc)
    _set_clock(monkeypatch, 0.0, 0.0, 10.0)

    result = _make_sandbox(timeout_seconds=1).run_tests(_make_workspace(tmp_path))

    assert result.timed_out is True
    assert result.passed == 0
    assert events == ["kill", "stop_client", "rm", "ps"]


def test_timeout_without_header_raises(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_proc = _FakePopen(output=b"still running...", exit_code=None)
    monkeypatch.setattr(subprocess, "run", _fake_run_ok)
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **kw: fake_proc)
    _set_clock(monkeypatch, 0.0, 0.0, 10.0)

    with pytest.raises(SandboxError, match="^the sandbox could not run$"):
        _make_sandbox(timeout_seconds=1).run_tests(_make_workspace(tmp_path))


def test_keyboard_interrupt_cleans_up_and_reraises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    events: list[str] = []
    fake_proc = _FakePopen(output=b"", exit_code=None, calls=events)

    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        if cmd[:2] in (["docker", "kill"], ["docker", "rm"], ["docker", "ps"]):
            events.append(cmd[1])
        return subprocess.CompletedProcess(cmd, 0, stdout=b"", stderr=b"")

    def raise_interrupt(_seconds: float) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **kw: fake_proc)
    monkeypatch.setattr("coding_agent.sandbox.time.sleep", raise_interrupt)

    with pytest.raises(KeyboardInterrupt):
        _make_sandbox(timeout_seconds=5).run_tests(_make_workspace(tmp_path))

    assert events == ["kill", "stop_client", "rm", "ps"]


def test_output_over_limit_keeps_head_tail_and_marker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    header = b"============================= test session starts ==============================\n"
    payload = header + b"A" * 200 + b"TAIL_END"
    fake_proc = _FakePopen(output=payload, exit_code=0)
    monkeypatch.setattr(subprocess, "run", _fake_run_ok)
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **kw: fake_proc)

    result = _make_sandbox(output_limit_bytes=120).run_tests(_make_workspace(tmp_path))

    assert len(result.output.encode("utf-8")) <= 120
    assert "test session" in result.output
    assert "output truncated" in result.output
    assert "TAIL_END" in result.output


def test_non_utf8_bytes_are_replaced(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    header = b"============================= test session starts ==============================\n"
    fake_proc = _FakePopen(output=header + b"bad:\xff\xfe:end", exit_code=0)
    monkeypatch.setattr(subprocess, "run", _fake_run_ok)
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **kw: fake_proc)

    result = _make_sandbox().run_tests(_make_workspace(tmp_path))

    assert "\ufffd" in result.output
    assert "bad:" in result.output
    assert ":end" in result.output


def test_docker_not_found_raises(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def missing(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        raise FileNotFoundError("docker")

    monkeypatch.setattr(subprocess, "run", missing)
    monkeypatch.setattr(subprocess, "Popen", _no_popen)

    with pytest.raises(SandboxError, match="^Docker is not available$"):
        _make_sandbox().run_tests(_make_workspace(tmp_path))


def test_daemon_stopped_raises(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def stopped(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(cmd, 1, stdout=b"", stderr=b"daemon down")

    monkeypatch.setattr(subprocess, "run", stopped)
    monkeypatch.setattr(subprocess, "Popen", _no_popen)

    with pytest.raises(SandboxError, match="^Docker is not available$"):
        _make_sandbox().run_tests(_make_workspace(tmp_path))


def test_missing_image_raises(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def missing_image(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        if cmd[:2] == ["docker", "image"]:
            return subprocess.CompletedProcess(cmd, 1, stdout=b"", stderr=b"no such image")
        return subprocess.CompletedProcess(cmd, 0, stdout=b"", stderr=b"")

    monkeypatch.setattr(subprocess, "run", missing_image)
    monkeypatch.setattr(subprocess, "Popen", _no_popen)

    with pytest.raises(SandboxError, match="^the sandbox image is missing$"):
        _make_sandbox().run_tests(_make_workspace(tmp_path))


def test_exit_125_without_and_with_header(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(subprocess, "run", _fake_run_ok)
    ws = _make_workspace(tmp_path)

    no_header = _FakePopen(output=b"docker error", exit_code=125)
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **kw: no_header)
    with pytest.raises(SandboxError, match="^the sandbox could not run$"):
        _make_sandbox().run_tests(ws)

    header = b"============================= test session starts ==============================\n"
    with_header = _FakePopen(output=header, exit_code=125)
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **kw: with_header)
    result = _make_sandbox().run_tests(ws)
    assert result.exit_code == 125
    assert result.timed_out is False


def test_failed_removal_warns_and_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    fake_proc = _FakePopen(output=b"", exit_code=None)
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **kw: fake_proc)

    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        if cmd[:2] == ["docker", "ps"]:
            return subprocess.CompletedProcess(cmd, 1, stdout=b"", stderr=b"")
        return subprocess.CompletedProcess(cmd, 0, stdout=b"", stderr=b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    _set_clock(monkeypatch, 0.0, 0.0, 10.0)

    with (
        caplog.at_level(logging.WARNING),
        pytest.raises(SandboxError, match="^the sandbox could not be cleaned up$"),
    ):
        _make_sandbox(timeout_seconds=1).run_tests(_make_workspace(tmp_path))

    assert any(
        "Failed to confirm removal" in r.getMessage()
        and "coding-agent-" in r.getMessage()
        and r.levelno == logging.WARNING
        for r in caplog.records
    )
    assert "timed_out=True" in caplog.text


def test_only_sandbox_imports_subprocess() -> None:
    import ast

    src_root = Path(__file__).resolve().parents[1] / "src" / "coding_agent"
    importers: list[str] = []
    for py_file in src_root.rglob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import) and any(a.name == "subprocess" for a in node.names):
                importers.append(py_file.name)
            elif isinstance(node, ast.ImportFrom) and node.module == "subprocess":
                importers.append(py_file.name)
    assert importers == ["sandbox.py"]


def test_docker_sandbox_satisfies_protocol() -> None:
    # Checked by mypy, which fails if the signatures drift apart.
    _: Sandbox = _make_sandbox()


def test_fake_sandbox_satisfies_protocol(tmp_path: Path) -> None:
    def accept_sandbox(sb: Sandbox, workspace: Path) -> TestResult:
        return sb.run_tests(workspace)

    expected = TestResult(
        exit_code=0,
        passed=2,
        failed=0,
        errors=0,
        skipped=0,
        timed_out=False,
        output="2 passed",
    )
    fake = FakeSandbox([expected])

    result = accept_sandbox(fake, tmp_path)

    assert result == expected


_HEADER = b"============================= test session starts ==============================\n"


def _no_popen(*args: Any, **kwargs: Any) -> None:
    raise AssertionError("docker run must not start")


class _FakeDocker:
    """Records every docker call; ``ps`` lists the run's container ``listed`` times."""

    def __init__(
        self,
        proc: _FakePopen,
        *,
        listed: int = 0,
        kill_code: int = 0,
        interrupt_kills: int = 0,
    ) -> None:
        self.proc = proc
        self.listed = listed
        self.kill_code = kill_code
        self.interrupt_kills = interrupt_kills
        self.name = ""
        self.popen_args: tuple[list[str], dict[str, Any]] | None = None
        self.calls: list[tuple[list[str], dict[str, Any]]] = []

    def install(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(subprocess, "run", self.run)
        monkeypatch.setattr(subprocess, "Popen", self.popen)
        monkeypatch.setattr("coding_agent.sandbox._REMOVAL_RETRY_SECONDS", 0.0)

    def popen(self, cmd: list[str], **kwargs: Any) -> _FakePopen:
        self.popen_args = (cmd, kwargs)
        self.name = cmd[cmd.index("--name") + 1]
        return self.proc

    def run(self, cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        self.calls.append((cmd, kwargs))
        code, out = 0, b""
        if cmd[1] == "kill":
            if self.interrupt_kills:
                self.interrupt_kills -= 1
                raise KeyboardInterrupt
            code = self.kill_code
        elif cmd[1] == "ps" and self.listed:
            self.listed -= 1
            out = f"{self.name}\n".encode()
        return subprocess.CompletedProcess(cmd, code, stdout=out, stderr=b"")

    def verbs(self) -> list[str]:
        return [cmd[1] for cmd, _ in self.calls if cmd[1] != "image"]


def _set_clock(monkeypatch: pytest.MonkeyPatch, *ticks: float) -> None:
    """Return ``ticks`` in turn from ``time.monotonic``, then repeat the last one."""
    remaining = list(ticks)

    def monotonic() -> float:
        return remaining.pop(0) if len(remaining) > 1 else remaining[0]

    monkeypatch.setattr("coding_agent.sandbox.time.monotonic", monotonic)
    monkeypatch.setattr("coding_agent.sandbox.time.sleep", lambda _seconds: None)


def test_cleanup_targets_only_this_run_with_time_limits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    docker = _FakeDocker(_FakePopen(output=_HEADER, exit_code=None))
    docker.install(monkeypatch)
    _set_clock(monkeypatch, 0.0, 0.0, 10.0)

    _make_sandbox(timeout_seconds=1).run_tests(_make_workspace(tmp_path))

    assert docker.popen_args is not None
    cmd, kwargs = docker.popen_args
    assert cmd[:2] == ["docker", "run"]
    assert kwargs == {"stdout": subprocess.PIPE, "stderr": subprocess.STDOUT}
    name = docker.name
    cleanup = docker.calls[1:]
    assert [c for c, _ in cleanup] == [
        ["docker", "kill", name],
        ["docker", "rm", "-f", name],
        ["docker", "ps", "-a", "--filter", f"name=^/{name}$", "--format", "{{.Names}}"],
    ]
    assert all(kw["timeout"] > 0 and "shell" not in kw for _, kw in docker.calls)
    flag = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    assert all(kw["creationflags"] == flag for _, kw in cleanup)


@pytest.mark.parametrize(("now", "timed_out"), [(4.9, False), (5.0, True)])
def test_time_limit_boundary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, now: float, timed_out: bool
) -> None:
    class SlowExit(_FakePopen):
        def poll(self) -> int | None:
            self._polls += 1
            if self._polls > 1 and self.returncode is None:
                self.returncode = 0
            return self.returncode

    docker = _FakeDocker(SlowExit(output=_HEADER, exit_code=None))
    docker.install(monkeypatch)
    _set_clock(monkeypatch, 0.0, 0.0, now)

    result = _make_sandbox(timeout_seconds=5).run_tests(_make_workspace(tmp_path))

    assert result.timed_out is timed_out


@pytest.mark.parametrize("timed_out", [True, False])
def test_interrupt_during_cleanup_still_removes_container(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, timed_out: bool
) -> None:
    proc = _FakePopen(output=_HEADER, exit_code=None)
    docker = _FakeDocker(proc, interrupt_kills=1)
    docker.install(monkeypatch)
    _set_clock(monkeypatch, 0.0, 0.0, 10.0 if timed_out else 0.0)
    if not timed_out:

        def interrupt(_seconds: float) -> None:
            raise KeyboardInterrupt

        monkeypatch.setattr("coding_agent.sandbox.time.sleep", interrupt)

    with pytest.raises(KeyboardInterrupt):
        _make_sandbox(timeout_seconds=1).run_tests(_make_workspace(tmp_path))

    assert docker.verbs() == ["kill", "kill", "rm", "ps"]
    assert proc.returncode is not None


def test_reader_start_failure_cleans_up(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(_thread: object) -> None:
        raise RuntimeError("can't start new thread")

    proc = _FakePopen(output=_HEADER, exit_code=None)
    docker = _FakeDocker(proc)
    docker.install(monkeypatch)
    monkeypatch.setattr("coding_agent.sandbox.threading.Thread.start", fail)

    with pytest.raises(SandboxError, match="could not run"):
        _make_sandbox().run_tests(_make_workspace(tmp_path))

    assert docker.verbs() == ["kill", "rm", "ps"]
    assert proc.returncode is not None


def test_other_exception_cleans_up_and_reraises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(_seconds: float) -> None:
        raise RuntimeError("boom")

    docker = _FakeDocker(_FakePopen(output=b"", exit_code=None))
    docker.install(monkeypatch)
    monkeypatch.setattr("coding_agent.sandbox.time.sleep", fail)

    with pytest.raises(SandboxError, match="could not run"):
        _make_sandbox().run_tests(_make_workspace(tmp_path))

    assert docker.verbs() == ["kill", "rm", "ps"]


@pytest.mark.parametrize("exit_code", [0, 1])
def test_unconfirmed_removal_after_normal_exit_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, exit_code: int
) -> None:
    docker = _FakeDocker(_FakePopen(output=_HEADER, exit_code=exit_code), listed=100)
    docker.install(monkeypatch)

    with pytest.raises(SandboxError, match="^the sandbox could not be cleaned up$"):
        _make_sandbox().run_tests(_make_workspace(tmp_path))

    assert "rm" in docker.verbs()


def test_container_running_after_client_exit_is_not_a_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    docker = _FakeDocker(_FakePopen(output=_HEADER, exit_code=1), listed=1)
    docker.install(monkeypatch)

    with pytest.raises(SandboxError, match="^the sandbox could not run$"):
        _make_sandbox().run_tests(_make_workspace(tmp_path))

    assert docker.verbs() == ["ps", "kill", "kill", "rm", "ps"]
    assert "Sandbox run failed: the sandbox could not run: container=coding-agent-" in caplog.text


def test_slow_auto_removal_of_stopped_container_is_a_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    docker = _FakeDocker(_FakePopen(output=_HEADER, exit_code=1), listed=1, kill_code=1)
    docker.install(monkeypatch)

    result = _make_sandbox().run_tests(_make_workspace(tmp_path))

    assert result.exit_code == 1


def test_removal_is_retried_until_confirmed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    docker = _FakeDocker(_FakePopen(output=_HEADER, exit_code=None), listed=1)
    docker.install(monkeypatch)
    _set_clock(monkeypatch, 0.0, 0.0, 10.0)

    result = _make_sandbox(timeout_seconds=1).run_tests(_make_workspace(tmp_path))

    assert result.timed_out is True
    assert docker.verbs() == ["kill", "rm", "ps", "rm", "ps"]


@pytest.mark.parametrize(
    "error", [PermissionError("C:/secret"), subprocess.TimeoutExpired("docker", 1)]
)
@pytest.mark.parametrize("failing", ["image", "version"])
def test_check_failures_are_sandbox_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: Exception, failing: str
) -> None:
    def run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        if cmd[1] == failing:
            raise error
        return subprocess.CompletedProcess(cmd, 1, stdout=b"", stderr=b"")

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(subprocess, "Popen", _no_popen)

    with pytest.raises(SandboxError, match="^Docker is not available$") as caught:
        _make_sandbox().run_tests(_make_workspace(tmp_path))
    assert caught.value.__context__ is None


@pytest.mark.parametrize("error", [FileNotFoundError("docker"), PermissionError("C:/secret")])
def test_popen_os_errors_are_sandbox_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: OSError
) -> None:
    def popen(*args: Any, **kwargs: Any) -> None:
        raise error

    monkeypatch.setattr(subprocess, "run", _fake_run_ok)
    monkeypatch.setattr(subprocess, "Popen", popen)

    with pytest.raises(SandboxError, match="^Docker is not available$") as caught:
        _make_sandbox().run_tests(_make_workspace(tmp_path))
    assert caught.value.__context__ is None


def test_output_is_captured_while_pipe_stays_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    read_fd, write_fd = os.pipe()
    proc = _FakePopen(exit_code=0)
    proc.stdout = os.fdopen(read_fd, "rb")  # type: ignore[assignment]
    os.write(write_fd, _HEADER)
    docker = _FakeDocker(proc)
    docker.install(monkeypatch)
    monkeypatch.setattr("coding_agent.sandbox._READ_JOIN_TIMEOUT_SECONDS", 0.5)

    try:
        result = _make_sandbox().run_tests(_make_workspace(tmp_path))
    finally:
        os.close(write_fd)

    assert "test session starts" in result.output
    assert "did not finish" in caplog.text


def test_broken_output_stream_is_an_error_not_a_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Broken(io.BytesIO):
        def read1(self, size: int | None = -1, /) -> bytes:
            chunk = super().read1(size)
            if not chunk:
                raise OSError("C:/secret")
            return chunk

    proc = _FakePopen(exit_code=0)
    proc.stdout = Broken(_HEADER)
    _FakeDocker(proc).install(monkeypatch)

    with pytest.raises(SandboxError, match="could not be read") as caught:
        _make_sandbox().run_tests(_make_workspace(tmp_path))

    assert "secret" not in str(caught.value)


@pytest.mark.parametrize("limit", [1, 30, 101, 4096])
def test_buffer_stays_bounded_across_many_chunks(limit: int) -> None:
    buffer = _BoundedOutputBuffer(limit)
    data = bytes(i % 26 + ord("a") for i in range(20_000))
    offset = 0
    for size in [1, 7, 50, 3, 900] * 40:
        buffer.append(data[offset : offset + size])
        offset += size
        assert len(buffer._head) + len(buffer._tail) <= limit

    seen = data[:offset].decode()
    output = buffer.decode()
    assert buffer.truncated
    assert len(output) <= limit
    assert output.startswith(seen[: len(buffer._head)])
    assert len(buffer._head) == buffer._head_limit
    assert len(buffer._tail) == buffer._tail_limit
    assert output.endswith(seen[len(seen) - buffer._tail_limit :] if buffer._tail_limit else "")


def test_logs_warn_without_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    canary = b"SECRET_OUTPUT_CANARY"
    docker = _FakeDocker(_FakePopen(output=_HEADER + canary * 100, exit_code=None))
    docker.install(monkeypatch)
    _set_clock(monkeypatch, 0.0, 0.0, 10.0)

    with caplog.at_level(logging.INFO):
        _make_sandbox(timeout_seconds=1, output_limit_bytes=400).run_tests(
            _make_workspace(tmp_path)
        )

    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert any("timed out" in message for message in warnings)
    assert any("truncated" in message for message in warnings)
    assert "CANARY" not in caplog.text


def test_failed_run_still_logs_duration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    docker = _FakeDocker(_FakePopen(output=_HEADER, exit_code=0), listed=100)
    docker.install(monkeypatch)

    with caplog.at_level(logging.INFO), pytest.raises(SandboxError):
        _make_sandbox().run_tests(_make_workspace(tmp_path))

    assert "Sandbox run finished" in caplog.text
    assert "duration=" in caplog.text


def test_header_search_is_fast_on_long_runs_of_equals() -> None:
    started = time.perf_counter()
    assert _SESSION_HEADER_RE.search("=" * 65_536) is None
    assert time.perf_counter() - started < 1.0
    assert _SESSION_HEADER_RE.search("noise\n" + _HEADER.decode()) is not None


class _FailingDocker(_FakeDocker):
    """Raises ``error`` for the chosen docker verbs after recording the call."""

    def __init__(
        self, proc: _FakePopen, error: BaseException, *failing: str, listed: int = 0
    ) -> None:
        super().__init__(proc, listed=listed)
        self.error = error
        self.failing = failing

    def run(self, cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        result = super().run(cmd, **kwargs)
        if cmd[1] in self.failing:
            raise self.error
        return result


@pytest.mark.parametrize("error", [subprocess.TimeoutExpired("docker", 1), OSError("C:/secret")])
def test_unanswered_kill_after_client_exit_is_not_a_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    docker = _FailingDocker(_FakePopen(output=_HEADER, exit_code=1), error, "kill", listed=1)
    docker.install(monkeypatch)

    with pytest.raises(SandboxError, match="^the sandbox could not run$"):
        _make_sandbox().run_tests(_make_workspace(tmp_path))


@pytest.mark.parametrize(
    "error", [subprocess.TimeoutExpired("docker", 1), OSError("C:/secret"), RuntimeError("x")]
)
def test_failing_cleanup_commands_report_unconfirmed_removal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    proc = _FakePopen(output=_HEADER, exit_code=None)
    docker = _FailingDocker(proc, error, "kill", "rm", "ps")
    docker.install(monkeypatch)
    _set_clock(monkeypatch, 0.0, 0.0, 10.0)

    with pytest.raises(SandboxError, match="^the sandbox could not be cleaned up$") as caught:
        _make_sandbox(timeout_seconds=1).run_tests(_make_workspace(tmp_path))

    assert caught.value.__context__ is None
    assert docker.verbs() == ["kill"] + ["rm", "ps"] * 5


def test_runtime_error_in_cleanup_still_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(_thread: object) -> None:
        raise RuntimeError("original")

    docker = _FailingDocker(_FakePopen(exit_code=None), RuntimeError("cleanup"), "ps")
    docker.install(monkeypatch)
    monkeypatch.setattr("coding_agent.sandbox.threading.Thread.start", fail)

    with pytest.raises(SandboxError, match="could not run"):
        _make_sandbox().run_tests(_make_workspace(tmp_path))

    assert docker.verbs()[:3] == ["kill", "rm", "ps"]


def test_client_that_ignores_terminate_is_killed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    events: list[str] = []

    class Stubborn(_FakePopen):
        def terminate(self) -> None:
            events.append("stop_client")

        def wait(self, timeout: float | None = None) -> int:
            if self.returncode is None:
                raise subprocess.TimeoutExpired("docker", timeout or 0)
            return self.returncode

    docker = _FakeDocker(Stubborn(output=_HEADER, exit_code=None, calls=events))
    docker.install(monkeypatch)
    _set_clock(monkeypatch, 0.0, 0.0, 10.0)

    _make_sandbox(timeout_seconds=1).run_tests(_make_workspace(tmp_path))

    assert events == ["stop_client", "kill_client"]


@pytest.mark.parametrize("error", [subprocess.TimeoutExpired("docker", 10), KeyboardInterrupt()])
def test_cleanup_stops_at_its_deadline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: BaseException
) -> None:
    now = [0.0]

    class Slow(_FailingDocker):
        def run(self, cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
            if cmd[1] != "image":
                assert 0 < kwargs["timeout"] <= 10
                now[0] += kwargs["timeout"]
            return super().run(cmd, **kwargs)

    docker = Slow(_FakePopen(output=_HEADER, exit_code=None), error, "kill", "rm", "ps")
    docker.install(monkeypatch)

    def sleep(seconds: float) -> None:
        now[0] += max(seconds, 1.0)

    monkeypatch.setattr("coding_agent.sandbox.time.monotonic", lambda: now[0])
    monkeypatch.setattr("coding_agent.sandbox.time.sleep", sleep)
    expected = KeyboardInterrupt if isinstance(error, KeyboardInterrupt) else SandboxError

    with pytest.raises(expected):
        _make_sandbox(timeout_seconds=1).run_tests(_make_workspace(tmp_path))

    assert now[0] <= 1.0 + 30.0
    assert len(docker.verbs()) <= 4


@pytest.mark.parametrize(("listed", "removed"), [(4, True), (5, False)])
def test_removal_gives_up_after_five_attempts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, listed: int, removed: bool
) -> None:
    docker = _FakeDocker(_FakePopen(output=_HEADER, exit_code=None), listed=listed)
    docker.install(monkeypatch)
    _set_clock(monkeypatch, 0.0, 0.0, 10.0)
    sandbox = _make_sandbox(timeout_seconds=1)

    if removed:
        assert sandbox.run_tests(_make_workspace(tmp_path)).timed_out
    else:
        with pytest.raises(SandboxError, match="cleaned up"):
            sandbox.run_tests(_make_workspace(tmp_path))


# ---------------------------------------------------------------------------
# Test result parsing and output cleaning
# ---------------------------------------------------------------------------


def _run_with_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    output: bytes,
    exit_code: int | None = 0,
    *,
    timeout: bool = False,
) -> TestResult:
    docker = _FakeDocker(_FakePopen(output=output, exit_code=None if timeout else exit_code))
    docker.install(monkeypatch)
    if timeout:
        _set_clock(monkeypatch, 0.0, 0.0, 10.0)
    return _make_sandbox(timeout_seconds=1).run_tests(_make_workspace(tmp_path))


_SAMPLES = Path(__file__).parent / "sandbox_outputs"


def _sample(name: str) -> bytes:
    """Return output saved from a real sandbox run of harmless code."""
    return (_SAMPLES / f"{name}.txt").read_bytes()


def _counts(result: TestResult) -> tuple[int, int, int, int]:
    return (result.passed, result.failed, result.errors, result.skipped)


@pytest.mark.parametrize(
    ("name", "exit_code", "counts"),
    [
        ("all_passed", 0, (3, 0, 0, 0)),
        ("mixed", 1, (2, 1, 0, 1)),
        ("syntax_error", 2, (0, 0, 1, 0)),
        ("import_error", 2, (0, 0, 1, 0)),
        ("no_tests", 5, (0, 0, 0, 0)),
        ("early_exit", 0, (0, 0, 0, 0)),
        ("fake_summary", 1, (0, 1, 0, 0)),
    ],
)
def test_parse_saved_sample(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    name: str,
    exit_code: int,
    counts: tuple[int, int, int, int],
) -> None:
    res = _run_with_output(tmp_path, monkeypatch, _sample(name), exit_code=exit_code)
    assert _counts(res) == counts
    assert res.exit_code == exit_code
    assert res.timed_out is False


@pytest.mark.parametrize(
    ("summary", "counts"),
    [
        (b"=== 2 errors in 0.04s ===", (0, 0, 2, 0)),
        (b"=== 2 passed, 1 xpassed, 1 deselected in 65.00s (0:01:05) ===", (2, 0, 0, 0)),
        (b"=====\n5 passed\nin 1s\n=====", (0, 0, 0, 0)),
        (b"=== " + b"9" * 5000 + b" passed in 1s ===", (0, 0, 0, 0)),
    ],
)
def test_parse_summary_shapes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    summary: bytes,
    counts: tuple[int, int, int, int],
) -> None:
    res = _run_with_output(tmp_path, monkeypatch, _HEADER + summary + b"\n")
    assert _counts(res) == counts


def test_summary_search_is_fast_on_long_runs_of_spaces(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    hostile = _HEADER + b"=" + b" " * 60_000 + b"\n"
    started = time.perf_counter()
    res = _run_with_output(tmp_path, monkeypatch, hostile)
    assert time.perf_counter() - started < 5.0
    assert _counts(res) == (0, 0, 0, 0)


def test_parse_exit_137_without_timeout_appends_stop_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    res = _run_with_output(tmp_path, monkeypatch, _sample("out_of_memory"), exit_code=137)
    assert res.exit_code == 137
    assert res.timed_out is False
    assert _counts(res) == (0, 0, 0, 0)
    assert res.output.splitlines()[-1] == "[sandbox stopped: process was killed (exit code 137)]"


@pytest.mark.parametrize("fake", [b"", b"\n=== 10 passed in 1s ===\n"])
def test_timed_out_run_has_no_passes_and_says_why(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake: bytes
) -> None:
    res = _run_with_output(tmp_path, monkeypatch, _sample("timeout") + fake, timeout=True)
    assert res.timed_out is True
    assert _counts(res) == (0, 0, 0, 0)
    assert res.output.splitlines()[-1] == "[sandbox stopped: test run timed out]"


def test_parse_long_output_with_truncation_marker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    header, summary = _sample("all_passed").split(b"collected", 1)
    raw = header + b"x" * 70_000 + b"\ncollected" + summary
    res = _run_with_output(tmp_path, monkeypatch, raw)
    assert "[output truncated]" in res.output
    assert len(res.output) < len(raw)
    assert _counts(res) == (3, 0, 0, 0)


def test_output_starts_at_the_session_header(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    warning = b"WARNING: Error loading config file: open C:\\Users\\someone\\config.json\n"
    res = _run_with_output(tmp_path, monkeypatch, warning + _sample("all_passed"))
    assert "someone" not in res.output
    assert res.output.startswith("=")
    assert _counts(res) == (3, 0, 0, 0)


def test_clean_output_removes_control_chars_and_work_prefix(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw = _sample("control_chars") + b"/wo\x00rk/split.py\x7f\n"
    res = _run_with_output(tmp_path, monkeypatch, raw, exit_code=1)
    assert "/work/" not in res.output
    assert "a\tb [31mred 2J tests/test_sample.py\n" in res.output
    assert "split.py" in res.output
    assert not any(c != "\n" and c != "\t" and unicodedata.category(c) == "Cc" for c in res.output)
