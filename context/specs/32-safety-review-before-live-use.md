# 32. Safety Review Before Live Use

- **Roadmap source**: `spec-roadmap.md`, Sprint 6 > Task 6.5 (subtasks 6.5.1 to 6.5.2)
- **Branch**: `feature/safety-review-before-live-use`
- **Estimate**: 3 h
- **Status**: Not started

## 1. Overview

Review the code that stands between model output and the host, before the real model writes any code.

Business value: the worst failure here is model code reaching the host, and the second is an unearned pass.

Relation to the roadmap: fifth task of Sprint 6, after specs 31 and 13. Spec 33 does not start until it is done.

## 2. Goals and Non-Goals

**Goals**
- Review the guard, sandbox and tools.
- Fix or record every finding.
- Green Docker tests and no forbidden patterns.

**Non-goals**
- New features.
- Closing the known fake-pass limit.
- Reviewing live transcripts (roadmap task 7.5).

## 3. Functional Requirements

1. The `code-scanner` agent and `/security-review` cover the full current `workspace.py`, `sandbox.py` and `tools/`, not only uncommitted changes (subtask 6.5.1).
2. `docs/safety-review.md` (inferred) lists each finding with `fixed` or `accepted`, and a reason for each accepted one.
3. No finding that lets model output reach the host or fake a pass stays open, apart from the limit in `coding-standards.md` section 4.5.
4. Each fix has a test that fails without it.
5. `pytest -q -m docker` passes, with no container left (subtask 6.5.2).
6. A search of `src/` finds no forbidden pattern from `coding-standards.md` section 3, and `subprocess` only in `sandbox.py`.
7. The four quality gates pass after the fixes.
8. No new test module is planned. Tests for fixes go in the module of the file fixed.

## 4. Non-Functional Requirements

- **Safety**: fail closed.
- **Traceability**: every finding has a recorded end.
- **Honesty**: what was not reviewed is stated.

## 5. User Stories

**US-1: Real finding**
- Given a path that escapes the guard
- When reviewed
- Then it is fixed with a test before any live run.

**US-2: Accepted limit**
- Given the in-process pytest risk
- When reviewed
- Then it is recorded with its reason.

**US-3: Docker tests fail**
- Given a failing isolation test
- When run
- Then live use is blocked.

## 6. Dependencies

- Specs 31 (the finished command), 13 (Docker tests).
- Libraries: none.
- External: Docker.

## 7. Data Model and Key Entities

Files: `docs/safety-review.md`, plus any fixes and their tests.

## 8. Interface Contracts

| Heading in `docs/safety-review.md` |
|---|
| Scope and commit reviewed |
| Findings |
| Pattern search |
| Docker test result |
| Known limits |

## 9. Edge Cases and Error Handling

- **A review with no findings**: recorded as such, with the scope.
- **A fix that changes a contract**: update the affected spec and docs.
- **A match in a comment or string**: checked by hand.

## 10. Open Questions and Assumptions

- **Contradiction flagged**: `/security-review` looks at pending changes, but these files will already be merged. Requirement 1 asks for the full files to be reviewed.
- **Assumption**: the findings document and its headings. Add it to `project-structure.md`.

## 11. Milestones

1. **M1** (1 h): run both reviews (6.5.1).
2. **M2** (1 h): fix or record findings (6.5.1).
3. **M3** (1 h): Docker tests and pattern search (6.5.2).
