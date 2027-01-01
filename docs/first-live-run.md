# First Live Run

## Live LLM Smoke Test

- **Command:** `.\.venv\Scripts\python.exe -m pytest -q -m live`
- **Test:** `tests/test_live_llm.py::test_live_llm_tool_roundtrip`
- **Result:** `1 passed, 810 deselected in 2.25s`
- **Notes:** Verified the tool-call roundtrip (`lookup_code` -> made-up result -> final reply) with no
  HTTP 400. The test asserts that the tool call arrives with parsed arguments and a
  `thought_signature`; the client sends the signature back with the result.

## CLI Trial Runs (`tasks\roman-numerals`)

Model: `gemini-3.5-flash-lite` | Results file: `data/results/trial.jsonl`

| Mode | Run ID | Outcome | Test Runs | Model Turns | Duration (s) | Prompt Tokens | Completion Tokens |
|---|---|---|---|---|---|---|---|
| `loop` | `20270101T094711Z-d785255e` | `passed` | 1 | 6 | 22.50 | 7633 | 707 |
| `one-shot` | `20270101T094735Z-b838baa3` | `failed` | 0 | 5 | 14.25 | 5370 | 777 |

### Observations

- **`loop` mode:** Listed files, read `solution/roman.py` and `tests/test_roman.py`, wrote `solution/roman.py`, ran `run_tests` (33 passed, 0 failed), and returned a final answer. Grading in Docker passed (`exit_code=0`).
- **`one-shot` mode:** Listed files, read `solution/roman.py` and `tests/test_roman.py`, wrote `solution/roman.py`, and returned a final answer without running tests (`test_runs=0`). Grading in Docker failed (`exit_code=1`).
- **Why `one-shot` failed:** 32 tests passed and 1 failed, `test_from_roman_invalid[]`.
  `from_roman("")` returned `0` instead of raising `ValueError`, because every part of the model's
  validation regex is optional, so it matches the empty string. (Found by grading the saved workspace
  again in the sandbox.) This is a mistake in the model's code, not a request-format or prompt
  problem, so nothing was changed.
- **API / Prompt:** No HTTP 400 errors or request-format issues occurred in either run, so no code or `docs/llm-provider.md` changes were needed.
