"""Unit tests for tests/fakes.py and tests/conftest.py."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from coding_agent.errors import SandboxError
from coding_agent.models import Message, TestResult, ToolRequest, ToolSchema
from tests.fakes import (
    FakeLLM,
    FakeSandbox,
    assert_history_valid,
    failing_test_result,
    passing_test_result,
    syntax_error_test_result,
    text_response,
    timeout_test_result,
    tool_call_response,
    tool_calls_response,
)


def test_fake_llm_returns_script_in_order_and_records_deep_copies() -> None:
    r1 = tool_call_response("c1", "read_file", {"path": "solution/app.py"})
    r2 = text_response("All done.", prompt_tokens=10, completion_tokens=5)
    llm = FakeLLM([r1, r2])

    args: dict[str, list[str]] = {"nested": ["a"]}
    messages = [
        Message(
            role="assistant",
            content="",
            tool_requests=(ToolRequest(id="c0", name="list_files", arguments=args),),
        )
    ]
    tools = [ToolSchema(name="list_files", description="list", parameters={"type": "object"})]

    first = llm.send(messages, tools, "sys")
    # Mutate caller objects after the call
    messages.clear()
    args["nested"].append("mutated")
    tools[0].parameters["type"] = "array"
    tools.clear()

    assert first == r1
    assert len(llm.calls) == 1
    assert len(llm.calls[0].messages) == 1
    recorded_args = llm.calls[0].messages[0].tool_requests[0].arguments
    assert isinstance(recorded_args, dict)
    assert recorded_args["nested"] == ["a"]
    assert isinstance(llm.calls[0].messages, tuple)
    assert isinstance(llm.calls[0].tools, tuple)
    assert llm.calls[0].tools[0].parameters == {"type": "object"}

    second = llm.send([], [], "sys2")
    assert second == r2
    assert second.prompt_tokens == 10
    assert second.completion_tokens == 5


def test_fake_llm_exhaustion_and_scripted_exception() -> None:
    llm = FakeLLM([RuntimeError("boom")])
    with pytest.raises(RuntimeError, match="boom"):
        llm.send([], [], "sys")
    assert len(llm.calls) == 1
    assert llm.calls[0].system == "sys"
    with pytest.raises(AssertionError, match="exhausted"):
        llm.send([], [], "sys")
    assert len(llm.calls) == 2


def test_fake_sandbox_script_error_and_exhaustion(tmp_path: Path) -> None:
    sandbox = FakeSandbox([failing_test_result(), SandboxError("docker down")])
    res = sandbox.run_tests(tmp_path)
    assert res.exit_code == 1
    assert res.failed == 2
    with pytest.raises(SandboxError, match="docker down"):
        sandbox.run_tests(tmp_path)
    assert sandbox.calls == [tmp_path, tmp_path]
    with pytest.raises(AssertionError, match="exhausted"):
        sandbox.run_tests(tmp_path)


def test_fake_sandbox_raises_any_scripted_exception(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="crash"):
        FakeSandbox([RuntimeError("crash")]).run_tests(tmp_path)


@pytest.mark.parametrize(
    ("result", "expected"),
    [
        (passing_test_result(), TestResult(0, 3, 0, 0, 0, False, "3 passed in 0.05s")),
        (failing_test_result(), TestResult(1, 1, 2, 0, 0, False, "1 passed, 2 failed in 0.06s")),
        (
            syntax_error_test_result(),
            TestResult(2, 0, 0, 1, 0, False, "SyntaxError: invalid syntax"),
        ),
        (timeout_test_result(), TestResult(124, 0, 0, 0, 0, True, "pytest timed out")),
    ],
)
def test_ready_made_test_results(result: TestResult, expected: TestResult) -> None:
    assert result == expected


def test_builders_keep_every_request_and_the_thought_signature() -> None:
    requests = [
        ToolRequest(id="c1", name="list_files", arguments={}),
        ToolRequest(id="c2", name="run_tests", arguments={}),
    ]
    llm = FakeLLM(
        [
            tool_calls_response(requests),
            tool_call_response("c3", "run_tests", {}, text="t", thought_signature="sig"),
        ]
    )

    assert llm.send([], [], "sys").tool_requests == tuple(requests)
    reply = llm.send([], [], "sys")
    assert reply.text == "t"
    assert reply.tool_requests[0].thought_signature == "sig"


def _turn(*ids: str) -> Message:
    requests = tuple(ToolRequest(id=i, name="run_tests", arguments={}) for i in ids)
    return Message(role="assistant", content="", tool_requests=requests)


def _result(call_id: str) -> Message:
    return Message(role="tool", content="ok", tool_call_id=call_id)


@pytest.mark.parametrize(
    ("history", "match"),
    [
        ([_turn("c1"), Message(role="user", content="hi"), _result("c1")], "missing"),
        ([_turn("c1"), _turn("c2"), _result("c1"), _result("c2")], "missing"),
        ([_turn("c1", "c2"), _result("c1"), Message(role="assistant", content="done")], "missing"),
        ([_turn("c1"), _result("c1"), _turn("c1"), _result("c1")], "Duplicate"),
        ([Message(role="user", content="", tool_requests=_turn("c1").tool_requests)], "c1"),
        ([Message(role="system", content="")], "role"),
    ],
)
def test_assert_history_valid_rejects_broken_history(history: list[Message], match: str) -> None:
    with pytest.raises(AssertionError, match=match):
        assert_history_valid(history)


def test_assert_history_valid_accepts_ordered_history() -> None:
    history = [
        Message(role="user", content="fix it"),
        Message(
            role="assistant",
            content="",
            tool_requests=(
                ToolRequest(id="c1", name="read_file", arguments={}),
                ToolRequest(id="c2", name="write_file", arguments={}),
            ),
        ),
        Message(role="tool", content="content", tool_call_id="c1"),
        Message(role="tool", content="written", tool_call_id="c2"),
        Message(role="assistant", content="done"),
    ]
    assert_history_valid(history)


def test_assert_history_valid_rejects_invalid_sequences() -> None:
    # Missing result
    with pytest.raises(AssertionError, match="c1"):
        assert_history_valid(
            [
                Message(
                    role="assistant",
                    content="",
                    tool_requests=(ToolRequest(id="c1", name="read_file", arguments={}),),
                )
            ]
        )

    # Unknown ID
    with pytest.raises(AssertionError, match="unknown"):
        assert_history_valid(
            [
                Message(
                    role="assistant",
                    content="",
                    tool_requests=(ToolRequest(id="c1", name="read_file", arguments={}),),
                ),
                Message(role="tool", content="ok", tool_call_id="unknown"),
            ]
        )

    # Wrong order
    with pytest.raises(AssertionError, match="c2"):
        assert_history_valid(
            [
                Message(
                    role="assistant",
                    content="",
                    tool_requests=(
                        ToolRequest(id="c1", name="a", arguments={}),
                        ToolRequest(id="c2", name="b", arguments={}),
                    ),
                ),
                Message(role="tool", content="ok", tool_call_id="c2"),
                Message(role="tool", content="ok", tool_call_id="c1"),
            ]
        )

    # Duplicate ID
    with pytest.raises(AssertionError, match="dup"):
        assert_history_valid(
            [
                Message(
                    role="assistant",
                    content="",
                    tool_requests=(
                        ToolRequest(id="dup", name="a", arguments={}),
                        ToolRequest(id="dup", name="b", arguments={}),
                    ),
                )
            ]
        )

    # Result with no request
    with pytest.raises(AssertionError, match="orphan"):
        assert_history_valid([Message(role="tool", content="ok", tool_call_id="orphan")])


@pytest.mark.parametrize(
    "change",
    [
        lambda root: (root / "sample task" / "solution" / "app.py").write_text("changed\n"),
        lambda root: (root / "sample task" / "extra.txt").write_text("new\n"),
        lambda root: (root / "sample task" / "task.md").unlink(),
        lambda root: (root / "outside.txt").write_text("changed\n"),
        lambda root: (root / "outside.txt").unlink(),
        lambda root: (root / "stray.txt").write_text("new\n"),
        lambda root: (root / "sample task" / "solution" / "pkg").mkdir(),
    ],
    ids=["edit", "add", "remove", "outside-edit", "outside-remove", "stray", "empty-dir"],
)
def test_snapshot_helper_detects_changes(
    sample_task_dir: Path,
    snapshot_tmp: Callable[[], dict[str, bytes]],
    change: Callable[[Path], object],
) -> None:
    before = snapshot_tmp()
    assert snapshot_tmp() == before

    change(sample_task_dir.parent)

    assert snapshot_tmp() != before


def test_snapshot_helper_detects_file_replaced_by_identical_link(
    sample_task_dir: Path,
    snapshot_tmp: Callable[[], dict[str, bytes]],
) -> None:
    app = sample_task_dir / "solution" / "app.py"
    copy_of_app = sample_task_dir.parent / "copy.py"
    copy_of_app.write_bytes(app.read_bytes())
    before = snapshot_tmp()

    app.unlink()
    try:
        app.symlink_to(copy_of_app)
    except OSError:
        pytest.skip("creating symlinks is not permitted here")

    assert snapshot_tmp() != before


def test_snapshot_helper_does_not_follow_directory_links(
    sample_task_dir: Path,
    snapshot_tmp: Callable[[], dict[str, bytes]],
) -> None:
    solution = sample_task_dir / "solution"
    moved = sample_task_dir.parent / "moved"
    before = snapshot_tmp()

    solution.rename(moved)
    if sys.platform == "win32":
        import _winapi  # junctions need no special privilege, unlike symlinks

        _winapi.CreateJunction(os.fspath(moved), os.fspath(solution))
    else:
        solution.symlink_to(moved, target_is_directory=True)
    after = snapshot_tmp()

    assert "sample task/solution@" in after
    assert "sample task/solution/app.py" not in after
    assert after != before


def test_us1_three_replies_and_fail_then_pass_sandbox(sample_task_dir: Path) -> None:
    llm = FakeLLM(
        [
            tool_calls_response([ToolRequest(id="c1", name="run_tests", arguments={})]),
            tool_call_response("c2", "write_file", {"path": "solution/app.py", "content": "..."}),
            tool_call_response("c3", "run_tests", {}),
        ]
    )
    sandbox = FakeSandbox([failing_test_result(), passing_test_result()])

    r1 = llm.send([], [], "sys")
    assert r1.tool_requests[0].id == "c1"
    res1 = sandbox.run_tests(sample_task_dir)
    assert res1.exit_code == 1

    r2 = llm.send([], [], "sys")
    assert r2.tool_requests[0].id == "c2"

    r3 = llm.send([], [], "sys")
    assert r3.tool_requests[0].id == "c3"
    res2 = sandbox.run_tests(sample_task_dir)
    assert res2.exit_code == 0
