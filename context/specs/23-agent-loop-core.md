# 23. Agent Loop Core and Dispatch

- **Roadmap source**: `spec-roadmap.md`, Sprint 5 > Task 5.2 (subtasks 5.2.1 to 5.2.5)
- **Branch**: `feature/agent-loop-core`
- **Estimate**: 7 h
- **Status**: Not started

## 1. Overview

Adapt `Agent` from project 05 into `agent.py`: send the task to the model, run the tools it asks for, and repeat until it answers.

Business value: this is the generate, run, read, fix cycle the project is about.

Relation to the roadmap: second task of Sprint 5, after specs 22 and 15. Specs 24 to 26 extend it, and the runner (roadmap task 6.2) creates it.

## 2. Goals and Non-Goals

**Goals**
- A direct answer ends the run.
- One or many tool requests are run in order.
- A history that is always valid.
- Turn and token counts for the run record.

**Non-goals**
- Limits and error handling (spec 24).
- Truncation (spec 25) and logging (spec 26).
- The system prompt text and grading (roadmap tasks 6.1 and 6.2).
- Chat, memory, planning or several agents (out of scope).

## 3. Functional Requirements

1. `Agent(llm, registry, *, system_prompt, max_iterations, max_observation_chars)` raises `ValueError` for a blank prompt, `max_iterations` below 1, or an observation limit too small for the marker.
2. `run(task_text: str) -> str` raises `ValueError` for blank text or a second call on the same agent (the second rule is inferred: one task per run).
3. `history` returns a deep copy.
4. A reply with no tool request is appended and its text returned.
5. Otherwise every request is executed in order. Then the assistant turn and one result per request, with matching IDs, are appended together, before the next model call.
6. If execution is interrupted by an exception that leaves the loop, that half turn is not appended.
7. History is never rolled back, so a failed run keeps what happened (inferred).
8. `turns` is the number of model replies received. `prompt_tokens` and `completion_tokens` are sums of the reported counts, or `None` if none were reported.
9. The task text is sent as the user message. Tool output is only ever in the `tool` role.
10. Project 05's memory profile, date line and history trimming are removed.
11. `tests/test_agent.py` and `tests/test_agent_history.py` cover: direct answer; one call; several in one turn; several turns; a list, read, write, run, answer run; thought signature kept; turn and token counts; and `assert_history_valid` after each.

## 4. Non-Functional Requirements

- **Safety**: model text never decides anything outside the registry.
- **Isolation**: `agent.py` imports only `llm`, `logtext`, `models`, `tools.registry` and `errors`.
- **Immutability**: callers cannot change the history.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Direct answer**
- Given a model that answers at once
- When `run` is called
- Then the text is returned after one turn.

**US-2: Two tools at once**
- Given one reply with two requests
- When run
- Then both results follow in the same order.

**US-3: Docker fails mid-turn**
- Given a tool raising `SandboxError`
- When run
- Then it escapes, and the history has no half turn.

## 6. Dependencies

- Specs 22 (`LLMClient`), 15 (`ToolRegistry`).
- Libraries: standard library.
- External: none.

## 7. Data Model and Key Entities

State: history, turn count, token sums. Files: `src/coding_agent/agent.py`, `tests/test_agent.py`, `tests/test_agent_history.py`.

## 8. Interface Contracts

```python
class Agent:
    def run(self, task_text: str) -> str: ...
    @property
    def history(self) -> tuple[Message, ...]: ...
    @property
    def turns(self) -> int: ...
    @property
    def prompt_tokens(self) -> int | None: ...
    @property
    def completion_tokens(self) -> int | None: ...
```

## 9. Edge Cases and Error Handling

- **Text together with tool requests**: the text is kept in the assistant turn and the tools still run.
- **The same call repeated**: run again; it is a normal step.
- **`run_tests` requested in one-shot mode**: an unknown-tool result.
- **A claim of success in the final text**: returned as text only. Grading decides.

## 10. Open Questions and Assumptions

- **Contradiction flagged**: project 05 removes the history of a turn when the API fails, which suits chat. Here the transcript of a failed run is useful, and the history stays valid without removal.
- **Assumption**: turn and token properties, needed by the run record (roadmap task 6.3).
- **Open** (roadmap question 12, resolved): copy and adapt.

## 11. Milestones

1. **M1** (2 h): agent and direct answer (5.2.1).
2. **M2** (1.5 h): dispatch and order (5.2.2).
3. **M3** (1 h): several requests and turns (5.2.3).
4. **M4** (1 h): counts (5.2.4).
5. **M5** (1.5 h): tests (5.2.5).
