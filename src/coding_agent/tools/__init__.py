"""Tool registry and sandboxed tool implementations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from coding_agent.tools.list_files import list_files_tool
from coding_agent.tools.read_file import read_file_tool
from coding_agent.tools.registry import ToolRegistry
from coding_agent.tools.run_tests import RunCounter, run_tests_tool
from coding_agent.tools.write_file import write_file_tool

if TYPE_CHECKING:
    from coding_agent.sandbox import Sandbox
    from coding_agent.workspace import Workspace

_VALID_MODES = frozenset({"loop", "one-shot"})


@dataclass(frozen=True)
class ToolLimits:
    """Character and run budgets passed into the default tool registry."""

    max_file_chars: int
    max_observation_chars: int
    max_test_runs: int


def build_default_registry(
    workspace: Workspace,
    sandbox: Sandbox,
    mode: Literal["loop", "one-shot"],
    limits: ToolLimits,
    *,
    counter: RunCounter | None = None,
) -> ToolRegistry:
    """Build the default tool registry for ``mode``.

    ``loop`` registers ``list_files``, ``read_file``, ``write_file``, and ``run_tests``.
    ``one-shot`` omits ``run_tests``.
    """
    if mode not in _VALID_MODES:
        raise ValueError(f"Unknown mode: {mode!r}")

    registry = ToolRegistry()
    registry.register(list_files_tool(workspace))
    registry.register(read_file_tool(workspace, max_chars=limits.max_file_chars))
    registry.register(write_file_tool(workspace, max_chars=limits.max_file_chars))

    if mode == "loop":
        run_counter = counter if counter is not None else RunCounter()
        registry.register(
            run_tests_tool(
                sandbox,
                workspace.root,
                run_counter,
                max_runs=limits.max_test_runs,
                max_chars=limits.max_observation_chars,
            )
        )

    return registry
