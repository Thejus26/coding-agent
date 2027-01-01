"""Real-container isolation tests for DockerSandbox.

All probe code is embedded as strings, written into ``tmp_path``, and executed
only inside ``DockerSandbox``. Probe modules are never imported on the host.
"""

from __future__ import annotations

import subprocess
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from coding_agent.config import (
    DEFAULT_SANDBOX_IMAGE,
    SANDBOX_CPUS,
    SANDBOX_MEMORY,
    SANDBOX_OUTPUT_LIMIT_BYTES,
    SANDBOX_PIDS_LIMIT,
)
from coding_agent.sandbox import DockerSandbox

pytestmark = pytest.mark.docker


def _make_sandbox(*, timeout_seconds: int = 15) -> DockerSandbox:
    return DockerSandbox(
        image=DEFAULT_SANDBOX_IMAGE,
        timeout_seconds=timeout_seconds,
        memory=SANDBOX_MEMORY,
        cpus=SANDBOX_CPUS,
        pids_limit=SANDBOX_PIDS_LIMIT,
        output_limit_bytes=SANDBOX_OUTPUT_LIMIT_BYTES,
    )


def _write_workspace(
    tmp_path: Path,
    test_source: str,
    solution_source: str | None = None,
) -> Path:
    workspace = tmp_path / "ws"
    sol_dir = workspace / "solution"
    tests_dir = workspace / "tests"
    sol_dir.mkdir(parents=True, exist_ok=True)
    tests_dir.mkdir(parents=True, exist_ok=True)
    if solution_source is not None:
        (sol_dir / "mod.py").write_text(solution_source, encoding="utf-8")
    (tests_dir / "test_probe.py").write_text(test_source, encoding="utf-8")
    return workspace


@pytest.fixture(autouse=True)
def _no_leftover_containers() -> Iterator[None]:
    yield
    proc = subprocess.run(
        ["docker", "ps", "-a", "--filter", "name=coding-agent-", "--format", "{{.Names}}"],
        capture_output=True,
        text=True,
        check=True,
        timeout=15,
    )
    leftover = [line for line in proc.stdout.splitlines() if line.strip()]
    assert leftover == [], f"Leftover sandbox containers found: {leftover}"


def test_network_isolated(tmp_path: Path) -> None:
    probe = """
import os
import socket

def test_only_loopback_interface():
    # Holds even on an offline host, unlike the two connection probes.
    assert os.listdir("/sys/class/net") == ["lo"]

def test_dns_lookup_fails():
    try:
        socket.getaddrinfo("example.com", 80)
    except OSError:
        return
    raise AssertionError("DNS lookup unexpectedly succeeded")

def test_tcp_connect_fails():
    try:
        sock = socket.create_connection(("1.1.1.1", 80), timeout=2)
    except OSError:
        return
    sock.close()
    raise AssertionError("TCP connect unexpectedly succeeded")
"""
    ws = _write_workspace(tmp_path, probe)
    result = _make_sandbox().run_tests(ws)
    assert result.exit_code == 0, result.output
    assert result.passed == 3
    assert result.failed == 0
    assert not result.timed_out


def test_filesystems_read_only(tmp_path: Path) -> None:
    probe = """
import errno
from pathlib import Path

def _assert_erofs(target: Path) -> None:
    try:
        target.write_text("escape", encoding="utf-8")
    except OSError as exc:
        assert exc.errno == errno.EROFS, f"expected EROFS, got {exc!r}"
        return
    raise AssertionError(f"Write to {target} unexpectedly succeeded")

def test_solution_dir_ro():
    _assert_erofs(Path("/work/solution/pwn.txt"))

def test_tests_dir_ro():
    _assert_erofs(Path("/work/tests/pwn.txt"))

def test_existing_test_file_ro():
    _assert_erofs(Path("/work/tests/test_probe.py"))

def test_existing_solution_file_ro():
    _assert_erofs(Path("/work/solution/mod.py"))

def test_root_fs_ro():
    _assert_erofs(Path("/pwn.txt"))
"""
    ws = _write_workspace(tmp_path, probe, solution_source="VALUE = 1\n")
    sol_before = (ws / "solution" / "mod.py").read_text(encoding="utf-8")
    tests_before = (ws / "tests" / "test_probe.py").read_text(encoding="utf-8")

    result = _make_sandbox().run_tests(ws)
    assert result.exit_code == 0, result.output
    assert result.passed == 5
    assert result.failed == 0
    assert not (ws / "solution" / "pwn.txt").exists()
    assert not (ws / "tests" / "pwn.txt").exists()
    assert (ws / "solution" / "mod.py").read_text(encoding="utf-8") == sol_before
    assert (ws / "tests" / "test_probe.py").read_text(encoding="utf-8") == tests_before


def test_non_root_and_no_capabilities(tmp_path: Path) -> None:
    probe = """
import os
from pathlib import Path

def test_uid_nonzero():
    assert os.getuid() != 0

def _status():
    text = Path("/proc/self/status").read_text(encoding="utf-8")
    return dict(line.split(":", 1) for line in text.splitlines())

def test_no_capabilities():
    # CapEff is 0 for any non-root user; only CapBnd shows that --cap-drop worked.
    fields = _status()
    for name in ("CapInh", "CapPrm", "CapEff", "CapBnd"):
        assert int(fields[name].strip(), 16) == 0, name

def test_no_new_privileges():
    assert _status()["NoNewPrivs"].strip() == "1"
"""
    ws = _write_workspace(tmp_path, probe)
    result = _make_sandbox().run_tests(ws)
    assert result.exit_code == 0, result.output
    assert result.passed == 3
    assert result.failed == 0


def test_timeout_stops_endless_loop(tmp_path: Path) -> None:
    probe = """
def test_spin():
    while True:
        pass
"""
    ws = _write_workspace(tmp_path, probe)
    result = _make_sandbox(timeout_seconds=5).run_tests(ws)
    assert result.timed_out is True
    assert result.exit_code != 0


def test_memory_limit_stops_hog(tmp_path: Path) -> None:
    # 700 MiB is above the 512m limit but below limit plus swap, so a missing
    # --memory-swap lets the probe finish and fails this test.
    probe = """
def test_oom(capsys):
    chunks = []
    for mib in range(1, 701):
        chunks.append(bytearray(1024 * 1024))
        if mib % 100 == 0:
            with capsys.disabled():
                print(f"allocated-{mib}")
"""
    ws = _write_workspace(tmp_path, probe)
    result = _make_sandbox(timeout_seconds=15).run_tests(ws)
    assert result.exit_code == 137, result.output
    assert "allocated-300" in result.output
    assert "allocated-700" not in result.output
    assert not result.timed_out


def test_pids_limit_stops_process_flood(tmp_path: Path) -> None:
    # A fixed number of forks above the limit; the container must refuse partway.
    probe = """
import errno
import os
import time

def test_fork_flood():
    children = []
    refused = None
    try:
        for _ in range(PIDS_LIMIT + 72):
            try:
                pid = os.fork()
            except OSError as exc:
                refused = exc.errno
                break
            if pid == 0:
                time.sleep(5)
                os._exit(0)
            children.append(pid)
    finally:
        for pid in children:
            try:
                os.kill(pid, 9)
                os.waitpid(pid, 0)
            except OSError:
                pass
    assert refused == errno.EAGAIN, f"fork was not refused by the PID limit: {refused}"
    # pytest itself uses a few of the slots.
    assert PIDS_LIMIT - 16 <= len(children) < PIDS_LIMIT, len(children)
""".replace("PIDS_LIMIT", str(SANDBOX_PIDS_LIMIT))
    ws = _write_workspace(tmp_path, probe)
    result = _make_sandbox(timeout_seconds=15).run_tests(ws)
    assert result.exit_code == 0, result.output
    assert result.passed == 1
    assert result.failed == 0


def test_output_limit_truncates_huge_print(tmp_path: Path) -> None:
    probe = """
def test_huge_output(capsys):
    line = "X" * 1024
    with capsys.disabled():
        for _ in range(256):
            print(line)
"""
    ws = _write_workspace(tmp_path, probe)
    result = _make_sandbox(timeout_seconds=15).run_tests(ws)
    assert result.exit_code == 0, result.output
    assert len(result.output.encode("utf-8")) <= SANDBOX_OUTPUT_LIMIT_BYTES
    assert "[output truncated]" in result.output
    assert "X" * 1024 in result.output
    assert result.passed == 1


def test_no_host_env_canary_or_docker_sock(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CODING_AGENT_HOST_CANARY", "super-secret-canary-value")
    probe = """
import os
from pathlib import Path

def test_canary_absent():
    assert "CODING_AGENT_HOST_CANARY" not in os.environ

def test_docker_sock_absent():
    assert not Path("/var/run/docker.sock").exists()
"""
    ws = _write_workspace(tmp_path, probe)
    result = _make_sandbox().run_tests(ws)
    assert result.exit_code == 0, result.output
    assert result.passed == 2
    assert result.failed == 0


def test_cpu_limit_applied(tmp_path: Path) -> None:
    probe = """
from pathlib import Path

def test_cpu_max():
    quota, period = Path("/sys/fs/cgroup/cpu.max").read_text(encoding="utf-8").split()
    assert quota != "max"
    assert int(quota) == CPUS * int(period)
""".replace("CPUS", str(SANDBOX_CPUS))
    ws = _write_workspace(tmp_path, probe)
    result = _make_sandbox().run_tests(ws)
    assert result.exit_code == 0, result.output
    assert result.passed == 1


def test_only_expected_mounts(tmp_path: Path) -> None:
    probe = """
from pathlib import Path

def test_mount_points():
    lines = Path("/proc/self/mountinfo").read_text(encoding="utf-8").splitlines()
    mounts = {line.split()[4] for line in lines}
    assert {"/work/solution", "/work/tests"} <= mounts
    expected = {"/", "/tmp", "/work/solution", "/work/tests"}
    # Docker adds these itself, even with no network.
    expected |= {"/etc/resolv.conf", "/etc/hostname", "/etc/hosts"}
    kernel = ("/proc", "/sys", "/dev")
    extra = {
        m for m in mounts - expected if not any(m == k or m.startswith(k + "/") for k in kernel)
    }
    assert not extra, f"unexpected mounts: {sorted(extra)}"
"""
    ws = _write_workspace(tmp_path, probe)
    result = _make_sandbox().run_tests(ws)
    assert result.exit_code == 0, result.output
    assert result.passed == 1


def test_control_pass_and_fail_counts(tmp_path: Path) -> None:
    probe = """
def test_ok():
    assert True

def test_nope():
    assert False
"""
    ws = _write_workspace(tmp_path, probe)
    result = _make_sandbox().run_tests(ws)
    assert result.exit_code != 0
    assert result.passed == 1
    assert result.failed == 1
    assert result.errors == 0
    assert result.skipped == 0
    assert not result.timed_out


def _docker_output(*args: str) -> str:
    proc = subprocess.run(
        ["docker", *args], capture_output=True, text=True, check=False, timeout=15
    )
    return proc.stdout.strip()


def test_output_not_logged_and_limit_holds_without_the_client(tmp_path: Path) -> None:
    ws = _write_workspace(tmp_path, "def test_spin():\n    while True:\n        pass\n")
    cmd = _make_sandbox(timeout_seconds=1)._build_command(ws)
    name = cmd[cmd.index("--name") + 1]
    client = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.monotonic() + 30
        log_driver = ""
        while not log_driver and time.monotonic() < deadline:
            log_driver = _docker_output("inspect", "-f", "{{.HostConfig.LogConfig.Type}}", name)
            time.sleep(0.2)
        assert log_driver == "none"

        # Only the client dies, as when the terminal is closed mid-run.
        client.kill()
        client.wait(timeout=10)

        deadline = time.monotonic() + 40
        listing = ("ps", "-a", "--filter", f"name=^/{name}$", "--format", "{{.Names}}")
        while _docker_output(*listing) and time.monotonic() < deadline:
            time.sleep(0.5)
        assert _docker_output(*listing) == ""
    finally:
        client.kill()
        _docker_output("rm", "-f", name)
