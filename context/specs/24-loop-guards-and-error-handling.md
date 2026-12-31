# 24. Loop Guards and Error Handling

- **Roadmap source**: `spec-roadmap.md`, Sprint 5 > Task 5.3 (subtasks 5.3.1 to 5.3.4)
- **Branch**: `feature/loop-guards-and-error-handling`
- **Estimate**: 4 h
- **Status**: Not started

## 1. Overview

Bound the loop and sort failures: tool problems go back to the model, system problems stop the run.

Business value: a small model can go in circles. The limit protects the free quota, and correct sorting protects the comparison.

Relation to the roadmap: third task of Sprint 5, after spec 23. Specs 26 and 27 build on it.

## 2. Goals and Non-Goals

**Goals**
- A hard turn limit.
- Tool failures as observations.
- System failures passed to the caller.

**Non-goals**
- The test-run limit, which spec 20 enforces.
- Catching `MaxIterationsError` and grading (roadmap task 6.2).
- Exit codes (roadmap task 6.4).

## 3. Functional Requirements

1. After `max_iterations` replies that each asked for tools, `run` raises `MaxIterationsError(max_iterations)`. The tools of the last reply have run and are in the history.
2. A final answer on the last allowed turn is returned normally.
3. `ToolError` raised at dispatch becomes the result `Error: <message>`, and the loop continues.
4. A failing call is never retried by the loop.
5. `LLMError`, `SandboxError`, `ConfigError` and `TaskError` leave `run` unchanged.
6. No other exception is caught.
7. `tests/test_agent_guards.py` covers standards section 9 scenarios 4 to 8: tool raises; unknown tool; invalid arguments; limit reached at 15; and API error and timeout. It also covers each passing-through error and a final answer on turn 15.

## 4. Non-Functional Requirements

- **Boundedness**: at most `15` model turns.
- **Safety**: no broad `except`.
- **Privacy**: observations hold only the fixed, relative messages of `ToolError`.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Recover from a refusal**
- Given a write to a test file
- When run
- Then the model gets `Error: ...` and can try again.

**US-2: Never stops**
- Given a model that always asks for tools
- When run
- Then `MaxIterationsError` is raised after 15 turns.

**US-3: API failure**
- Given `APIError` from the client
- When run
- Then it reaches the caller.

## 6. Dependencies

- Specs 23 (the loop).
- Libraries: standard library.
- External: none.

## 7. Data Model and Key Entities

Files: `src/coding_agent/agent.py`, `tests/test_agent_guards.py`.

## 8. Interface Contracts

| Raised inside the loop | Effect |
|---|---|
| `ToolError` and subclasses | `Error: ...` result |
| `LLMError`, `SandboxError`, `ConfigError`, `TaskError` | Leaves `run` |
| Turn limit | `MaxIterationsError(iterations)` |

## 9. Edge Cases and Error Handling

- **Many requests in one turn**: they count as one turn, and all run.
- **`SandboxError` on the second of two requests**: the run stops and the half turn is not recorded.
- **`KeyboardInterrupt`**: not caught.
- **The limit reached after a correct write**: grading can still pass it.

## 10. Open Questions and Assumptions

- **Assumption**: requests within one turn are not capped. Each tool has its own limit.
- **Open** (roadmap question 6, resolved): 15 turns.

## 11. Milestones

1. **M1** (1 h): turn limit (5.3.1).
2. **M2** (1 h): tool errors (5.3.2).
3. **M3** (0.5 h): pass-through errors (5.3.3).
4. **M4** (1.5 h): tests (5.3.4).
