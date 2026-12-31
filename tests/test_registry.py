"""Unit tests for the tool registry and JSON Schema argument validation."""

from __future__ import annotations

from typing import Any

import pytest

from coding_agent.errors import (
    InvalidArgumentsError,
    SandboxError,
    TaskError,
    ToolError,
    ToolExecutionError,
    UnknownToolError,
)
from coding_agent.models import ToolSchema
from coding_agent.tools.registry import ToolFunction, ToolRegistry


def _echo_schema(name: str = "echo") -> ToolSchema:
    return ToolSchema(
        name=name,
        description="Echo a message.",
        parameters={
            "type": "object",
            "properties": {
                "message": {"type": "string"},
                "count": {"type": "integer"},
            },
            "required": ["message"],
            "additionalProperties": False,
        },
    )


def _make_registry(
    handler: Any = None,
    schema: ToolSchema | None = None,
) -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(
        ToolFunction(
            schema=schema or _echo_schema(),
            handler=handler or (lambda message, count=1: f"{message}:{count}"),
        )
    )
    return registry


def test_valid_call_returns_handler_result() -> None:
    registry = _make_registry()
    assert registry.execute("echo", {"message": "hi", "count": 2}) == "hi:2"


def test_register_rejects_duplicate_name() -> None:
    registry = _make_registry()
    with pytest.raises(ValueError, match="already registered"):
        registry.register(ToolFunction(schema=_echo_schema(), handler=lambda **_: "ok"))


@pytest.mark.parametrize(
    ("parameters", "match"),
    [
        ("not-a-dict", "must be a JSON object"),
        ({"type": "object", "properties": {}}, "additionalProperties: false"),
        (
            {"type": "object", "properties": {}, "additionalProperties": True},
            "additionalProperties: false",
        ),
        (
            {"type": "not-a-type", "additionalProperties": False},
            "invalid JSON Schema",
        ),
        (
            {
                "type": "object",
                "properties": {"x": {"$ref": "https://example.com/schema.json"}},
                "additionalProperties": False,
            },
            "local '#' references",
        ),
        (
            {
                "type": "object",
                "properties": {"x": {"$dynamicRef": "https://example.com/dyn.json"}},
                "additionalProperties": False,
            },
            "local '#' references",
        ),
        (
            {
                "type": "object",
                "properties": {"x": {"anyOf": [{"$ref": "https://example.com/schema.json"}]}},
                "additionalProperties": False,
            },
            "local '#' references",
        ),
        (
            {
                "type": "object",
                "properties": {"x": {"$ref": "other.json"}},
                "additionalProperties": False,
            },
            "local '#' references",
        ),
        (
            {
                "type": "object",
                "properties": {"x": {"$ref": "file:///x.json"}},
                "additionalProperties": False,
            },
            "local '#' references",
        ),
    ],
)
def test_register_refuses_invalid_schemas(parameters: Any, match: str) -> None:
    registry = ToolRegistry()
    tool = ToolFunction(
        schema=ToolSchema(name="bad", description="Bad tool.", parameters=parameters),
        handler=lambda **_: "ok",
    )
    with pytest.raises(ValueError, match=match):
        registry.register(tool)


def test_schemas_preserves_order_and_mutation_does_not_loosen_validation() -> None:
    registry = ToolRegistry()
    first = _echo_schema("alpha")
    second = _echo_schema("beta")
    registry.register(ToolFunction(schema=first, handler=lambda **_: "a"))
    registry.register(ToolFunction(schema=second, handler=lambda **_: "b"))

    returned = registry.schemas()
    assert [s.name for s in returned] == ["alpha", "beta"]

    # Change nested objects, so that a shallow copy in register() would not pass.
    returned[0].parameters["required"].clear()
    returned[0].parameters["properties"]["extra"] = {}

    with pytest.raises(InvalidArgumentsError, match="missing required field 'message'"):
        registry.execute("alpha", {})
    with pytest.raises(InvalidArgumentsError, match="unexpected extra field"):
        registry.execute("alpha", {"message": "ok", "extra": 1})


def test_unknown_tool_sanitizes_control_characters() -> None:
    registry = _make_registry()
    with pytest.raises(UnknownToolError) as exc_info:
        registry.execute("bad\x00\n\ttool\x1b[31m", {})
    message = str(exc_info.value)
    assert "\x00" not in message
    assert "\n" not in message
    assert "\x1b" not in message
    assert "bad tool[31m" in message


def test_missing_wrong_type_and_extra_fields_do_not_run_handler() -> None:
    called = False

    def handler(**_: Any) -> str:
        nonlocal called
        called = True
        return "ok"

    registry = _make_registry(handler=handler)

    with pytest.raises(InvalidArgumentsError, match="missing required field 'message'"):
        registry.execute("echo", {})
    with pytest.raises(InvalidArgumentsError, match="field 'count' failed rule 'type'"):
        registry.execute("echo", {"message": "ok", "count": "secret-val"})
    with pytest.raises(InvalidArgumentsError, match="unexpected extra field"):
        registry.execute("echo", {"message": "ok", "made_up_key": "secret-val"})

    assert called is False


@pytest.mark.parametrize(
    "arguments",
    [
        '{"message": "hi"}',
        "{not json",
        ["message"],
        123,
        None,
    ],
)
def test_non_object_and_string_arguments_rejected(arguments: Any) -> None:
    registry = _make_registry()
    with pytest.raises(InvalidArgumentsError, match="expected a JSON object"):
        registry.execute("echo", arguments)


def test_deeply_nested_arguments_do_not_crash_validator() -> None:
    schema = ToolSchema(
        name="nested",
        description="Nested object.",
        parameters={
            "$defs": {
                "node": {
                    "type": "object",
                    "properties": {"a": {"$ref": "#/$defs/node"}},
                    "additionalProperties": False,
                }
            },
            "type": "object",
            "properties": {"data": {"$ref": "#/$defs/node"}},
            "additionalProperties": False,
        },
    )
    registry = _make_registry(schema=schema)

    payload: dict[str, Any] = {}
    cursor = payload
    for _ in range(1500):
        nxt: dict[str, Any] = {}
        cursor["a"] = nxt
        cursor = nxt

    with pytest.raises(InvalidArgumentsError, match="could not be validated"):
        registry.execute("nested", {"data": payload})


def test_handler_errors_and_non_string_result() -> None:
    def raise_tool_error(**_: Any) -> str:
        raise ToolError("domain failure")

    def raise_sandbox_error(**_: Any) -> str:
        raise SandboxError("docker unavailable")

    def raise_key_error(**_: Any) -> str:
        raise KeyError("secret-key")

    def return_non_str(**_: Any) -> Any:
        return 42

    reg_tool = _make_registry(handler=raise_tool_error)
    with pytest.raises(ToolError, match="domain failure"):
        reg_tool.execute("echo", {"message": "hi"})

    reg_sandbox = _make_registry(handler=raise_sandbox_error)
    with pytest.raises(SandboxError, match="docker unavailable"):
        reg_sandbox.execute("echo", {"message": "hi"})

    reg_key = _make_registry(handler=raise_key_error)
    with pytest.raises(ToolExecutionError, match=r"^Tool execution failed\.$") as exc_info:
        reg_key.execute("echo", {"message": "hi"})
    assert isinstance(exc_info.value.__cause__, KeyError)

    reg_non_str = _make_registry(handler=return_non_str)
    with pytest.raises(ToolExecutionError, match=r"^Tool execution failed\.$"):
        reg_non_str.execute("echo", {"message": "hi"})


@pytest.mark.parametrize("error", [KeyboardInterrupt(), TaskError("bad task")])
def test_interrupt_and_project_errors_propagate_unchanged(error: BaseException) -> None:
    def handler(**_: Any) -> str:
        raise error

    registry = _make_registry(handler=handler)
    with pytest.raises(type(error)) as info:
        registry.execute("echo", {"message": "hi"})
    assert info.value is error


def test_model_chosen_key_in_error_path_is_redacted() -> None:
    schema = ToolSchema(
        name="echo",
        description="Take a map.",
        parameters={
            "type": "object",
            "properties": {
                "env": {"type": "object", "additionalProperties": {"type": "string"}},
            },
            "additionalProperties": False,
        },
    )
    registry = _make_registry(handler=lambda **_: "ok", schema=schema)

    with pytest.raises(InvalidArgumentsError) as info:
        registry.execute("echo", {"env": {"SECRET_KEY": 1}})
    assert str(info.value) == "Invalid arguments: field 'env.<field>' failed rule 'type'."


def test_validation_messages_omit_rejected_values_and_unknown_keys() -> None:
    registry = _make_registry()

    with pytest.raises(InvalidArgumentsError) as exc_type:
        registry.execute("echo", {"message": "ok", "count": "SUPER_SECRET_VALUE"})
    assert "SUPER_SECRET_VALUE" not in str(exc_type.value)

    with pytest.raises(InvalidArgumentsError) as exc_extra:
        registry.execute("echo", {"message": "ok", "SECRET_KEY": "SECRET_VAL"})
    assert "SECRET_KEY" not in str(exc_extra.value)
    assert "SECRET_VAL" not in str(exc_extra.value)
