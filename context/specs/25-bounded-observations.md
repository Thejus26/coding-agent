# 25. Bounded Observations

- **Roadmap source**: `spec-roadmap.md`, Sprint 5 > Task 5.4 (subtasks 5.4.1 to 5.4.2)
- **Branch**: `feature/bounded-observations`
- **Estimate**: 2.5 h
- **Status**: Not started

## 1. Overview

Add a last safety net in `agent.py`: no tool result enters the history longer than the observation limit.

Business value: one huge result would fill the model's context and use up the free quota.

Relation to the roadmap: fourth task of Sprint 5, after spec 23. The tools already cap their own output (specs 18 and 20).

## 2. Goals and Non-Goals

**Goals**
- A hard cap on every result.
- A visible marker and a warning.
- Test output tails left intact.

**Non-goals**
- Head-and-tail cutting of test output (spec 20).
- File and container output limits (specs 06 and 11).
- Summarizing or token counting.

## 3. Functional Requirements

1. A result longer than `MAX_OBSERVATION_CHARS` (`8000`) is cut and ends with `... [truncated, N more characters]`, the marker counting inside the limit.
2. A result at or under the limit is unchanged.
3. The cap applies to `Error: ...` results too.
4. Cutting logs a `WARNING` with the tool name and number of characters dropped, never the text.
5. An output already capped by `run_tests` or `read_file` passes unchanged, so its tail survives.
6. `tests/test_agent_observations.py` covers under, at and one over the limit; a long error message; a capped test output; and that the history holds the cut text.

## 4. Non-Functional Requirements

- **Boundedness**: every result is at most `8000` characters.
- **Isolation**: `agent.py` does not import `tools._text`.
- **Privacy**: the warning holds no result text.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Huge result**
- Given a tool returning 50,000 characters
- When run
- Then the history holds 8000 with a marker.

**US-2: Capped test output**
- Given test output already within the limit
- When run
- Then its last line is still there.

**US-3: Exactly the limit**
- Given 8000 characters
- When run
- Then nothing is cut.

## 6. Dependencies

- Specs 23 (dispatch).
- Libraries: standard library.
- External: none.

## 7. Data Model and Key Entities

Files: `src/coding_agent/agent.py`, `tests/test_agent_observations.py`.

## 8. Interface Contracts

Marker: `... [truncated, N more characters]`.

## 9. Edge Cases and Error Handling

- **A limit too small for the marker**: refused when the agent is built.
- **Characters versus tokens**: the cap counts characters only.
- **Several results in one turn**: each is capped separately, so their total can be larger.

## 10. Open Questions and Assumptions

- **Assumption**: the marker and method are copied from project 05.
- **Contradiction flagged**: standards section 6 asks for head and tail for test output, while this net keeps only the head. `run_tests` does the head-and-tail cut first, so test output never reaches this net.

## 11. Milestones

1. **M1** (1.5 h): truncation and warning (5.4.1).
2. **M2** (1 h): limit tests (5.4.2).
