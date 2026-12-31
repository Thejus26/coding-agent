"""Bounded tool-calling agent loop for solving coding tasks."""

from __future__ import annotations

import copy
import logging
import sys

from coding_agent.errors import MaxIterationsError, ToolError
from coding_agent.llm import LLMClient
from coding_agent.logtext import safe_log_text
from coding_agent.models import Message
from coding_agent.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)

# Spec 25 cuts observations with this marker. The minimum limit is its longest form,
# so the marker always fits.
TRUNCATION_TEMPLATE = "... [truncated, {dropped} more characters]"
MIN_OBSERVATION_CHARS = len(TRUNCATION_TEMPLATE.format(dropped=sys.maxsize))


def _truncate_observation(text: str, max_chars: int) -> tuple[str, int]:
    """Keep the head of ``text`` within ``max_chars``, returning ``(result, dropped)``."""
    if len(text) <= max_chars:
        return text, 0

    dropped = len(text) - max_chars
    while True:
        marker = TRUNCATION_TEMPLATE.format(dropped=dropped)
        keep = max_chars - len(marker)
        new_dropped = len(text) - keep
        if new_dropped == dropped:
            return f"{text[:keep]}{marker}", dropped
        dropped = new_dropped


class Agent:
    """Runs a single bounded tool-use loop against an LLM and tool registry."""

    def __init__(
        self,
        llm: LLMClient,
        registry: ToolRegistry,
        *,
        system_prompt: str,
        max_iterations: int,
        max_observation_chars: int,
    ) -> None:
        if not system_prompt.strip():
            raise ValueError("system_prompt must not be blank.")
        if max_iterations < 1:
            raise ValueError("max_iterations must be at least 1.")
        if max_observation_chars < MIN_OBSERVATION_CHARS:
            raise ValueError(
                f"max_observation_chars must be at least {MIN_OBSERVATION_CHARS} "
                "to fit the truncation marker."
            )

        self._llm = llm
        self._registry = registry
        self._system_prompt = system_prompt
        self._max_iterations = max_iterations
        self._max_observation_chars = max_observation_chars
        self._history: list[Message] = []
        self._turns = 0
        self._prompt_tokens: int | None = None
        self._completion_tokens: int | None = None
        self._ran = False

    def run(self, task_text: str) -> str:
        """Execute the agent loop for a single task and return the final reply text."""
        if self._ran:
            raise ValueError("Agent.run() may only be called once per Agent instance.")
        if not task_text.strip():
            raise ValueError("task_text must not be blank.")

        self._ran = True
        self._history.append(Message(role="user", content=task_text))
        schemas = self._registry.schemas()

        for _ in range(self._max_iterations):
            response = self._llm.send(self._history, schemas, self._system_prompt)
            self._turns += 1
            self._record_tokens(response.prompt_tokens, response.completion_tokens)

            if not response.tool_requests:
                self._history.append(Message(role="assistant", content=response.text))
                return response.text

            tool_messages: list[Message] = []
            for req in response.tool_requests:
                try:
                    result = self._registry.execute(req.name, req.arguments)
                except ToolError as exc:
                    logger.warning(
                        "Tool error for %s: %s",
                        safe_log_text(req.name),
                        safe_log_text(str(exc)),
                    )
                    result = f"Error: {exc}"
                result, dropped = _truncate_observation(result, self._max_observation_chars)
                if dropped > 0:
                    logger.warning(
                        "Truncated observation for %s: dropped %d characters.",
                        safe_log_text(req.name),
                        dropped,
                    )
                tool_messages.append(Message(role="tool", content=result, tool_call_id=req.id))

            # Commit assistant turn and all tool results together so no half turn
            # is ever recorded if a SandboxError or unexpected error escapes mid-turn.
            self._history.append(
                Message(
                    role="assistant",
                    content=response.text,
                    tool_requests=response.tool_requests,
                )
            )
            self._history.extend(tool_messages)

        raise MaxIterationsError(self._max_iterations)

    def _record_tokens(
        self,
        prompt_tokens: int | None,
        completion_tokens: int | None,
    ) -> None:
        if prompt_tokens is not None:
            self._prompt_tokens = (self._prompt_tokens or 0) + prompt_tokens
        if completion_tokens is not None:
            self._completion_tokens = (self._completion_tokens or 0) + completion_tokens

    @property
    def history(self) -> tuple[Message, ...]:
        """Return a deep copy of the conversation history recorded so far."""
        return copy.deepcopy(tuple(self._history))

    @property
    def turns(self) -> int:
        """Return the number of model replies received."""
        return self._turns

    @property
    def prompt_tokens(self) -> int | None:
        """Return the sum of reported prompt token counts, or None if none reported."""
        return self._prompt_tokens

    @property
    def completion_tokens(self) -> int | None:
        """Return the sum of reported completion token counts, or None if none reported."""
        return self._completion_tokens
