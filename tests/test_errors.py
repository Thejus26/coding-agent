"""Unit tests for the coding_agent exception hierarchy."""

import pytest

from coding_agent.errors import (
    APIError,
    CodingAgentError,
    ConfigError,
    InvalidArgumentsError,
    LLMError,
    LLMTimeoutError,
    MaxIterationsError,
    RateLimitError,
    SandboxError,
    TaskError,
    ToolError,
    ToolExecutionError,
    UnknownToolError,
)


@pytest.mark.parametrize(
    ("exc_cls", "parent_cls"),
    [
        (CodingAgentError, Exception),
        (ToolError, CodingAgentError),
        (UnknownToolError, ToolError),
        (InvalidArgumentsError, ToolError),
        (ToolExecutionError, ToolError),
        (LLMError, CodingAgentError),
        (APIError, LLMError),
        (RateLimitError, LLMError),
        (LLMTimeoutError, LLMError),
        (MaxIterationsError, CodingAgentError),
        (ConfigError, CodingAgentError),
        (SandboxError, CodingAgentError),
        (TaskError, CodingAgentError),
    ],
)
def test_inheritance_tree(exc_cls: type[BaseException], parent_cls: type[BaseException]) -> None:
    assert exc_cls.__bases__ == (parent_cls,)


def test_cause_is_preserved_with_from() -> None:
    root = ValueError("underlying issue")
    with pytest.raises(ToolExecutionError) as exc_info:
        try:
            raise root
        except ValueError as exc:
            raise ToolExecutionError("tool failed") from exc
    assert exc_info.value.__cause__ is root


def test_max_iterations_error_stores_count_and_message() -> None:
    err = MaxIterationsError(15)
    assert err.iterations == 15
    assert "15" in str(err)
