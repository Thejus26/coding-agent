"""Shared immutable data types for the coding agent."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal


@dataclass(frozen=True)
class ToolRequest:
    """A single tool call requested by the LLM."""

    id: str
    name: str
    arguments: dict[str, Any] | str
    thought_signature: str | None = None


@dataclass(frozen=True)
class Message:
    """A single conversation message exchanged with the LLM."""

    role: Literal["user", "assistant", "tool"]
    content: str
    tool_requests: tuple[ToolRequest, ...] = ()
    tool_call_id: str | None = None


@dataclass(frozen=True)
class ToolResult:
    """The output produced by executing a single tool call."""

    tool_call_id: str
    content: str


@dataclass(frozen=True)
class ToolSchema:
    """JSON-schema definition for a tool exposed to the LLM."""

    name: str
    description: str
    parameters: dict[str, Any]


@dataclass(frozen=True)
class LLMResponse:
    """Structured response returned by an LLM client."""

    text: str
    tool_requests: tuple[ToolRequest, ...] = ()
    prompt_tokens: int | None = None
    completion_tokens: int | None = None


@dataclass(frozen=True)
class TestResult:
    """Outcome of running a task's test suite inside the sandbox."""

    __test__ = False

    exit_code: int
    passed: int
    failed: int
    errors: int
    skipped: int
    timed_out: bool
    output: str
