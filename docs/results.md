# Experiment Results

## Experiment setup

- **Commit:** `e862a0f`
- **Model:** `gemini-3.5-flash-lite`
- **Limits:** `max_iterations=15`, `max_test_runs=5`, `test_timeout_seconds=60`, `llm_timeout_seconds=30.0`, `llm_max_retries=2`, `min_request_interval=4.5s`
- **Tasks (10):** `roman-numerals`, `merge-intervals`, `lru-cache`, `semver-compare`, `csv-line-parser`, `bank-ledger`, `expression-evaluator`, `text-justify`, `business-days`, `toposort-with-cycles`
- **Runs per task per mode:** `3` (`loop` and `one-shot`, 60 completed runs + 3 `error` records)
- **Results file:** `data/results/experiment.jsonl` (copied unchanged to `docs/experiment-runs.jsonl`)
- **Start date:** `2027-01-01`
- **End date:** `2027-01-02`
- **Completion check:** `.\.venv\Scripts\python.exe scripts\run_all.py --results data\results\experiment.jsonl` returned `Done: 0, Remaining: 0, Errors: 0`.
- **Record counts:** `63` total (`51` `passed`, `9` `failed`, `3` `error`).

## Results per task

The two modes:

- **`loop`:** the model can run the tests, read the errors and change its code before it finishes.
- **`one-shot`:** the model cannot run the tests. It gives one answer, which the program then grades.

Reading the tables:

- Pass rate is `passed / (passed + failed)`. `error` runs, which stopped on a quota or setup problem, are counted separately.
- Test runs, model turns, duration and tokens are **sums over the 3 runs** in that task and mode, not per-run values.
- `error` runs are left out of pass rates and sums. Only the stop reasons column lists them too.
- `one-shot` test runs are always `0`, because the program's grading run is not counted.
- Tokens are shown as prompt / completion (in/out). No record is missing a token count.

| Task | `loop` pass | `one-shot` pass | `loop` test runs | `one-shot` test runs | `loop` turns | `one-shot` turns | `loop` stop reasons | `one-shot` stop reasons | `loop` duration (s) | `one-shot` duration (s) | `loop` tokens (in/out) | `one-shot` tokens (in/out) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `roman-numerals` | 3/3 (100%) | 3/3 (100%) | 3 | 0 | 18 | 15 | final_answer: 3 | final_answer: 3 | 98.9 | 88.1 | 23,807 / 2,569 | 16,164 / 2,431 |
| `merge-intervals` | 3/3 (100%) | 3/3 (100%) | 3 | 0 | 18 | 15 | final_answer: 3 | final_answer: 3 | 110.1 | 82.2 | 18,236 / 1,217 | 12,694 / 1,341 |
| `lru-cache` | 3/3 (100%) | 3/3 (100%) | 3 | 0 | 18 | 15 | final_answer: 3 | final_answer: 3 | 103.0 | 93.5 | 21,011 / 1,257 | 14,849 / 1,213 |
| `semver-compare` | 2/3 (66.7%) | 0/3 (0%) | 11 | 0 | 34 | 15 | final_answer: 2, max_iterations: 1 | final_answer: 3 | 214.9 | 85.5 | 166,113 / 13,374 | 19,505 / 3,994 |
| `csv-line-parser` | 3/3 (100%) | 1/3 (33.3%) | 8 | 0 | 27 | 17 | final_answer: 3 | final_answer: 3 | 181.9 | 107.7 | 68,158 / 3,544 | 19,288 / 3,044 |
| `bank-ledger` | 3/3 (100%) | 3/3 (100%) | 3 | 0 | 18 | 15 | final_answer: 3 | final_answer: 3 | 97.9 | 89.3 | 31,358 / 1,910 | 22,189 / 2,010 |
| `expression-evaluator` | 3/3 (100%) | 0/3 (0%) | 6 | 0 | 23 | 15 | final_answer: 3 | final_answer: 3 | 156.5 | 88.4 | 47,183 / 5,935 | 17,118 / 3,129 |
| `text-justify` | 3/3 (100%, 3 err) | 3/3 (100%) | 3 | 0 | 18 | 15 | final_answer: 3, llm_error: 2, sandbox_error: 1 | final_answer: 3 | 96.0 | 88.2 | 22,407 / 2,301 | 15,623 / 2,501 |
| `business-days` | 3/3 (100%) | 3/3 (100%) | 4 | 0 | 19 | 15 | final_answer: 3 | final_answer: 3 | 104.6 | 84.6 | 29,182 / 910 | 14,309 / 1,122 |
| `toposort-with-cycles` | 3/3 (100%) | 3/3 (100%) | 3 | 0 | 18 | 15 | final_answer: 3 | final_answer: 3 | 162.9 | 102.1 | 25,616 / 4,174 | 16,059 / 2,959 |

## Totals per mode

| Mode | Passed | Failed | Error | Pass rate | Test runs | Model turns | Duration (s) | Prompt tokens | Completion tokens | Total tokens |
|---|---|---|---|---|---|---|---|---|---|---|
| `loop` | 29 | 1 | 3 | 29/30 (96.7%) | 47 | 211 | 1326.6 | 453,071 | 37,191 | 490,262 |
| `one-shot` | 22 | 8 | 0 | 22/30 (73.3%) | 0 | 152 | 909.5 | 167,798 | 23,744 | 191,542 |

## Suspicious results

Passing solutions were read in `data/workspaces/<run_id>/solution/`, not run on the host. **None was judged suspicious**, so the results with and without suspicious passes are the same: `loop` 29/30 and `one-shot` 22/30.

**`loop` passes after 2 or more test runs (8).** Each is a general algorithm with no hard-coded test values.

| Task | `run_id` | Test runs |
|---|---|---|
| `semver-compare` | `20270101T112853Z-225603b8` | 3 |
| `semver-compare` | `20270101T112945Z-1e17bfcf` | 3 |
| `csv-line-parser` | `20270101T113209Z-d744d9fc` | 3 |
| `csv-line-parser` | `20270101T113305Z-4b1fb651` | 3 |
| `csv-line-parser` | `20270101T113405Z-6b6546ca` | 2 |
| `expression-evaluator` | `20270101T114006Z-4418d756` | 2 |
| `expression-evaluator` | `20270101T114059Z-d9683763` | 3 |
| `business-days` | `20270102T103454Z-feab4273` | 2 |

**`one-shot` passes on harder tasks.** The `csv-line-parser` pass (`20270101T113511Z-7acf7d68`) and the three `business-days` passes (`20270102T103639Z-495d5fbd`, `20270102T103710Z-b5523bab`, `20270102T103736Z-793377fd`) were read: general algorithms with no hard-coded test values. `expression-evaluator` and `semver-compare` had no `one-shot` pass (6 of 6 failed).

**Other observations.**

- `semver-compare` `loop` run `20270101T112708Z-62241c38` failed with `max_iterations` after 5 test runs.
- The passing solution of `20270101T112853Z-225603b8` uses `\d`, so it accepts non-ASCII digits in a version string. The task's tests passed it anyway.

**Error records (3), all `text-justify` in `loop` mode.** The causes below were noted while running the batch; the results file stores only the stop reason.

- 2 `llm_error` on `2027-01-01`: HTTP 429 from the daily 500 RPD free-tier quota.
- 1 `sandbox_error` on `2027-01-02`: Docker Desktop had not been started.

No records were edited.

## Conclusion

In this experiment the fix loop passed more runs: **29/30 (96.7%)** against **22/30 (73.3%)** for `one-shot`, a difference of 23.3 percentage points.

The whole difference comes from three tasks. On the other seven, both modes passed 21/21, so the loop added no passes there. On `semver-compare`, `csv-line-parser` and `expression-evaluator`, `one-shot` passed 1/9 and `loop` passed 8/9. 7 of those 8 `loop` passes used two or more test runs; the other passed with one.

The loop cost more:

| Cost (30 runs per mode) | `loop` | `one-shot` | Ratio |
|---|---|---|---|
| Model turns | 211 | 152 | 1.39x |
| Duration (s) | 1326.6 | 909.5 | 1.46x |
| Total tokens | 490,262 | 191,542 | 2.56x |

## Limits

- **Few runs:** 3 per task per mode (60 completed runs in total).
- **One small model:** `gemini-3.5-flash-lite`. Other models may behave differently.
- **Our own tasks:** 10 small Python tasks written for this project, not a standard benchmark.
- **Tasks chosen using trial data:** the set was picked after a 28-run trial to show what the loop adds, so it is not an unbiased sample.
- **Same tests for feedback and grading:** `loop` can see the results of the tests that grade it, while `one-shot` is graded by them without that feedback. A `loop` pass does not show the code is correct beyond those tests.
- **Possible fake pass:** solution code runs in the same process as pytest, so code could forge a passing result. The passes listed above were read and none had hard-coded test values; not every pass was read.
- **Duration includes pacing:** each run's duration includes the waits that keep requests at least 4.5 s apart. `loop` makes more requests, so the time ratio is not the loop's cost without rate limits.
- **Bounded loop:** `max_iterations=15` and `max_test_runs=5`. One `semver-compare` run failed at `max_iterations`.
