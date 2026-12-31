"""Custom exception hierarchy for the coding agent."""


class CodingAgentError(Exception):
    """Base exception for all coding agent errors."""


class ToolError(CodingAgentError):
    """Base exception for tool lookup, argument, and execution errors."""


class UnknownToolError(ToolError):
    """Raised when the model requests a tool that does not exist."""


class InvalidArgumentsError(ToolError):
    """Raised when tool arguments fail schema or validation checks."""


class ToolExecutionError(ToolError):
    """Raised when a tool fails while executing."""


class LLMError(CodingAgentError):
    """Base exception for LLM client and API errors."""


class APIError(LLMError):
    """Raised when the LLM API returns an error response."""


class RateLimitError(LLMError):
    """Raised when the LLM API rate limit is exceeded."""


class LLMTimeoutError(LLMError):
    """Raised when an LLM request times out."""


class MaxIterationsError(CodingAgentError):
    """Raised when the agent reaches the configured maximum iteration count."""

    def __init__(self, iterations: int) -> None:
        self.iterations = iterations
        super().__init__(f"Agent reached the maximum number of iterations ({iterations}).")


class ConfigError(CodingAgentError):
    """Raised when configuration loading or validation fails."""


class SandboxError(CodingAgentError):
    """Raised when the Docker sandbox cannot run or fails unexpectedly."""


class TaskError(CodingAgentError):
    """Raised when a task definition or workspace is invalid."""
