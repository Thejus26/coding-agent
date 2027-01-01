"""The ``write_file`` tool: replaces a workspace solution file within the size cap."""

from __future__ import annotations

import logging

from coding_agent.config import MAX_FILE_CHARS
from coding_agent.errors import ToolExecutionError
from coding_agent.models import ToolSchema
from coding_agent.tools.registry import ToolFunction
from coding_agent.workspace import Workspace

_logger = logging.getLogger(__name__)

_WRITE_FILE_SCHEMA = ToolSchema(
    name="write_file",
    description=(
        "Replace an entire solution file with the given content. "
        "Always send the complete file; a fragment will not patch it."
    ),
    parameters={
        "type": "object",
        "properties": {
            "path": {"type": "string", "minLength": 1, "maxLength": 200},
            "content": {"type": "string"},
        },
        "required": ["path", "content"],
        "additionalProperties": False,
    },
)


def write_file_tool(workspace: Workspace, *, max_chars: int = MAX_FILE_CHARS) -> ToolFunction:
    """Build the ``write_file`` tool bound to ``workspace``."""

    def _handle(path: str, content: str) -> str:
        # Check NUL here because Workspace.write_text does not reject it.
        if "\x00" in content:
            _logger.warning("Refused write of content with NUL characters")
            raise ToolExecutionError("content must not contain NUL characters")
        written = workspace.write_text(path, content, max_chars=max_chars)
        return f"Wrote {written} characters to {path}."

    return ToolFunction(schema=_WRITE_FILE_SCHEMA, handler=_handle)
