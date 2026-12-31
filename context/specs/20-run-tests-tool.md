# 20. `run_tests` Tool

- **Roadmap source**: `spec-roadmap.md`, Sprint 4 > Task 4.6 (subtasks 4.6.1 to 4.6.4)
- **Branch**: `feature/run-tests-tool`
- **Estimate**: 4.5 h
- **Status**: Not started

## 1. Overview

Add `tools/run_tests.py`, which runs the task's tests in the sandbox, counts how often, and returns counts and output.

Business value: this is the feedback loop the project is about.

Relation to the roadmap: sixth task of Sprint 4, after specs 12, 15 and 16. Spec 21 registers it in loop mode only.

## 2. Goals and Non-Goals

**Goals**
- A tool with no arguments.
- A hard limit on test runs.
- Output where the counts and both ends survive.

**Non-goals**
- Running containers and parsing (specs 10 to 12).
- The final grading run (roadmap task 6.2), which does not use this tool.
- Running single tests or any command (out of scope).

## 3. Functional Requirements

1. The tool is named `run_tests`. Its schema has no properties and `additionalProperties: false`.
2. It calls `Sandbox.run_tests` with the workspace root.
3. It counts each call that reaches the sandbox in a `RunCounter` that the caller can read (inferred).
4. After `MAX_TEST_RUNS` (`5`) calls it returns `No test runs left.` as a normal result and starts no container.
5. The result starts with the counts, exit code and runs left, then the output.
6. Output is passed through `clean_text`, then `truncate_middle`, so the whole result is at most `MAX_OBSERVATION_CHARS` (`8000`).
7. Failing tests, syntax errors and timeouts are normal results.
8. `SandboxError` passes through unchanged.
9. The limits are passed in. The module does not import `config`.
10. It logs counts, exit code, timed-out flag, duration and run number, never the output.
11. `tests/test_run_tests.py` uses `FakeSandbox` and covers: pass; failure; syntax error; timeout; long output with first and last failure kept; control characters removed; the sixth call refused with exactly five sandbox calls; `SandboxError` passing through; and extra arguments refused.

## 4. Non-Functional Requirements

- **Boundedness**: at most `5` runs and `8000` characters.
- **Safety**: output is untrusted data and only ever a tool result.
- **Privacy**: no output in logs.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: See a failure**
- Given one failing test
- When the tool runs
- Then the counts and the failure are returned.

**US-2: Out of runs**
- Given five runs used
- When called again
- Then it answers `No test runs left.` without a container.

**US-3: Docker broken**
- Given the sandbox raises `SandboxError`
- When called
- Then the run stops with that error.

## 6. Dependencies

- Specs 12 (`TestResult` from the sandbox), 15 (registry), 16 (text helpers).
- Libraries: standard library.
- External: none for tests.

## 7. Data Model and Key Entities

`RunCounter` (runs used). Files: `src/coding_agent/tools/run_tests.py`, `tests/test_run_tests.py`.

## 8. Interface Contracts

```json
{"name": "run_tests", "parameters": {"type": "object", "properties": {}, "additionalProperties": false}}
```

Example result (inferred format):

```
2 passed, 1 failed, 0 errors, 0 skipped. Exit code 1. Test runs left: 4.
<test output>
```

Errors: `SandboxError`, `InvalidArgumentsError`.

## 9. Edge Cases and Error Handling

- **Several `run_tests` calls in one turn**: each counts.
- **Running with no change since last time**: allowed and counted.
- **Empty output**: only the first line is returned.
- **Output that claims success**: only the counts on the first line come from parsing, and grading decides anyway.
- **A faked summary**: the known limit in `coding-standards.md` section 4.5.

## 10. Open Questions and Assumptions

- **Contradiction flagged**: roadmap task 6.3 records the number of test runs, but no source says how the runner reads it from a tool. `RunCounter` is the proposed answer.
- **Assumption**: the result's first line and the refusal wording.
- **Assumption**: a run that raises `SandboxError` still counts; the run ends anyway.
- **Open** (roadmap question 6, resolved): 5 test runs.

## 11. Milestones

1. **M1** (1 h): schema and function (4.6.1).
2. **M2** (1 h): run limit (4.6.2).
3. **M3** (1.5 h): output capping (4.6.3).
4. **M4** (1 h): error handling and tests (4.6.4).
