"""Unit tests for coding_agent.models."""

from dataclasses import FrozenInstanceError
from typing import Any

import pytest

from coding_agent.models import (
    LLMResponse,
    Message,
    TestResult,
    ToolRequest,
    ToolResult,
    ToolSchema,
)

# Each type with only its required fields.
REQUIRED: list[tuple[type, dict[str, Any]]] = [
    (ToolRequest, {"id": "call-1", "name": "read_file", "arguments": {"path": "a.py"}}),
    (Message, {"role": "user", "content": "Solve the task."}),
    (ToolResult, {"tool_call_id": "call-1", "content": "ok"}),
    (ToolSchema, {"name": "list_files", "description": "List.", "parameters": {}}),
    (LLMResponse, {"text": "Done."}),
    (
        TestResult,
        {
            "exit_code": 0,
            "passed": 3,
            "failed": 0,
            "errors": 0,
            "skipped": 0,
            "timed_out": False,
            "output": "3 passed",
        },
    ),
]
TYPE_IDS = [cls.__name__ for cls, _ in REQUIRED]


@pytest.mark.parametrize(("cls", "kwargs"), REQUIRED, ids=TYPE_IDS)
def test_construction_and_equality(cls: type, kwargs: dict[str, Any]) -> None:
    instance = cls(**kwargs)
    assert instance == cls(**kwargs)
    for name, value in kwargs.items():
        assert getattr(instance, name) == value


@pytest.mark.parametrize(("cls", "kwargs"), REQUIRED, ids=TYPE_IDS)
def test_types_are_immutable(cls: type, kwargs: dict[str, Any]) -> None:
    instance = cls(**kwargs)
    for name in kwargs:
        with pytest.raises(FrozenInstanceError):
            setattr(instance, name, kwargs[name])


@pytest.mark.parametrize(("cls", "kwargs"), REQUIRED, ids=TYPE_IDS)
def test_missing_required_field_is_rejected(cls: type, kwargs: dict[str, Any]) -> None:
    for missing in kwargs:
        with pytest.raises(TypeError, match=missing):
            cls(**{name: value for name, value in kwargs.items() if name != missing})


def test_optional_field_defaults() -> None:
    assert ToolRequest(id="c", name="n", arguments={}).thought_signature is None
    message = Message(role="user", content="")
    assert message.tool_requests == ()
    assert message.tool_call_id is None
    response = LLMResponse(text="")
    assert response.tool_requests == ()
    assert response.prompt_tokens is None
    assert response.completion_tokens is None


def test_tool_request_accepts_raw_string_arguments() -> None:
    req = ToolRequest(id="call-2", name="write_file", arguments="{bad json")
    assert req.arguments == "{bad json"


def test_test_result_is_not_collected() -> None:
    assert TestResult.__test__ is False
