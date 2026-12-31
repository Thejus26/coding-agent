"""Configuration loading and validation for the coding agent."""

from __future__ import annotations

import math
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from io import StringIO
from pathlib import Path
from urllib.parse import ParseResult, urlparse

from dotenv import dotenv_values
from dotenv.parser import parse_stream

from coding_agent.errors import ConfigError

DEFAULT_LLM_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
DEFAULT_MODEL_NAME = "gemini-3.5-flash-lite"
DEFAULT_MAX_ITERATIONS = 15
DEFAULT_MAX_TEST_RUNS = 5
DEFAULT_TEST_TIMEOUT_SECONDS = 60
DEFAULT_SANDBOX_IMAGE = "coding-agent-sandbox"
DEFAULT_LLM_TIMEOUT_SECONDS = 30.0
DEFAULT_LLM_MAX_RETRIES = 2

MIN_ITERATIONS = 1
MAX_ITERATIONS_LIMIT = 50
MIN_TEST_RUNS = 1
MAX_TEST_RUNS_LIMIT = 20
MIN_TEST_TIMEOUT_SECONDS = 1
MAX_TEST_TIMEOUT_SECONDS = 600
MIN_LLM_TIMEOUT_SECONDS = 0.1
MAX_LLM_TIMEOUT_SECONDS = 120.0
MIN_LLM_RETRIES = 0
MAX_LLM_RETRIES_LIMIT = 5

# Constants only (not configurable via environment variables)
MAX_FILE_CHARS = 8000
MAX_OBSERVATION_CHARS = 8000
MAX_LLM_RESPONSE_BYTES = 5 * 1024 * 1024  # 5 MiB
SANDBOX_OUTPUT_LIMIT_BYTES = 64 * 1024  # 64 KiB
SANDBOX_MEMORY = "512m"  # provisional until subtask 3.5.5
SANDBOX_CPUS = 1  # provisional until subtask 3.5.5
SANDBOX_PIDS_LIMIT = 128  # provisional until subtask 3.5.5

# Image reference: [host[:port]/]name[/name...][:tag][@sha256:digest].
_HOST = r"[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?(?::[0-9]+)?"
_NAME = r"[a-z0-9]+(?:(?:\.|__|_|-+)[a-z0-9]+)*"
_IMAGE_REF_RE = re.compile(
    rf"(?:{_HOST}/)?{_NAME}(?:/{_NAME})*(?::\w[\w.-]{{0,127}})?(?:@sha256:[0-9a-f]{{64}})?",
    re.ASCII,
)


@dataclass(frozen=True)
class Settings:
    """Validated runtime settings for the coding agent."""

    llm_api_key: str = field(repr=False)
    llm_base_url: str = field(default=DEFAULT_LLM_BASE_URL, repr=False)
    model_name: str = DEFAULT_MODEL_NAME
    max_iterations: int = DEFAULT_MAX_ITERATIONS
    max_test_runs: int = DEFAULT_MAX_TEST_RUNS
    test_timeout_seconds: int = DEFAULT_TEST_TIMEOUT_SECONDS
    sandbox_image: str = DEFAULT_SANDBOX_IMAGE
    llm_timeout_seconds: float = DEFAULT_LLM_TIMEOUT_SECONDS
    llm_max_retries: int = DEFAULT_LLM_MAX_RETRIES


# In this module a ConfigError that replaces another exception is raised after the except block,
# not inside it: "from None" hides the original but keeps it, with its secrets, on __context__.


def _read_env_file(env_file: Path) -> Mapping[str, str | None]:
    """Read key-value pairs from a dotenv file without interpolation or side effects."""
    content: str | None = None
    try:
        content = env_file.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeDecodeError):
        pass
    if content is None:
        raise ConfigError(f"Could not read env file '{env_file.name}' as UTF-8.")

    # dotenv_values skips a line it cannot parse, which would silently select a default.
    for binding in parse_stream(StringIO(content)):
        if binding.error:
            source = binding.original.string
            blank_lines = source[: len(source) - len(source.lstrip())].count("\n")
            line = binding.original.line + blank_lines
            raise ConfigError(f"Could not parse line {line} of env file '{env_file.name}'.")

    return dotenv_values(stream=StringIO(content), interpolate=False)


def _get_raw(name: str, file_values: Mapping[str, str | None]) -> str | None:
    """Return raw value for `name` (process env wins over file); blank counts as missing."""
    for raw in (os.environ.get(name), file_values.get(name)):
        if raw is not None and raw.strip():
            return raw.strip()
    return None


def _require_str(name: str, file_values: Mapping[str, str | None]) -> str:
    """Return a required non-blank string setting."""
    value = _get_raw(name, file_values)
    if value is None:
        raise ConfigError(f"Missing required environment variable: {name}.")
    return value


def _validate_api_key(value: str) -> str:
    """Ensure LLM_API_KEY contains only printable ASCII characters."""
    if not all(33 <= ord(ch) <= 126 for ch in value):
        raise ConfigError("LLM_API_KEY must contain only printable ASCII characters.")
    return value


def _validate_base_url(value: str) -> str:
    """Ensure LLM_BASE_URL is a safe https URL without credentials, query, or fragment."""
    if any(ch.isspace() or ch == "\\" for ch in value):
        raise ConfigError("LLM_BASE_URL must not contain whitespace or backslashes.")
    if not (value.isascii() and value.isprintable()):
        raise ConfigError("LLM_BASE_URL must contain only printable ASCII characters.")
    parsed: ParseResult | None
    try:
        parsed = urlparse(value)
        _ = parsed.port  # raises on a non-numeric or out-of-range port
    except ValueError:
        parsed = None
    if parsed is None:
        raise ConfigError("LLM_BASE_URL is not a valid URL.")
    if parsed.scheme != "https":
        raise ConfigError("LLM_BASE_URL must use https.")
    if not parsed.hostname:
        raise ConfigError("LLM_BASE_URL must include a host.")
    if parsed.username is not None or parsed.password is not None:
        raise ConfigError("LLM_BASE_URL must not contain credentials.")
    if parsed.query or parsed.fragment or "?" in value or "#" in value:
        raise ConfigError("LLM_BASE_URL must not contain a query string or fragment.")
    return value


def _validate_sandbox_image(value: str) -> str:
    """Ensure SANDBOX_IMAGE looks like a valid Docker image reference."""
    if not _IMAGE_REF_RE.fullmatch(value):
        raise ConfigError(
            "SANDBOX_IMAGE must be a valid image reference without leading '-', spaces, "
            "or control characters."
        )
    return value


def _parse_int(
    name: str,
    file_values: Mapping[str, str | None],
    default: int,
    min_value: int,
    max_value: int,
) -> int:
    """Parse and range-check an integer setting."""
    raw = _get_raw(name, file_values)
    if raw is None:
        return default
    parsed: int | None
    try:
        parsed = int(raw)
    except ValueError:
        parsed = None
    if parsed is None or not min_value <= parsed <= max_value:
        raise ConfigError(f"{name} must be an integer between {min_value} and {max_value}.")
    return parsed


def _parse_float(
    name: str,
    file_values: Mapping[str, str | None],
    default: float,
    min_value: float,
    max_value: float,
) -> float:
    """Parse and range-check a finite float setting."""
    raw = _get_raw(name, file_values)
    if raw is None:
        return default
    parsed: float | None
    try:
        parsed = float(raw)
    except ValueError:
        parsed = None
    if parsed is None or not math.isfinite(parsed) or not min_value <= parsed <= max_value:
        raise ConfigError(f"{name} must be a finite number between {min_value} and {max_value}.")
    return parsed


def load_settings(env_file: Path = Path(".env")) -> Settings:
    """Load and validate Settings from process environment and optional env file."""
    file_values = _read_env_file(env_file)

    llm_api_key = _validate_api_key(_require_str("LLM_API_KEY", file_values))
    llm_base_url = _validate_base_url(_get_raw("LLM_BASE_URL", file_values) or DEFAULT_LLM_BASE_URL)
    model_name = _get_raw("MODEL_NAME", file_values) or DEFAULT_MODEL_NAME
    sandbox_image = _validate_sandbox_image(
        _get_raw("SANDBOX_IMAGE", file_values) or DEFAULT_SANDBOX_IMAGE
    )

    return Settings(
        llm_api_key=llm_api_key,
        llm_base_url=llm_base_url,
        model_name=model_name,
        max_iterations=_parse_int(
            "MAX_ITERATIONS",
            file_values,
            DEFAULT_MAX_ITERATIONS,
            MIN_ITERATIONS,
            MAX_ITERATIONS_LIMIT,
        ),
        max_test_runs=_parse_int(
            "MAX_TEST_RUNS",
            file_values,
            DEFAULT_MAX_TEST_RUNS,
            MIN_TEST_RUNS,
            MAX_TEST_RUNS_LIMIT,
        ),
        test_timeout_seconds=_parse_int(
            "TEST_TIMEOUT_SECONDS",
            file_values,
            DEFAULT_TEST_TIMEOUT_SECONDS,
            MIN_TEST_TIMEOUT_SECONDS,
            MAX_TEST_TIMEOUT_SECONDS,
        ),
        sandbox_image=sandbox_image,
        llm_timeout_seconds=_parse_float(
            "LLM_TIMEOUT_SECONDS",
            file_values,
            DEFAULT_LLM_TIMEOUT_SECONDS,
            MIN_LLM_TIMEOUT_SECONDS,
            MAX_LLM_TIMEOUT_SECONDS,
        ),
        llm_max_retries=_parse_int(
            "LLM_MAX_RETRIES",
            file_values,
            DEFAULT_LLM_MAX_RETRIES,
            MIN_LLM_RETRIES,
            MAX_LLM_RETRIES_LIMIT,
        ),
    )
