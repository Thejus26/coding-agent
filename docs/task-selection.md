# Task Selection

## Selection rule

Written before running the selection trials:

1. **Goal:** Choose 10 tasks from the 14 candidates that best measure what the self-correction loop (`loop` mode) adds over `one-shot` mode.
2. **Primary signal:** Prefer tasks where `loop` passes (especially when it uses `run_tests` to catch and fix a bug) and `one-shot` fails, or where `loop` shows a clear advantage over `one-shot`.
3. **Secondary signal:** Include a balanced mix of difficulty (some easy/medium tasks that pass in both modes, and harder tasks where the loop is needed) while avoiding tasks that are ambiguous or impossible in both modes.
4. **Tie-breaker:** Prefer tasks with clean, fast test suites and diverse problem types (parsing, algorithms, state, date/math).

### Amendment (2027-01-01, made after seeing the results)

The rule above has no counts, so it does not settle which 10 to take. These definitions and
counts were added after the trials and approved by the user:

- **Needs fixes:** one-shot failed, or `loop` used 2 or more test runs.
- **Easy:** both modes passed and `loop` used 1 test run.
- The set holds all 4 tasks that need fixes and 6 easy ones. An earlier proposal asked for at least
  5 tasks that need fixes; it was relaxed because only 4 candidates qualify.

## Trial results

28 runs completed (`0` errors) using `.\.venv\Scripts\python.exe scripts\run_all.py --runs 1 --results data\results\selection.jsonl` with `gemini-3.5-flash-lite`:

| Task | `loop` outcome (test runs, turns) | `one-shot` outcome (turns) |
|---|---|---|
| `roman-numerals` | `passed` (1, 6) | `passed` (5) |
| `run-length-encoding` | `passed` (1, 6) | `passed` (5) |
| `balanced-brackets` | `passed` (1, 6) | `passed` (5) |
| `word-frequency` | `passed` (1, 6) | `passed` (5) |
| `merge-intervals` | `passed` (1, 6) | `passed` (5) |
| `lru-cache` | `passed` (1, 6) | `passed` (5) |
| `matrix-spiral` | `passed` (1, 6) | `passed` (5) |
| `semver-compare` | `passed` (2, 8) | `failed` (5) |
| `csv-line-parser` | `passed` (3, 9) | `passed` (6) |
| `bank-ledger` | `passed` (1, 6) | `passed` (5) |
| `expression-evaluator` | `passed` (3, 9) | `failed` (6) |
| `text-justify` | `passed` (1, 6) | `passed` (5) |
| `business-days` | `passed` (2, 7) | `passed` (5) |
| `toposort-with-cycles` | `passed` (1, 6) | `passed` (5) |

**Limits of these results**

- The 10 were chosen using this trial data, which can favor one mode. The set was built to show
  what the loop adds, so the later comparison is not an unbiased sample of tasks.
- One run per mode is noisy and is not a pass rate. `roman-numerals` in `one-shot` mode failed in
  the first live run (`data/results/trial.jsonl`) and passed in this trial.

## Changes to tasks

No task was changed. All 14 candidates passed in `loop` mode, so none was impossible. 10 of the 14
were easy. The user chose to keep them as they are rather than make some harder: hardening would
need new tests, a Docker recheck and new trials, and would steer the set further after the results
were known. The cost is that a difference between the modes will probably come from few tasks.

## Chosen 10

Approved by the user on 2027-01-01.

| Task | Group | Reason |
|---|---|---|
| `semver-compare` | needs fixes | `one-shot` failed; `loop` used 2 test runs |
| `expression-evaluator` | needs fixes | `one-shot` failed; `loop` used 3 test runs |
| `csv-line-parser` | needs fixes | `loop` used 3 test runs |
| `business-days` | needs fixes | `loop` used 2 test runs |
| `roman-numerals` | easy | `one-shot` failed in the earlier live run |
| `bank-ledger` | easy | stored state |
| `toposort-with-cycles` | easy | graphs |
| `text-justify` | easy | text layout |
| `lru-cache` | easy | data structure |
| `merge-intervals` | easy | intervals |

Left out, all easy and judged to add less variety than the six kept: `run-length-encoding`,
`balanced-brackets`, `word-frequency`, `matrix-spiral`. Their folders stay in `tasks/`.
