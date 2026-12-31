"""Offline unit tests for the Sandbox protocol and DockerSandbox command builder."""

from __future__ import annotations

import logging
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from coding_agent.errors import SandboxError
from coding_agent.models import TestResult
from coding_agent.sandbox import DockerSandbox, Sandbox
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
    output_limit_chars: int = 20_000,
) -> DockerSandbox:
    return DockerSandbox(
        image=image,
        timeout_seconds=timeout_seconds,
        memory=memory,
        cpus=cpus,
        pids_limit=pids_limit,
        output_limit_chars=output_limit_chars,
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

    assert cmd[27] == (
        f"type=bind,source={(ws / 'solution').absolute()},target=/work/solution,readonly"
    )
    assert cmd[29] == f"type=bind,source={(ws / 'tests').absolute()},target=/work/tests,readonly"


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
    assert cmd[cmd.index("python") - 1] == "other:1"
    assert sandbox.timeout_seconds == 30
    assert sandbox.output_limit_chars == 20_000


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
        {"output_limit_chars": 0},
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


def test_run_tests_validates_and_never_starts_a_process(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    started: list[object] = []

    def record(*args: object, **kwargs: object) -> None:
        started.append(args)
        raise AssertionError("no process may start")

    monkeypatch.setattr(subprocess, "Popen", record)
    sandbox = _make_sandbox()

    with pytest.raises(SandboxError, match="not implemented"):
        sandbox.run_tests(_make_workspace(tmp_path))
    with pytest.raises(SandboxError, match="comma"):
        sandbox.run_tests(_make_workspace(tmp_path, name="bad,workspace"))
    assert started == []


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
