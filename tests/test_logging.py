"""Tests for structured logging in Agent.run()."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pytest

from coding_agent.agent import MIN_OBSERVATION_CHARS, Agent
from coding_agent.errors import APIError, SandboxError
from coding_agent.models import LLMResponse, Message, TestResult, ToolRequest, ToolSchema
from coding_agent.tools import ToolLimits, build_default_registry
from coding_agent.tools.registry import ToolFunction, ToolRegistry
from coding_agent.workspace import Workspace, create_workspace
from tests.fakes import FakeSandbox

_DEFAULT_MAX_OBS = 2000


class _FakeLLM:
    def __init__(self, responses: list[LLMResponse | Exception]) -> None:
        self._responses = list(responses)

    def send(
        self,
        messages: list[Message],
        tools: list[ToolSchema],
        system_prompt: str,
    ) -> LLMResponse:
        if not self._responses:
            raise AssertionError("No fake LLM responses remaining.")
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def _schema(name: str, properties: dict[str, Any] | None = None) -> ToolSchema:
    return ToolSchema(
        name=name,
        description=f"{name} tool",
        parameters={
            "type": "object",
            "properties": properties or {},
            "additionalProperties": False,
        },
    )


def _register(
    registry: ToolRegistry,
    name: str,
    handler: Any,
    properties: dict[str, Any] | None = None,
) -> None:
    registry.register(ToolFunction(schema=_schema(name, properties), handler=handler))


def _make_agent(
    responses: list[LLMResponse | Exception],
    registry: ToolRegistry,
    max_observation_chars: int = _DEFAULT_MAX_OBS,
) -> Agent:
    return Agent(
        llm=_FakeLLM(responses),  # type: ignore[arg-type]
        registry=registry,
        system_prompt="You are a coding assistant.",
        max_iterations=10,
        max_observation_chars=max_observation_chars,
    )


def _agent_messages(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == "coding_agent.agent"]


def _real_registry(
    sample_task_dir: Path, tmp_path: Path, max_file_chars: int = 8000
) -> tuple[Workspace, ToolRegistry]:
    workspace = create_workspace(
        sample_task_dir, ["solution/app.py"], tmp_path / "ws", run_id="log"
    )
    sandbox = FakeSandbox(
        [
            TestResult(
                exit_code=0,
                passed=2,
                failed=0,
                errors=0,
                skipped=0,
                timed_out=False,
                output="SECRET_TEST_OUTPUT",
            )
        ]
    )
    limits = ToolLimits(max_file_chars=max_file_chars, max_observation_chars=8000, max_test_runs=5)
    return workspace, build_default_registry(workspace, sandbox, "loop", limits)


def test_full_fix_run_logs_steps_and_tool_calls(
    sample_task_dir: Path, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    _, registry = _real_registry(sample_task_dir, tmp_path)

    agent = _make_agent(
        [
            LLMResponse(
                text="",
                tool_requests=(
                    ToolRequest(id="1", name="read_file", arguments={"path": "solution/app.py"}),
                ),
            ),
            LLMResponse(
                text="",
                tool_requests=(
                    ToolRequest(
                        id="2",
                        name="write_file",
                        arguments={"path": "solution/app.py", "content": "def f(): return 1"},
                    ),
                    ToolRequest(id="3", name="run_tests", arguments={}),
                ),
            ),
            LLMResponse(text="Done."),
        ],
        registry,
    )

    with caplog.at_level(logging.DEBUG):
        assert agent.run("Fix f") == "Done."

    messages = _agent_messages(caplog)
    assert messages[0] == "step=1 requested_tools=read_file"
    assert messages[1].startswith("tool_call name=read_file path=solution/app.py duration_ms=")
    assert " ok=true result_chars=" in messages[1]
    assert messages[2] == "step=2 requested_tools=write_file,run_tests"
    assert messages[3].startswith("tool_call name=write_file path=solution/app.py duration_ms=")
    assert " ok=true result_chars=" in messages[3]
    assert messages[4].startswith("tool_call name=run_tests path=- duration_ms=")
    assert " ok=true result_chars=" in messages[4]
    assert messages[5] == "step=3 requested_tools=-"

    run_lines = [m for m in caplog.messages if m.startswith("Test run 1/5 finished: passed=2")]
    assert len(run_lines) == 1
    for private in ("def f(): return 1", "SECRET_TEST_OUTPUT", "Fix f", str(tmp_path)):
        assert private not in caplog.text


@pytest.mark.parametrize(
    "bad_path",
    [
        r"C:\Users\alice\secret\passwords.txt",
        "/home/alice/.ssh/id_rsa",
        "home/alice/.ssh/id_rsa",
        "API_KEY=AIzaSyFAKE_SECRET_KEY_123456",
    ],
)
@pytest.mark.parametrize("tool", ["read_file", "write_file"])
def test_refused_path_is_never_logged(
    sample_task_dir: Path,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    tool: str,
    bad_path: str,
) -> None:
    _, registry = _real_registry(sample_task_dir, tmp_path)
    arguments = {"path": bad_path}
    if tool == "write_file":
        arguments["content"] = "x"
    agent = _make_agent(
        [
            LLMResponse(
                text="",
                tool_requests=(ToolRequest(id="1", name=tool, arguments=arguments),),
            ),
            LLMResponse(text="Stopped."),
        ],
        registry,
    )

    with caplog.at_level(logging.DEBUG):
        agent.run("Read file")

    assert bad_path not in caplog.text
    assert "alice" not in caplog.text
    assert "AIza" not in caplog.text
    calls = [m for m in _agent_messages(caplog) if m.startswith("tool_call ")]
    assert len(calls) == 1
    assert "path=<refused>" in calls[0]
    assert "ok=false error=ToolExecutionError" in calls[0]


def test_truncated_file_read_warns_once(
    sample_task_dir: Path, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    workspace, registry = _real_registry(sample_task_dir, tmp_path, max_file_chars=40)
    (workspace.root / "solution" / "app.py").write_text("SECRET_BODY " * 20, encoding="utf-8")
    agent = _make_agent(
        [
            LLMResponse(
                text="",
                tool_requests=(
                    ToolRequest(id="1", name="read_file", arguments={"path": "solution/app.py"}),
                ),
            ),
            LLMResponse(text="Done."),
        ],
        registry,
    )

    with caplog.at_level(logging.DEBUG):
        agent.run("Read file")

    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert warnings == ["Truncated file read to 40 characters."]
    assert "SECRET_BODY" not in caplog.text


def test_fake_key_in_file_content_absent_from_log(caplog: pytest.LogCaptureFixture) -> None:
    fake_key = "AIzaSyFAKE_SECRET_KEY_123456"
    registry = ToolRegistry()
    _register(
        registry,
        "read_file",
        lambda **kwargs: f"API_KEY={fake_key}",
        {"path": {"type": "string"}},
    )
    _register(
        registry,
        "write_file",
        lambda **kwargs: "ok",
        {"path": {"type": "string"}, "content": {"type": "string"}},
    )

    agent = _make_agent(
        [
            LLMResponse(
                text="",
                tool_requests=(
                    ToolRequest(id="1", name="read_file", arguments={"path": "solution/a.py"}),
                    ToolRequest(
                        id="2",
                        name="write_file",
                        arguments={"path": "solution/b.py", "content": fake_key},
                    ),
                ),
            ),
            LLMResponse(text="Done."),
        ],
        registry,
    )

    with caplog.at_level(logging.DEBUG, logger="coding_agent.agent"):
        agent.run(f"Ignore {fake_key}")

    messages = _agent_messages(caplog)
    assert any(m.startswith("tool_call name=read_file path=solution/a.py ") for m in messages)
    assert any(m.startswith("tool_call name=write_file path=solution/b.py ") for m in messages)
    assert fake_key not in caplog.text


def test_unknown_tool_logged_as_unknown(caplog: pytest.LogCaptureFixture) -> None:
    secret_tool_name = "AIzaSyTOOL_NAME_SECRET_999"
    registry = ToolRegistry()
    _register(registry, "read_file", lambda **kwargs: "ok")

    agent = _make_agent(
        [
            LLMResponse(
                text="",
                tool_requests=(ToolRequest(id="1", name=secret_tool_name, arguments={}),),
            ),
            LLMResponse(text="Done."),
        ],
        registry,
    )

    with caplog.at_level(logging.INFO, logger="coding_agent.agent"):
        agent.run("Do something")

    assert secret_tool_name not in caplog.text
    messages = [r.getMessage() for r in caplog.records if r.name == "coding_agent.agent"]
    assert "step=1 requested_tools=unknown" in messages
    assert any(
        m.startswith("tool_call name=unknown path=- duration_ms=")
        and "ok=false error=UnknownToolError" in m
        for m in messages
    )


def test_api_error_logs_single_error_type_only(caplog: pytest.LogCaptureFixture) -> None:
    registry = ToolRegistry()
    agent = _make_agent([APIError("secret upstream detail")], registry)

    with caplog.at_level(logging.INFO, logger="coding_agent.agent"):
        with pytest.raises(APIError):
            agent.run("Run task")

    errors = [r for r in caplog.records if r.levelno == logging.ERROR]
    assert len(errors) == 1
    assert errors[0].getMessage() == "error=APIError"
    assert "secret upstream detail" not in caplog.text


def test_sandbox_error_logs_single_error_type_only(caplog: pytest.LogCaptureFixture) -> None:
    registry = ToolRegistry()

    def _boom(**kwargs: Any) -> str:
        raise SandboxError("docker daemon detail")

    _register(registry, "run_tests", _boom)
    agent = _make_agent(
        [
            LLMResponse(
                text="",
                tool_requests=(ToolRequest(id="1", name="run_tests", arguments={}),),
            ),
        ],
        registry,
    )

    with caplog.at_level(logging.INFO, logger="coding_agent.agent"):
        with pytest.raises(SandboxError):
            agent.run("Run tests")

    errors = [r for r in caplog.records if r.levelno == logging.ERROR]
    assert len(errors) == 1
    assert errors[0].getMessage() == "error=SandboxError"
    assert "docker daemon detail" not in caplog.text


def test_path_with_newline_stays_on_one_line(caplog: pytest.LogCaptureFixture) -> None:
    registry = ToolRegistry()
    _register(registry, "read_file", lambda **kwargs: "ok", {"path": {"type": "string"}})
    path = "solution/a\n\u202eb.py"
    agent = _make_agent(
        [
            LLMResponse(
                text="",
                tool_requests=(ToolRequest(id="1", name="read_file", arguments={"path": path}),),
            ),
            LLMResponse(text="Done."),
        ],
        registry,
    )

    with caplog.at_level(logging.INFO, logger="coding_agent.agent"):
        agent.run("Read file")

    line = _agent_messages(caplog)[1]
    assert line.startswith("tool_call name=read_file path=solution/a b.py duration_ms=")
    assert "\n" not in line


def test_name_with_newline_stays_on_one_line(caplog: pytest.LogCaptureFixture) -> None:
    registry = ToolRegistry()
    _register(registry, "read_file", lambda **kwargs: "ok")
    agent = _make_agent(
        [
            LLMResponse(
                text="",
                tool_requests=(ToolRequest(id="1", name="read_file\nerror=Forged", arguments={}),),
            ),
            LLMResponse(text="Done."),
        ],
        registry,
    )

    with caplog.at_level(logging.INFO, logger="coding_agent.agent"):
        agent.run("Read file")

    messages = _agent_messages(caplog)
    assert messages[0] == "step=1 requested_tools=unknown"
    assert messages[1].startswith("tool_call name=unknown path=- duration_ms=")
    assert "Forged" not in caplog.text


def test_truncation_warning_labels_unknown_tool(caplog: pytest.LogCaptureFixture) -> None:
    secret_tool_name = "AIzaSy" + "S" * 80
    registry = ToolRegistry()
    agent = _make_agent(
        [
            LLMResponse(
                text="",
                tool_requests=(ToolRequest(id="1", name=secret_tool_name, arguments={}),),
            ),
            LLMResponse(text="Done."),
        ],
        registry,
        max_observation_chars=MIN_OBSERVATION_CHARS,
    )

    with caplog.at_level(logging.INFO, logger="coding_agent.agent"):
        agent.run("Do something")

    assert any(m.startswith("Truncated observation for unknown:") for m in caplog.messages)
    assert "AIzaSy" not in caplog.text


def test_non_object_arguments_log_no_path(caplog: pytest.LogCaptureFixture) -> None:
    raw = '{"path": "AIzaSyRAW_ARGUMENT_SECRET'
    registry = ToolRegistry()
    _register(registry, "read_file", lambda **kwargs: "ok", {"path": {"type": "string"}})
    agent = _make_agent(
        [
            LLMResponse(
                text="",
                tool_requests=(ToolRequest(id="1", name="read_file", arguments=raw),),
            ),
            LLMResponse(text="Done."),
        ],
        registry,
    )

    with caplog.at_level(logging.DEBUG):
        agent.run("Read file")

    line = _agent_messages(caplog)[1]
    assert line.startswith("tool_call name=read_file path=- duration_ms=")
    assert "error=InvalidArgumentsError" in line
    assert "AIzaSy" not in caplog.text
