"""Offline fakes, response builders, and history validators for tests."""

from __future__ import annotations

import copy
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from coding_agent.models import LLMResponse, Message, TestResult, ToolRequest, ToolSchema


@dataclass(frozen=True)
class RecordedLLMCall:
    """Deep-copied record of a single FakeLLM.send() call."""

    messages: tuple[Message, ...]
    tools: tuple[ToolSchema, ...]
    system: str


def text_response(
    text: str,
    *,
    prompt_tokens: int | None = None,
    completion_tokens: int | None = None,
) -> LLMResponse:
    """Build an LLMResponse containing only text."""
    return LLMResponse(
        text=text,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
    )


def tool_call_response(
    call_id: str,
    name: str,
    arguments: dict[str, Any] | str,
    *,
    text: str = "",
    thought_signature: str | None = None,
    prompt_tokens: int | None = None,
    completion_tokens: int | None = None,
) -> LLMResponse:
    """Build an LLMResponse with a single tool request."""
    req = ToolRequest(
        id=call_id,
        name=name,
        arguments=arguments,
        thought_signature=thought_signature,
    )
    return LLMResponse(
        text=text,
        tool_requests=(req,),
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
    )


def tool_calls_response(
    requests: Sequence[ToolRequest],
    *,
    text: str = "",
    prompt_tokens: int | None = None,
    completion_tokens: int | None = None,
) -> LLMResponse:
    """Build an LLMResponse with multiple tool requests."""
    return LLMResponse(
        text=text,
        tool_requests=tuple(requests),
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
    )


def passing_test_result(passed: int = 3, output: str = "3 passed in 0.05s") -> TestResult:
    """Ready-made passing TestResult."""
    return TestResult(
        exit_code=0,
        passed=passed,
        failed=0,
        errors=0,
        skipped=0,
        timed_out=False,
        output=output,
    )


def failing_test_result(
    passed: int = 1,
    failed: int = 2,
    output: str = "1 passed, 2 failed in 0.06s",
) -> TestResult:
    """Ready-made failing TestResult."""
    return TestResult(
        exit_code=1,
        passed=passed,
        failed=failed,
        errors=0,
        skipped=0,
        timed_out=False,
        output=output,
    )


def syntax_error_test_result(
    output: str = "SyntaxError: invalid syntax",
) -> TestResult:
    """Ready-made TestResult representing a collection/syntax error."""
    return TestResult(
        exit_code=2,
        passed=0,
        failed=0,
        errors=1,
        skipped=0,
        timed_out=False,
        output=output,
    )


def timeout_test_result(output: str = "pytest timed out") -> TestResult:
    """Ready-made timed-out TestResult."""
    return TestResult(
        exit_code=124,
        passed=0,
        failed=0,
        errors=0,
        skipped=0,
        timed_out=True,
        output=output,
    )


class FakeLLM:
    """Scripted offline LLM double that records deep copies of every call."""

    def __init__(self, script: Sequence[LLMResponse | BaseException]) -> None:
        self._script: list[LLMResponse | BaseException] = list(script)
        self.calls: list[RecordedLLMCall] = []

    def send(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSchema],
        system: str,
    ) -> LLMResponse:
        """Record a deep copy of the call and return or raise the next scripted item."""
        self.calls.append(
            RecordedLLMCall(
                messages=copy.deepcopy(tuple(messages)),
                tools=copy.deepcopy(tuple(tools)),
                system=system,
            )
        )
        if not self._script:
            raise AssertionError("FakeLLM script exhausted.")
        item = self._script.pop(0)
        if isinstance(item, BaseException):
            raise item
        return copy.deepcopy(item)


class FakeSandbox:
    """Scripted offline Sandbox double that records workspace paths."""

    def __init__(self, script: Sequence[TestResult | BaseException]) -> None:
        self._script: list[TestResult | BaseException] = list(script)
        self.calls: list[Path] = []

    def run_tests(self, workspace: Path) -> TestResult:
        """Record the workspace path and return or raise the next scripted item."""
        self.calls.append(workspace)
        if not self._script:
            raise AssertionError("FakeSandbox script exhausted.")
        item = self._script.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item


def assert_history_valid(messages: Sequence[Message]) -> None:
    """Assert that every tool request is matched by a tool result in order."""
    pending: list[str] = []
    seen_request_ids: set[str] = set()

    for msg in messages:
        if msg.role not in ("user", "assistant", "tool"):
            raise AssertionError(f"Unknown message role: {msg.role!r}")
        if msg.tool_requests and msg.role != "assistant":
            ids = [req.id for req in msg.tool_requests]
            raise AssertionError(f"Tool request(s) on a {msg.role} message: {ids!r}")
        if msg.role == "assistant" and msg.tool_requests:
            if pending:
                raise AssertionError(
                    f"Tool result(s) missing before next assistant message: {pending!r}"
                )
            for req in msg.tool_requests:
                if req.id in seen_request_ids:
                    raise AssertionError(f"Duplicate tool request ID: {req.id!r}")
                seen_request_ids.add(req.id)
                pending.append(req.id)
        elif msg.role == "tool":
            call_id = msg.tool_call_id
            if call_id is None:
                raise AssertionError("Tool message is missing tool_call_id.")
            if not pending:
                raise AssertionError(f"Unexpected tool result with no pending request: {call_id!r}")
            expected_id = pending[0]
            if call_id != expected_id:
                raise AssertionError(
                    f"Tool result ID {call_id!r} does not match expected order {expected_id!r}."
                )
            pending.pop(0)
        else:
            if pending:
                raise AssertionError(
                    f"Tool result(s) missing before {msg.role} message: {pending!r}"
                )

    if pending:
        raise AssertionError(f"Missing tool result(s) at end of history: {pending!r}")
