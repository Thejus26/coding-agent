# Experiment Results

## Setup

- **Commit:** `e862a0f`
- **Model:** `gemini-3.5-flash-lite`
- **Limits:** `max_iterations=15`, `max_test_runs=5`, `test_timeout_seconds=60`, `llm_timeout_seconds=30.0`, `llm_max_retries=2`, `min_request_interval=4.5s`
- **Tasks (10):** `roman-numerals`, `merge-intervals`, `lru-cache`, `semver-compare`, `csv-line-parser`, `bank-ledger`, `expression-evaluator`, `text-justify`, `business-days`, `toposort-with-cycles`
- **Runs per task per mode:** `3` (`loop` and `one-shot`, 60 runs total)
- **Results file:** `data/results/experiment.jsonl`
- **Start date:** `2027-01-01`
- **End date:** `2027-01-02`

## Review notes

- **Completion check:** `.\.venv\Scripts\python.exe scripts\run_all.py --results data\results\experiment.jsonl` returned `Done: 0, Remaining: 0, Errors: 0`.
- **Record counts in `data/results/experiment.jsonl`:** `63` total (`51` `passed`, `9` `failed`, `3` `error` records kept for spec 40).
- **Error records (3):**
  - 2 on `2027-01-01` with stop reason `llm_error` (`text-justify`, `loop`). The cause, HTTP 429 from the daily 500 RPD free-tier quota, was noted while running the batch; the results file does not store it.
  - 1 on `2027-01-02` with stop reason `sandbox_error` (`text-justify`, `loop`). The cause, noted while running, was that Docker Desktop had not been started.
- **No records were edited.**

### Suspicious results

Final solutions were read in `data/workspaces/<run_id>/solution/`, not run on the host.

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

**`one-shot` passes on harder tasks.**
- `expression-evaluator` and `semver-compare`: none passed (6 of 6 failed).
- `csv-line-parser` (`20270101T113511Z-7acf7d68`) and `business-days` (`20270102T103639Z-495d5fbd`, `20270102T103710Z-b5523bab`, `20270102T103736Z-793377fd`): read, general algorithms with no hard-coded test values.

**Other observations.**
- `semver-compare` `loop` run `20270101T112708Z-62241c38` failed with `max_iterations` after 5 test runs.
- The passing solution of `20270101T112853Z-225603b8` uses `\d`, so it accepts non-ASCII digits in a version string. The task's tests passed it anyway.
