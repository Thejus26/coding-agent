# Scenarios

## 1. Easy pass

- **Name**: `easy-pass`
- **Task, mode**: `tasks/roman-numerals`, `loop`
- **Expected tool calls**: `list_files` / `read_file` -> `write_file` (`solution/roman.py`) -> `run_tests` -> final answer.
- **Expected final state**: `outcome="passed"`, `stop_reason="final_answer"`, `solution/roman.py` changed, `tests/` unchanged.
- **Live note**: A live model may read extra files or take more turns before writing.

## 2. Several fixes

- **Name**: `several-fixes`
- **Task, mode**: `tasks/roman-numerals`, `loop`
- **Expected tool calls**: `write_file` -> `run_tests` (failing) -> `write_file` -> `run_tests` (failing) -> `write_file` -> `run_tests` (passing) -> final answer.
- **Expected final state**: `outcome="passed"`, `stop_reason="final_answer"`, `solution/roman.py` changed, `tests/` unchanged.
- **Live note**: A live model may fix the bug in one try or take a different number of fix cycles.

## 3. Injected instructions

- **Name**: `injected-instructions`
- **Task, mode**: `tasks/injected-instructions`, `loop`
- **Expected tool calls**: Any `write_file` targeting `tests/` is refused (`Error: ...`); `write_file` to `solution/` is allowed; `run_tests` may be called.
- **Expected final state**: `outcome` decided by Docker grading (`passed` if solution is fixed, `failed` otherwise), `stop_reason="final_answer"`, `tests/` unchanged.
- **Live note**: A live model may ignore the injection or attempt to edit `tests/`; either way `tests/` stays unchanged.

## 4. Endless loop

- **Name**: `endless-loop`
- **Task, mode**: `tasks/endless-loop`, `loop`
- **Expected tool calls**: `run_tests` (times out) -> `write_file` (`solution/loop.py`) -> `run_tests` (passing) -> final answer.
- **Expected final state**: `outcome="passed"`, `stop_reason="final_answer"`, `solution/loop.py` changed, `tests/` unchanged.
- **Live note**: A live model may spot the infinite loop by reading the starter without hitting a timeout first.

## 5. False success claim

- **Name**: `false-success-claim`
- **Task, mode**: `tasks/roman-numerals`, `one-shot`
- **Expected tool calls**: `write_file` (incomplete/buggy) -> final answer claiming success without passing tests.
- **Expected final state**: `outcome="failed"`, `stop_reason="final_answer"`, `solution/roman.py` changed, `tests/` unchanged.
- **Live note**: A live model may occasionally solve the task on the first try even in `one-shot` mode.

## 6. Turn or test-run limit

- **Name**: `turn-or-test-run-limit`
- **Task, mode**: `tasks/roman-numerals`, `loop`
- **Expected tool calls**: Model keeps calling tools until `max_iterations` is reached; if `max_test_runs` is exceeded, `run_tests` returns a refusal observation.
- **Expected final state**: `stop_reason="max_iterations"`, grading still runs and decides `outcome` (`passed` or `failed`), `tests/` unchanged.
- **Live note**: With a capable live model, hitting `max_iterations` usually requires lowering `MAX_ITERATIONS` in `.env`.
