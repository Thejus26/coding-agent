"""The ``read_file`` tool: reads a workspace text file within the size cap."""

from __future__ import annotations

from coding_agent.config import MAX_FILE_CHARS
from coding_agent.models import ToolSchema
from coding_agent.tools._text import clean_text
from coding_agent.tools.registry import ToolFunction
from coding_agent.workspace import Workspace

_EMPTY_FILE_MARKER = "(empty file)"

_READ_FILE_SCHEMA = ToolSchema(
    name="read_file",
    description="Read the task description, a solution file or a test file.",
    parameters={
        "type": "object",
        "properties": {
            "path": {"type": "string", "minLength": 1, "maxLength": 200},
        },
        "required": ["path"],
        "additionalProperties": False,
    },
)


def read_file_tool(workspace: Workspace, *, max_chars: int = MAX_FILE_CHARS) -> ToolFunction:
    """Build the ``read_file`` tool bound to ``workspace``."""

    def _handle(path: str) -> str:
        raw_text = workspace.read_text(path, max_chars=max_chars)
        cleaned = clean_text(raw_text)
        if not cleaned:
            return _EMPTY_FILE_MARKER
        return cleaned

    return ToolFunction(schema=_READ_FILE_SCHEMA, handler=_handle)
