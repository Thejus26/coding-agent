# 08. Candidate Practice Tasks

- **Roadmap source**: `spec-roadmap.md`, Sprint 2 > Task 2.5 (subtasks 2.5.1 to 2.5.5)
- **Branch**: `feature/candidate-practice-tasks`
- **Estimate**: 11.5 h
- **Status**: Not started

## 1. Overview

Write 14 small Python tasks in `tasks/`, each with a description, a starter file and tests, plus a reference solution kept elsewhere. Trial runs later pick 10 of them.

Business value: the comparison is only meaningful if some tasks need several fix rounds. Too easy and both modes pass; too hard and both fail.

Relation to the roadmap: last task of Sprint 2, after spec 04. Roadmap task 3.6 proves the tasks in the sandbox and task 7.4 chooses the final 10.

## 2. Goals and Non-Goals

**Goals**
- 14 tasks that load without error, spread over three difficulty levels.
- A reference solution for each, outside the task folder.
- Every task file small enough for the model to see whole.

**Non-goals**
- Running any task or solution (roadmap task 3.6).
- Choosing the final 10 (task 7.4).
- The hostile and endless-loop tasks (task 7.2).
- Public benchmarks and other languages (out of scope).

## 3. Functional Requirements

1. Each task is `tasks/<kebab-name>/` with `task.md`, `task.json` (`{"expected_tests": N}`), one starter file in `solution/` and one `tests/test_<module>.py`.
2. Easier tasks: `roman-numerals`, `run-length-encoding`, `balanced-brackets`, `word-frequency`, `merge-intervals`.
3. Medium tasks: `lru-cache`, `matrix-spiral`, `semver-compare`, `csv-line-parser`, `bank-ledger`.
4. Harder tasks: `expression-evaluator`, `text-justify`, `business-days`, `toposort-with-cycles`.
5. `task.md` states the function or class signatures and every edge case the tests check. No test relies on an unstated rule.
6. A starter file defines the signatures and raises `NotImplementedError`, so it fails its tests (inferred).
7. Tests import the solution by module name, such as `from roman import to_roman` (inferred: the sandbox puts `solution/` on the import path).
8. Code and tests use only the standard library and `pytest`: no files, network, clock, randomness or third-party packages. `business-days` takes its holidays as an argument.
9. `expected_tests` equals the number of tests pytest will report, counting each parametrized case. It is counted by reading until task 3.6 confirms it.
10. Each task has a reference solution in `tests/task_solutions/<name>/` with the same file name (inferred). Nothing there is named `test_*.py`.
11. No starter, test or reference solution is run or imported on the host. Reference solutions written by an assistant are model-written code.
12. `tests/test_tasks.py` loads all 14 with `load_task`, checks each has a reference solution, checks every task file is at most `MAX_OBSERVATION_CHARS` characters, and imports none of them.

## 4. Non-Functional Requirements

- **Safety**: task code runs only in the sandbox.
- **Reproducibility**: the same solution always gives the same result.
- **Privacy**: tasks are throwaway practice problems with no real names or data, since they are sent to Gemini.
- **Performance**: each task's tests are written to finish in under 10 seconds (roadmap 3.6.3).
- **Clarity**: a person can solve each task from `task.md` alone.

## 5. User Stories

**US-1: A task loads**
- Given `tasks/roman-numerals`
- When `load_task` runs
- Then it succeeds.

**US-2: The solution stays hidden**
- Given a workspace copy of a task
- When its files are listed
- Then no reference solution is there.

**US-3: A too-long file is caught**
- Given a task file over the limit
- When `test_tasks.py` runs
- Then it fails and names the file.

## 6. Dependencies

- Specs 04 (`load_task`).
- Libraries: pytest (inside the sandbox later), standard library.
- External: none.

## 7. Data Model and Key Entities

Files: `tasks/<name>/...` (14 folders), `tests/task_solutions/<name>/<module>.py`, `tests/test_tasks.py`.

## 8. Interface Contracts

| Task | Module | What it checks (inferred) |
|---|---|---|
| `roman-numerals` | `roman` | Subtractive forms, range limits |
| `run-length-encoding` | `rle` | Empty input, runs over 9, round trip |
| `balanced-brackets` | `brackets` | Nesting, other characters |
| `word-frequency` | `words` | Case, punctuation, tie order |
| `merge-intervals` | `intervals` | Unsorted, touching, empty |
| `lru-cache` | `lru` | Eviction order, updates, size 0 |
| `matrix-spiral` | `spiral` | Single row or column, empty |
| `semver-compare` | `semver` | Pre-release ordering, build metadata |
| `csv-line-parser` | `csvline` | Quotes, doubled quotes, empty fields |
| `bank-ledger` | `ledger` | Overdraft refusal, transfer all-or-nothing |
| `expression-evaluator` | `calc` | Precedence, unary minus, brackets, bad input |
| `text-justify` | `justify` | Space spread, last line, long words |
| `business-days` | `bizdays` | Weekends, holidays, reversed dates |
| `toposort-with-cycles` | `toposort` | Stable order, reporting a cycle |

`expression-evaluator` forbids `eval` in its description.

## 9. Edge Cases and Error Handling

- **A standard module does the whole task** (`csv`, `graphlib`): possible; the tests cannot fully stop it. Trial runs show whether the task is too easy.
- **A module name that shadows a standard one**: avoided (`csvline`, not `csv`).
- **A wrong test**: found only when the reference solution runs in task 3.6.
- **A model that hard-codes the answers**: tests are readable. Use several cases per rule, and review solutions by hand later.

## 10. Open Questions and Assumptions

- **Open** (roadmap question 9): which 10 are kept is your decision in subtask 7.4.3.
- **Open** (roadmap question 1, resolved): the tasks are our own, so results are not comparable to benchmarks.
- **Contradiction flagged**: the roadmap's Sprint 2 goal speaks of a guarded workspace, and these tasks cannot be verified in Sprint 2. Verification waits for task 3.6 because model-written code may run only in the sandbox.
- **Assumption**: module names and checked behaviors in section 8.
- **Assumption**: `tests/test_tasks.py` has no matching source module, unlike the other test files.

## 11. Milestones

1. **M1** (2.5 h): five easier tasks (2.5.1).
2. **M2** (3 h): five medium tasks (2.5.2).
3. **M3** (3 h): four harder tasks (2.5.3).
4. **M4** (2.5 h): reference solutions (2.5.4).
5. **M5** (0.5 h): `test_tasks.py` size and load checks (2.5.5).
