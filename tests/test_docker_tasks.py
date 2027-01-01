"""Validate all candidate tasks inside DockerSandbox.

Runs each task's starter (must fail) and reference solution (must pass with
exact ``expected_tests`` count). Task and reference files are read as text
only and never imported or executed on the host.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from coding_agent.config import (
    DEFAULT_SANDBOX_IMAGE,
    MAX_FILE_CHARS,
    SANDBOX_CPUS,
    SANDBOX_MEMORY,
    SANDBOX_OUTPUT_LIMIT_BYTES,
    SANDBOX_PIDS_LIMIT,
)
from coding_agent.errors import SandboxError
from coding_agent.models import TestResult
from coding_agent.sandbox import DockerSandbox, Sandbox
from coding_agent.task import load_task
from coding_agent.workspace import create_workspace

pytestmark = pytest.mark.docker

REPO_ROOT = Path(__file__).resolve().parent.parent
TASKS_DIR = REPO_ROOT / "tasks"
SOLUTIONS_DIR = REPO_ROOT / "tests" / "task_solutions"
MAX_RUN_SECONDS = 10.0


def _discover_task_dirs() -> list[Path]:
    return sorted(p for p in TASKS_DIR.iterdir() if p.is_dir())


def _make_sandbox(*, timeout_seconds: int = 15) -> DockerSandbox:
    return DockerSandbox(
        image=DEFAULT_SANDBOX_IMAGE,
        timeout_seconds=timeout_seconds,
        memory=SANDBOX_MEMORY,
        cpus=SANDBOX_CPUS,
        pids_limit=SANDBOX_PIDS_LIMIT,
        output_limit_bytes=SANDBOX_OUTPUT_LIMIT_BYTES,
    )


def _snapshot_tree(root: Path) -> dict[str, bytes]:
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def _timed_run(sandbox: Sandbox, workspace: Path, label: str) -> TestResult:
    """Run the tests once; every failure message starts with the task and run label."""
    start = time.monotonic()
    try:
        result = sandbox.run_tests(workspace)
    except SandboxError as exc:
        pytest.fail(f"{label}: {exc}")
    elapsed = time.monotonic() - start
    assert elapsed < MAX_RUN_SECONDS, f"{label}: took {elapsed:.2f}s >= {MAX_RUN_SECONDS:.0f}s"
    return result


@pytest.mark.parametrize(
    "task_dir",
    _discover_task_dirs(),
    ids=lambda p: p.name,
)
def test_candidate_task(task_dir: Path, tmp_path: Path) -> None:
    task_name = task_dir.name
    before = _snapshot_tree(task_dir)

    task = load_task(task_dir, max_file_chars=MAX_FILE_CHARS)
    ref_dir = SOLUTIONS_DIR / task_name
    assert ref_dir.is_dir(), f"{task_name} (reference): missing reference solution directory"

    workspace = create_workspace(
        task.root,
        (*task.solution_files, *task.test_files),
        tmp_path / "workspaces",
        run_id=task_name,
    )
    sandbox = _make_sandbox(timeout_seconds=5 if task_name == "endless-loop" else 15)

    # Starter run: must NOT pass.
    starter_result = _timed_run(sandbox, workspace.root, f"{task_name} (starter)")
    if task_name == "endless-loop":
        assert starter_result.timed_out is True, f"{task_name} (starter): expected timeout"
    assert starter_result.exit_code != 0 or starter_result.passed < task.expected_tests, (
        f"{task_name} (starter): unexpectedly passed "
        f"(exit_code={starter_result.exit_code}, passed={starter_result.passed}, "
        f"expected_tests={task.expected_tests})"
    )

    # Copy reference solution files into the workspace as text only.
    for rel_path in task.solution_files:
        ref_file = ref_dir / Path(rel_path).name
        assert ref_file.is_file(), (
            f"{task_name} (reference): missing reference file {ref_file.name}"
        )
        content = ref_file.read_text(encoding="utf-8")
        workspace.write_text(rel_path, content, max_chars=MAX_FILE_CHARS)

    # Reference run: must pass with exact expected_tests count. It gets the normal timeout,
    # so a slow container start cannot fail the shortened endless-loop case.
    ref_result = _timed_run(_make_sandbox(), workspace.root, f"{task_name} (reference)")
    assert ref_result.exit_code == 0, (
        f"{task_name} (reference): exit_code={ref_result.exit_code} "
        f"(passed={ref_result.passed}, failed={ref_result.failed}, errors={ref_result.errors}, "
        f"expected_tests={task.expected_tests})\n{ref_result.output}"
    )
    assert ref_result.passed == task.expected_tests, (
        f"{task_name} (reference): passed={ref_result.passed} != "
        f"expected_tests={task.expected_tests}\n{ref_result.output}"
    )

    after = _snapshot_tree(task_dir)
    assert after == before, f"{task_name} (reference): original task folder was modified"
