"""Unit tests for coding_agent.config."""

from __future__ import annotations

import os
import traceback
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from coding_agent import config
from coding_agent.config import load_settings
from coding_agent.errors import ConfigError

_FAKE_KEY = "sk-test-fake-key-12345"
_KEY_LINE = f"LLM_API_KEY={_FAKE_KEY}\n"
_DEFAULT_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
_DIGEST = "a" * 64

_ENV_VARS = [
    "LLM_API_KEY",
    "LLM_BASE_URL",
    "MODEL_NAME",
    "MAX_ITERATIONS",
    "MAX_TEST_RUNS",
    "TEST_TIMEOUT_SECONDS",
    "SANDBOX_IMAGE",
    "LLM_TIMEOUT_SECONDS",
    "LLM_MAX_RETRIES",
]


@pytest.fixture(autouse=True)
def _isolate(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for var in _ENV_VARS:
        monkeypatch.delenv(var, raising=False)
    # So that even the default Path(".env") can never reach the real one.
    monkeypatch.chdir(tmp_path)


def _write_env(tmp_path: Path, text: str, encoding: str = "utf-8") -> Path:
    env_file = tmp_path / ".env"
    env_file.write_text(text, encoding=encoding)
    return env_file


def _load_error(env_file: Path) -> ConfigError:
    """Load `env_file`, expecting a ConfigError that carries no chained exception."""
    with pytest.raises(ConfigError) as exc_info:
        load_settings(env_file)
    assert exc_info.value.__cause__ is None
    assert exc_info.value.__context__ is None
    return exc_info.value


def test_defaults_from_file_with_only_key(tmp_path: Path) -> None:
    settings = load_settings(_write_env(tmp_path, _KEY_LINE))

    assert settings.llm_api_key == _FAKE_KEY
    assert settings.llm_base_url == _DEFAULT_URL
    assert settings.model_name == "gemini-3.5-flash-lite"
    assert settings.max_iterations == 15
    assert settings.max_test_runs == 5
    assert settings.test_timeout_seconds == 60
    assert settings.sandbox_image == "coding-agent-sandbox"
    assert settings.llm_timeout_seconds == 30.0
    assert settings.llm_max_retries == 2
    assert _FAKE_KEY not in repr(settings)
    assert _DEFAULT_URL not in repr(settings)


def test_constants() -> None:
    assert config.MAX_FILE_CHARS == 8000
    assert config.MAX_OBSERVATION_CHARS == 8000
    assert config.MAX_FILE_CHARS <= config.MAX_OBSERVATION_CHARS
    assert config.MAX_LLM_RESPONSE_BYTES == 5 * 1024 * 1024
    assert config.SANDBOX_MEMORY == "512m"
    assert config.SANDBOX_CPUS == 1
    assert config.SANDBOX_PIDS_LIMIT == 128


def test_default_env_file_is_in_working_directory(tmp_path: Path) -> None:
    _write_env(tmp_path, _KEY_LINE)
    assert load_settings().llm_api_key == _FAKE_KEY


def test_environment_only_without_env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_API_KEY", _FAKE_KEY)
    assert load_settings(tmp_path / "missing.env").llm_api_key == _FAKE_KEY


def test_all_values_from_file(tmp_path: Path) -> None:
    env_file = _write_env(
        tmp_path,
        _KEY_LINE + "LLM_BASE_URL=https://example.com:8443/v1\n"
        "MODEL_NAME=file-model\nMAX_ITERATIONS=10\nMAX_TEST_RUNS=2\n"
        "TEST_TIMEOUT_SECONDS=30\nSANDBOX_IMAGE=file-image\n"
        "LLM_TIMEOUT_SECONDS=12.5\nLLM_MAX_RETRIES=1\n",
    )
    settings = load_settings(env_file)

    assert settings.llm_base_url == "https://example.com:8443/v1"
    assert settings.model_name == "file-model"
    assert settings.max_iterations == 10
    assert settings.max_test_runs == 2
    assert settings.test_timeout_seconds == 30
    assert settings.sandbox_image == "file-image"
    assert settings.llm_timeout_seconds == 12.5
    assert settings.llm_max_retries == 1


def test_env_overrides_file_and_all_fields(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env_file = _write_env(tmp_path, _KEY_LINE + "MODEL_NAME=file-model\nMAX_ITERATIONS=10\n")
    monkeypatch.setenv("LLM_API_KEY", "env-key")
    monkeypatch.setenv("MODEL_NAME", "env-model")
    monkeypatch.setenv("LLM_BASE_URL", "https://example.com/v1")
    monkeypatch.setenv("MAX_ITERATIONS", "20")
    monkeypatch.setenv("MAX_TEST_RUNS", "7")
    monkeypatch.setenv("TEST_TIMEOUT_SECONDS", "90")
    monkeypatch.setenv("SANDBOX_IMAGE", "my-registry/agent:v1.0")
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "45.5")
    monkeypatch.setenv("LLM_MAX_RETRIES", "3")

    before = dict(os.environ)
    settings = load_settings(env_file)
    assert dict(os.environ) == before

    assert settings.llm_api_key == "env-key"
    assert settings.model_name == "env-model"
    assert settings.llm_base_url == "https://example.com/v1"
    assert settings.max_iterations == 20
    assert settings.max_test_runs == 7
    assert settings.test_timeout_seconds == 90
    assert settings.sandbox_image == "my-registry/agent:v1.0"
    assert settings.llm_timeout_seconds == 45.5
    assert settings.llm_max_retries == 3


def test_blank_environment_value_falls_back_to_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_file = _write_env(tmp_path, _KEY_LINE + "MAX_TEST_RUNS=2\n")
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setenv("MAX_TEST_RUNS", "  ")

    settings = load_settings(env_file)

    assert settings.llm_api_key == _FAKE_KEY
    assert settings.max_test_runs == 2


@pytest.mark.parametrize("text", ["", "LLM_API_KEY=   \n"])
def test_missing_or_blank_api_key_raises(tmp_path: Path, text: str) -> None:
    error = _load_error(_write_env(tmp_path, text))
    assert str(error) == "Missing required environment variable: LLM_API_KEY."


@pytest.mark.parametrize("bad_key", ["sk-\u00e9-secret", "sk secret", "sk-\x01secret"])
def test_unsafe_api_key_raises_without_leaking(tmp_path: Path, bad_key: str) -> None:
    error = _load_error(_write_env(tmp_path, f"LLM_API_KEY={bad_key}\n"))
    assert str(error) == "LLM_API_KEY must contain only printable ASCII characters."


def test_blank_optional_value_uses_default(tmp_path: Path) -> None:
    env_file = _write_env(tmp_path, _KEY_LINE + "MAX_ITERATIONS=   \nLLM_BASE_URL=\n")
    settings = load_settings(env_file)
    assert settings.max_iterations == 15
    assert settings.llm_base_url == _DEFAULT_URL


@pytest.mark.parametrize(
    ("var", "field", "value"),
    [
        ("MAX_ITERATIONS", "max_iterations", 1),
        ("MAX_ITERATIONS", "max_iterations", 50),
        ("MAX_TEST_RUNS", "max_test_runs", 1),
        ("MAX_TEST_RUNS", "max_test_runs", 20),
        ("TEST_TIMEOUT_SECONDS", "test_timeout_seconds", 1),
        ("TEST_TIMEOUT_SECONDS", "test_timeout_seconds", 600),
        ("LLM_TIMEOUT_SECONDS", "llm_timeout_seconds", 0.1),
        ("LLM_TIMEOUT_SECONDS", "llm_timeout_seconds", 120.0),
        ("LLM_MAX_RETRIES", "llm_max_retries", 0),
        ("LLM_MAX_RETRIES", "llm_max_retries", 5),
    ],
)
def test_bounds_are_accepted(tmp_path: Path, var: str, field: str, value: float) -> None:
    settings = load_settings(_write_env(tmp_path, _KEY_LINE + f"{var}={value}\n"))
    assert getattr(settings, field) == value


_INT_RANGES = {
    "MAX_ITERATIONS": "1 and 50",
    "MAX_TEST_RUNS": "1 and 20",
    "TEST_TIMEOUT_SECONDS": "1 and 600",
    "LLM_MAX_RETRIES": "0 and 5",
}


@pytest.mark.parametrize(
    ("var", "bad_value"),
    [
        ("MAX_ITERATIONS", "abc"),
        ("MAX_ITERATIONS", "0"),
        ("MAX_ITERATIONS", "51"),
        ("MAX_TEST_RUNS", "abc"),
        ("MAX_TEST_RUNS", "0"),
        ("MAX_TEST_RUNS", "21"),
        ("TEST_TIMEOUT_SECONDS", "0"),
        ("TEST_TIMEOUT_SECONDS", "601"),
        ("LLM_MAX_RETRIES", "-1"),
        ("LLM_MAX_RETRIES", "6"),
    ],
)
def test_invalid_integers_raise_without_leaking_value(
    tmp_path: Path, var: str, bad_value: str
) -> None:
    error = _load_error(_write_env(tmp_path, _KEY_LINE + f"{var}={bad_value}\n"))
    assert str(error) == f"{var} must be an integer between {_INT_RANGES[var]}."


@pytest.mark.parametrize("bad_value", ["abc", "nan", "inf", "0", "121"])
def test_invalid_timeout_raises_without_leaking_value(tmp_path: Path, bad_value: str) -> None:
    env_file = _write_env(tmp_path, _KEY_LINE + f"LLM_TIMEOUT_SECONDS={bad_value}\n")
    error = _load_error(env_file)
    assert str(error) == "LLM_TIMEOUT_SECONDS must be a finite number between 0.1 and 120.0."


_NOT_HTTPS = "LLM_BASE_URL must use https."
_NO_HOST = "LLM_BASE_URL must include a host."
_CREDENTIALS = "LLM_BASE_URL must not contain credentials."
_QUERY = "LLM_BASE_URL must not contain a query string or fragment."
_SPACES = "LLM_BASE_URL must not contain whitespace or backslashes."
_NOT_ASCII = "LLM_BASE_URL must contain only printable ASCII characters."
_INVALID = "LLM_BASE_URL is not a valid URL."


@pytest.mark.parametrize(
    ("bad_url", "message"),
    [
        ("http://example.com/v1", _NOT_HTTPS),
        ("https:///no-host", _NO_HOST),
        ("https://user:s3cret@example.com/v1", _CREDENTIALS),
        ("https://example.com/v1?key=s3cret", _QUERY),
        ("https://example.com/v1#s3cret", _QUERY),
        ("https://example.com/v1 s3cret", _SPACES),
        ("https://example.com\\s3cret", _SPACES),
        ("https://exa\x01mple.com", _NOT_ASCII),
        ("https://exa\u200bmple.com", _NOT_ASCII),
        ("https://user:s3cret@ex\u2100ample.com/v1", _NOT_ASCII),
        ("https://[", _INVALID),
        ("https://user:s3cret@[", _INVALID),
        ("https://example.com:s3cret/v1", _INVALID),
        ("https://example.com:99999", _INVALID),
    ],
)
def test_unsafe_base_url_raises_without_leaking(tmp_path: Path, bad_url: str, message: str) -> None:
    error = _load_error(_write_env(tmp_path, _KEY_LINE + f"LLM_BASE_URL={bad_url}\n"))
    assert str(error) == message
    formatted = "".join(traceback.format_exception(type(error), error, error.__traceback__))
    assert "s3cret" not in formatted
    assert _FAKE_KEY not in formatted


@pytest.mark.parametrize(
    "bad_image",
    [
        "-malicious",
        "image with space",
        "bad\x00image",
        "https://example.com/img",
        "name:",
        "a//b",
        "a@",
        "name@sha256:abc",
        "Upper/Case",
    ],
)
def test_unsafe_sandbox_image_raises_without_leaking(tmp_path: Path, bad_image: str) -> None:
    error = _load_error(_write_env(tmp_path, _KEY_LINE + f"SANDBOX_IMAGE={bad_image}\n"))
    assert str(error) == (
        "SANDBOX_IMAGE must be a valid image reference without leading '-', spaces, "
        "or control characters."
    )


@pytest.mark.parametrize(
    "image",
    [
        "python:3.10-slim",
        "localhost:5000/team/agent_sandbox",
        "ghcr.io/org/img:1.0",
        f"python@sha256:{_DIGEST}",
    ],
)
def test_valid_sandbox_image_is_accepted(tmp_path: Path, image: str) -> None:
    env_file = _write_env(tmp_path, _KEY_LINE + f"SANDBOX_IMAGE={image}\n")
    assert load_settings(env_file).sandbox_image == image


@pytest.mark.parametrize(
    ("text", "line"),
    [
        (_KEY_LINE + 'LLM_BASE_URL="https://proxy.example.com/v1\n', 2),
        (_KEY_LINE + '\n\nMAX_TEST_RUNS="1\n', 4),
    ],
)
def test_unparsable_line_raises_without_leaking(tmp_path: Path, text: str, line: int) -> None:
    error = _load_error(_write_env(tmp_path, text))
    assert str(error) == f"Could not parse line {line} of env file '.env'."


def test_non_utf8_env_file_raises_without_leaking(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_bytes(_KEY_LINE.encode() + b"\xff")
    assert str(_load_error(env_file)) == "Could not read env file '.env' as UTF-8."


def test_directory_as_env_file_raises(tmp_path: Path) -> None:
    folder = tmp_path / "folder.env"
    folder.mkdir()
    assert str(_load_error(folder)) == "Could not read env file 'folder.env' as UTF-8."


def test_permission_error_raises_config_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def deny(*args: object, **kwargs: object) -> str:
        raise PermissionError("denied")

    env_file = _write_env(tmp_path, _KEY_LINE)
    with monkeypatch.context() as patch:
        patch.setattr(Path, "exists", deny)
        patch.setattr(Path, "read_text", deny)
        error = _load_error(env_file)
    assert str(error) == "Could not read env file '.env' as UTF-8."


def test_bom_and_unexpanded_placeholders(tmp_path: Path) -> None:
    env_file = _write_env(
        tmp_path,
        "LLM_API_KEY=literal-${OTHER}-%WINVAR%\n",
        encoding="utf-8-sig",
    )
    assert load_settings(env_file).llm_api_key == "literal-${OTHER}-%WINVAR%"


def test_settings_is_frozen(tmp_path: Path) -> None:
    settings = load_settings(_write_env(tmp_path, _KEY_LINE))
    with pytest.raises(FrozenInstanceError):
        settings.max_iterations = 99  # type: ignore[misc]
