# 12. Test Result Parsing

- **Roadmap source**: `spec-roadmap.md`, Sprint 3 > Task 3.4 (subtasks 3.4.1 to 3.4.5)
- **Branch**: `feature/test-result-parsing`
- **Estimate**: 7 h
- **Status**: Not started

## 1. Overview

Turn the captured output and exit code of a run into a `TestResult`, with clean text that is safe to show the model.

Business value: the feedback loop depends on this text, and the grading depends on these counts.

Relation to the roadmap: fourth task of Sprint 3, after spec 11. `run_tests` (roadmap task 4.6) formats the result and the runner (task 6.2) grades with it.

## 2. Goals and Non-Goals

**Goals**
- Correct counts for every way a run can end.
- No pass without real evidence.
- Output free of container paths and control characters.

**Non-goals**
- Deciding pass or fail against `expected_tests` (roadmap task 6.2).
- Cutting output to the observation size (roadmap task 4.6).
- Stopping code that deliberately fakes a result inside the pytest process (known limit).

## 3. Functional Requirements

1. Counts `passed`, `failed`, `errors` and `skipped` are read from the last pytest summary line, the one that ends in a duration between `=` borders. Singular and plural words are accepted.
2. Other summary words, such as warnings, deselected and xfailed, are ignored.
3. Collection errors, syntax errors, no tests collected, an out-of-memory kill (exit `137` without a timeout) and a timeout each give a `TestResult`, not `SandboxError`.
4. A missing or unreadable summary gives zero passed, whatever the exit code.
5. Summary-like lines before the last one are ignored (inferred).
6. The exit code is kept unchanged.
7. The output has `/work/` removed from paths and control characters removed, keeping newlines and tabs (inferred).
8. A timeout or memory kill adds one fixed line to the output saying so (inferred), so the model learns why it stopped.
9. `tests/test_sandbox.py` uses saved sample outputs and covers: all passed; mixed counts; a syntax error; an import error; no tests; `137`; timeout; exit `0` with no summary; a fake summary printed before the real one; very long output with its dropped-middle marker; and path and control-character removal.

## 4. Non-Functional Requirements

- **Safety**: output is data; parsing never evaluates it.
- **Honesty**: unclear results count as not passed.
- **Privacy**: no host path leaves the module.
- **Boundedness**: parsing works on the already capped text.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: See what failed**
- Given one failing test of three
- When the output is parsed
- Then the result shows 2 passed, 1 failed.

**US-2: Early exit**
- Given a solution that exits with `0` while being imported
- When parsed
- Then nothing counts as passed.

**US-3: Out of memory**
- Given exit `137` without a timeout
- When parsed
- Then the output says the run was stopped, and it is a normal result.

## 6. Dependencies

- Specs 11 (captured output).
- Libraries: standard library.
- External: none. Sample outputs come from real runs of harmless code.

## 7. Data Model and Key Entities

`TestResult` from spec 03: `exit_code`, `passed`, `failed`, `errors`, `skipped`, `timed_out`, `output`.

## 8. Interface Contracts

| Exit code | Meaning | Result |
|---|---|---|
| `0` | All tests passed, if the summary says so | Counts from the summary |
| `1` | Some tests failed | Counts from the summary |
| `2` | Interrupted or collection error | Errors counted |
| `5` | No tests collected | Zero counts |
| `137` | Killed, usually memory | Zero or partial counts |
| other | pytest or solution failure | Whatever the summary gives |

This applies only after spec 11 has seen the session header.

## 9. Edge Cases and Error Handling

- **Summary cut by the capture limit**: capture keeps the end, so the summary survives.
- **Code that prints a fake summary at exit and ends with `0`**: can fake a pass. This is the known limit in `coding-standards.md` section 4.5; record it in `README.md`.
- **A test that prints `/work/`**: also replaced, which is harmless.
- **pytest changes its summary format**: the pinned version in spec 09 prevents surprise.

## 10. Open Questions and Assumptions

- **Assumption**: the summary format of the pinned pytest, confirmed from real output.
- **Assumption**: exit code meanings above, to be confirmed with `/research` notes.
- No roadmap open question is touched.

## 11. Milestones

1. **M1** (2 h): counts from the summary (3.4.1).
2. **M2** (1.5 h): errors, memory and timeout cases (3.4.2).
3. **M3** (1.5 h): missing and fake summaries (3.4.3).
4. **M4** (1 h): output cleaning (3.4.4).
5. **M5** (1 h): `test_sandbox.py` (3.4.5).
