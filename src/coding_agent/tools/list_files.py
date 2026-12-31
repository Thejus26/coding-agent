"""The ``list_files`` tool: lists workspace files and their byte sizes."""

from __future__ import annotations

from coding_agent.errors import ToolExecutionError
from coding_agent.logtext import safe_log_text
from coding_agent.models import ToolSchema
from coding_agent.tools.registry import ToolFunction
from coding_agent.workspace import Workspace

_LIST_ERROR_MESSAGE = "the workspace could not be listed"

_LIST_FILES_SCHEMA = ToolSchema(
    name="list_files",
    description="List the files in the workspace with their sizes in bytes.",
    parameters={
        "type": "object",
        "properties": {},
        "additionalProperties": False,
    },
)


def list_files_tool(workspace: Workspace) -> ToolFunction:
    """Build the ``list_files`` tool bound to ``workspace``."""

    def _handle() -> str:
        try:
            entries = workspace.list_files()
        except (OSError, ToolExecutionError) as exc:
            raise ToolExecutionError(_LIST_ERROR_MESSAGE) from exc

        if not entries:
            return "No files."

        return "\n".join(f"{safe_log_text(path)} ({size} bytes)" for path, size in entries)

    return ToolFunction(schema=_LIST_FILES_SCHEMA, handler=_handle)
