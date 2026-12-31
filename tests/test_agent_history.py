"""Unit tests for Agent history validity, ordering, deep copies, and interruption."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from coding_agent.agent import Agent
from coding_agent.errors import APIError, SandboxError
from coding_agent.models import ToolRequest, ToolSchema
from coding_agent.tools import ToolLimits, build_default_registry
from coding_agent.tools.registry import ToolFunction, ToolRegistry
from coding_agent.workspace import Workspace
from tests.fakes import (
    FakeLLM,
    FakeSandbox,
    assert_history_valid,
    text_response,
    tool_call_response,
    tool_calls_response,
)

DEFAULT_SYSTEM = "You are a coding agent."
DEFAULT_LIMITS = ToolLimits(
    max_file_chars=10_000,
    max_observation_chars=2_000,
    max_test_runs=5,
)


def _register(
    registry: ToolRegistry,
    name: str,
    description: str,
    parameters: dict[str, Any],
    handler: Callable[..., str],
) -> None:
    registry.register(
        ToolFunction(
            schema=ToolSchema(name=name, description=description, parameters=parameters),
            handler=handler,
        )
    )


def _make_agent(llm: FakeLLM, registry: ToolRegistry) -> Agent:
    return Agent(
        llm,
        registry,
        system_prompt=DEFAULT_SYSTEM,
        max_iterations=10,
        max_observation_chars=2_000,
    )


def test_two_tool_calls_preserve_order_matching_ids_and_text() -> None:
    registry = ToolRegistry()
    _register(
        registry,
        "step",
        "Run a step.",
        {
            "type": "object",
            "properties": {"n": {"type": "integer"}},
            "required": ["n"],
            "additionalProperties": False,
        },
        lambda n: f"step-{n}",
    )
    llm = FakeLLM(
        [
            tool_calls_response(
                [
                    ToolRequest(id="first", name="step", arguments={"n": 1}),
                    ToolRequest(id="second", name="step", arguments={"n": 2}),
                ],
                text="Running both steps.",
            ),
            text_response("Complete."),
        ]
    )
    agent = _make_agent(llm, registry)

    agent.run("Do two steps.")

    assistant_msg = agent.history[1]
    assert assistant_msg.role == "assistant"
    assert assistant_msg.content == "Running both steps."
    assert [r.id for r in assistant_msg.tool_requests] == ["first", "second"]
    assert agent.history[2].tool_call_id == "first"
    assert agent.history[2].content == "step-1"
    assert agent.history[3].tool_call_id == "second"
    assert agent.history[3].content == "step-2"
    assert_history_valid(agent.history)


def test_thought_signature_preserved_in_history_and_next_send() -> None:
    registry = ToolRegistry()
    _register(
        registry,
        "noop",
        "No-op.",
        {"type": "object", "properties": {}, "additionalProperties": False},
        lambda: "ok",
    )
    llm = FakeLLM(
        [
            tool_call_response("c1", "noop", {}, thought_signature="sig-abc-123"),
            text_response("Done."),
        ]
    )
    agent = _make_agent(llm, registry)

    agent.run("Check thought signature.")

    assert agent.history[1].tool_requests[0].thought_signature == "sig-abc-123"
    second_call = llm.calls[1]
    assert second_call.messages[1].tool_requests[0].thought_signature == "sig-abc-123"
    assert_history_valid(agent.history)


def test_sandbox_error_mid_turn_leaves_no_half_turn(tmp_path: Path) -> None:
    workspace = Workspace(root=tmp_path, run_id="test-run", files=frozenset())
    sandbox = FakeSandbox([SandboxError("docker unavailable")])
    registry = build_default_registry(workspace, sandbox, "loop", DEFAULT_LIMITS)

    llm = FakeLLM(
        [
            tool_calls_response(
                [
                    ToolRequest(id="c1", name="list_files", arguments={}),
                    ToolRequest(id="c2", name="run_tests", arguments={}),
                ]
            ),
            text_response("Should never be reached."),
        ]
    )
    agent = _make_agent(llm, registry)

    with pytest.raises(SandboxError, match="docker unavailable"):
        agent.run("List and test.")

    assert len(agent.history) == 1
    assert agent.history[0].role == "user"
    assert_history_valid(agent.history)


def test_api_error_on_later_call_keeps_earlier_history() -> None:
    registry = ToolRegistry()
    _register(
        registry,
        "noop",
        "No-op.",
        {"type": "object", "properties": {}, "additionalProperties": False},
        lambda: "ok",
    )
    llm = FakeLLM(
        [
            tool_call_response("c1", "noop", {}),
            APIError("upstream 500"),
        ]
    )
    agent = _make_agent(llm, registry)

    with pytest.raises(APIError, match="upstream 500"):
        agent.run("Fail on second turn.")

    assert len(agent.history) == 3
    assert [m.role for m in agent.history] == ["user", "assistant", "tool"]
    assert_history_valid(agent.history)


def test_history_returns_deep_copy() -> None:
    registry = ToolRegistry()
    _register(
        registry,
        "noop",
        "No-op.",
        {
            "type": "object",
            "properties": {"meta": {"type": "object"}},
            "additionalProperties": False,
        },
        lambda meta: "ok",
    )
    llm = FakeLLM(
        [
            tool_call_response("c1", "noop", {"meta": {"k": "v"}}),
            text_response("Done."),
        ]
    )
    agent = _make_agent(llm, registry)

    agent.run("Check copy.")

    snapshot = agent.history
    args = snapshot[1].tool_requests[0].arguments
    assert isinstance(args, dict)
    args["meta"]["k"] = "mutated"

    fresh_args = agent.history[1].tool_requests[0].arguments
    assert isinstance(fresh_args, dict)
    assert fresh_args["meta"]["k"] == "v"
    assert_history_valid(agent.history)
