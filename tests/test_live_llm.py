"""Live LLM smoke test (skipped unless `-m live` and a key are configured)."""

from __future__ import annotations

import pytest

from coding_agent.config import load_settings
from coding_agent.errors import ConfigError
from coding_agent.llm import build_llm_client
from coding_agent.models import Message, ToolSchema


@pytest.mark.live
def test_live_llm_tool_roundtrip() -> None:
    """Send one made-up tool, return a made-up result, and expect a final reply."""
    try:
        settings = load_settings()
    except ConfigError as exc:
        if str(exc) != "Missing required environment variable: LLM_API_KEY.":
            raise
        pytest.skip("LLM_API_KEY not configured")

    client = build_llm_client(settings)
    tool = ToolSchema(
        name="lookup_code",
        description="Look up a secret code by label.",
        parameters={
            "type": "object",
            "properties": {"label": {"type": "string"}},
            "required": ["label"],
            "additionalProperties": False,
        },
    )
    system = "You must call lookup_code when asked for a code, then report the result."
    messages: list[Message] = [
        Message(role="user", content="Please look up the code for label 'alpha'.")
    ]

    first = client.send(messages, [tool], system)
    assert first.tool_requests, f"Expected a tool call, got text={first.text!r}"
    call = first.tool_requests[0]
    assert call.name == "lookup_code"
    assert isinstance(call.arguments, dict), "Tool arguments did not parse to an object"
    # Boolean form so a failure never prints the opaque signature.
    has_signature = call.thought_signature is not None
    assert has_signature, "Tool call arrived without a thought signature"

    messages.append(
        Message(
            role="assistant",
            content=first.text or "",
            tool_requests=first.tool_requests,
        )
    )
    messages.append(
        Message(
            role="tool",
            tool_call_id=call.id,
            content="CODE-42",
        )
    )

    second = client.send(messages, [tool], system)
    assert second.text.strip()
