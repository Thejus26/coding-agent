# 03. Shared Types and Offline Test Harness

- **Roadmap source**: `spec-roadmap.md`, Sprint 1 > Task 1.3 (subtasks 1.3.1 to 1.3.6)
- **Branch**: `feature/shared-types-and-test-harness`
- **Estimate**: 8 h
- **Status**: Not started

## 1. Overview

Build `models.py`, the data types every layer passes around, and the offline test harness: a scripted `FakeLLM`, a scripted `FakeSandbox`, a history checker and fixtures that build a sample task in a temporary folder.

Business value: the fix loop, including "write, fail, fix, pass", can be tested for free, with no API key and no Docker.

Relation to the roadmap: last task of Sprint 1. It needs specs 01 and 02. The task loader (roadmap task 2.1), registry (4.1), LLM client (5.1) and loop (5.2) build on it.

## 2. Goals and Non-Goals

**Goals**
- Immutable shared types in `models.py`.
- A `FakeLLM` that replays replies and records calls.
- A `FakeSandbox` that replays test results.
- A history checker that catches broken request and result pairing.
- Temporary sample tasks with an "outside" file to detect stray writes.

**Non-goals**
- The `LLMClient` protocol and the Gemini client (roadmap task 5.1).
- The real `Sandbox` protocol and `DockerSandbox` (tasks 3.2 and 3.3).
- Loading a task folder (task 2.1).
- Any Docker or network use in tests.

## 3. Functional Requirements

**Types (subtasks 1.3.1 and 1.3.2)**

1. `models.py` defines the frozen dataclasses in section 8 and imports only the standard library.
2. `ToolRequest` keeps `thought_signature`, and `arguments` holds either a parsed object or the raw string.
3. `LLMResponse` carries optional token usage, `None` when the provider sends none (inferred: run records store token counts).
4. `TestResult` sets `__test__` to `False` so pytest does not try to collect it.
5. `tests/test_models.py` covers construction, equality, immutability and invalid input. Checks for invalid input are limited to what the types enforce themselves (inferred).

**Fake LLM (subtask 1.3.3)**

6. `tests/fakes.py` provides `FakeLLM`, whose `send(messages, tools, system)` returns or raises the next scripted entry and records a deep copy of each call in `calls`.
7. When the script runs out, `FakeLLM` raises `AssertionError`.
8. Builders make a final answer, one tool request and several tool requests in one turn.

**Fake sandbox (subtask 1.3.4)**

9. `FakeSandbox` returns scripted `TestResult` values or raises a scripted `SandboxError`, and records each call. It raises `AssertionError` when its script runs out.
10. Ready-made results exist for pass, failing tests, syntax error and timeout.

**History checker (subtask 1.3.5)**

11. `assert_history_valid(messages)` fails on a missing result, an unknown ID, a wrong order, a duplicate ID, and a tool result with no request.

**Fixtures (subtask 1.3.6)**

12. `tests/conftest.py` builds, under `tmp_path`, a sample task with `task.md`, `task.json` (`expected_tests`), `solution/*.py` and `tests/test_*.py`, plus a sibling "outside" file.
13. A helper snapshots the files of the task and the outside file, so a test can assert they are unchanged.

**Tests of the harness**

14. `tests/test_fakes.py` covers reply order, recorded calls, the copy of recorded messages, script exhaustion, the scripted `SandboxError`, the sandbox call count, each failure of `assert_history_valid`, and that the snapshot helper notices a changed, added and removed file.

## 4. Non-Functional Requirements

- **Isolation**: no network, Docker, real `.env` or `data/` folder.
- **Immutability**: recorded calls cannot be changed by later edits to the caller's lists.
- **Safety**: the sample solution is never imported or run by the host test process.
- **Typing**: `mypy --strict` passes on `src/`.
- **Reproducibility**: the fakes give the same output every run.

## 5. User Stories

**US-1: Script a fix loop**
- Given a `FakeLLM` with three replies and a `FakeSandbox` with a failure then a pass
- When a later test drives the loop
- Then it can assert both results were requested in order.

**US-2: Catch a broken history**
- Given a history with a tool request and no result
- When `assert_history_valid` runs
- Then it fails and names the missing ID.

**US-3: Detect a stray write**
- Given the sample task and the outside file
- When a test changes the outside file
- Then the snapshot comparison fails.

## 6. Dependencies

- Specs 01 (environment and pytest), 02 (`SandboxError`).
- Libraries: standard library, pytest.
- External: none.

## 7. Data Model and Key Entities

- The types in section 8.
- Files: `src/coding_agent/models.py`, `tests/fakes.py`, `tests/conftest.py`, `tests/test_models.py`, `tests/test_fakes.py`.
- Sample task files exist only inside `tmp_path`.

## 8. Interface Contracts

| Type | Fields |
|---|---|
| `Message` | `role` (`user`, `assistant`, `tool`), `content`, `tool_requests`, `tool_call_id` |
| `ToolRequest` | `id`, `name`, `arguments`, `thought_signature` |
| `ToolResult` | `tool_call_id`, `content` |
| `ToolSchema` | `name`, `description`, `parameters` |
| `LLMResponse` | `text`, `tool_requests`, prompt and completion token counts, each optional (inferred) |
| `TestResult` | `exit_code`, `passed`, `failed`, `errors`, `skipped`, `timed_out`, `output` (inferred) |

```python
class FakeLLM:
    def send(
        self, messages: Sequence[Message], tools: Sequence[ToolSchema], system: str
    ) -> LLMResponse: ...

class FakeSandbox:
    def run_tests(self, workspace: Path) -> TestResult: ...

def assert_history_valid(messages: Sequence[Message]) -> None: ...
```

## 9. Edge Cases and Error Handling

- **Script exhausted**: the fake fails loudly, so a loop that calls too often is caught.
- **Scripted exception**: raised from `send` or `run_tests` as given.
- **Nested arguments edited after a call**: the recorded copy is unaffected.
- **Frozen dataclass holding a dict**: the dict itself can still be changed, so fakes deep-copy it.
- **Paths with spaces**: fixtures must work under this project's path.

## 10. Open Questions and Assumptions

- **Contradiction flagged**: subtask 1.3.4 builds `FakeSandbox` before the `Sandbox` protocol exists (subtask 3.2.1). This spec assumes the method `run_tests(workspace: Path) -> TestResult`. Spec for task 3.2 must confirm it, or `tests/fakes.py` changes with it.
- **Assumption**: `FakeLLM.send` follows the protocol in project 05, which is copied in task 5.1.
- **Assumption**: the `TestResult` fields are not listed in any source. They follow roadmap subtasks 3.4.1 and 3.4.2 and standards section 4.5.
- **Assumption** (roadmap question 12, resolved): the types, builders and history checker are copied from project 05 and adapted, without its memory and embedder parts.

## 11. Milestones

1. **M1** (2.5 h): `models.py` and `test_models.py` (1.3.1, 1.3.2).
2. **M2** (2.5 h): `FakeLLM`, builders and `FakeSandbox` (1.3.3, 1.3.4).
3. **M3** (1.5 h): `assert_history_valid` (1.3.5).
4. **M4** (1.5 h): fixtures and snapshot helper (1.3.6).
