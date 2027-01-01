# Safety Review Before Live Use

**Status:** no open finding blocks live use, and the Docker tests pass. `/security-review` could not be run (see below).

## Scope and commit reviewed

- **Commit reviewed:** `32bc2f7`. The fixes below are changes on top of it.
- **Method:** the `code-scanner` agent read the full files. The audit itself was by reading; the Docker tests were run afterwards.
- **Reviewed:**
  - `src/coding_agent/workspace.py`
  - `src/coding_agent/sandbox.py`
  - `src/coding_agent/tools/` (all files)
  - `src/coding_agent/runner.py` and `task.py`, only for how a sandbox result becomes pass or fail
- **Not reviewed:**
  - `agent.py`, `llm.py`, `config.py`, `cli.py`, `errors.py`, `logtext.py`, `models.py`, `__main__.py`
  - The rest of `runner.py` and `task.py`
  - `.env` handling and the `docker/` image
  - The fixes themselves had no second independent review.
- **`/security-review`:** not run. It compares against `origin/HEAD`, which this repository does not have, and it would only see pending changes, not the full files.

## Findings

| ID | Finding | Status | Fix and test |
|---|---|---|---|
| F1 | Docker stored all container output with no size cap, so model code could fill the Docker disk. | fixed | `--log-driver none`. Exact-argv test and Docker test. |
| F2 | The time limit existed only in the host process, so a container could outlive a killed run. | fixed | `timeout --signal=KILL` inside the container, 10 s above the host limit. Exact-argv test and Docker test. |
| F3 | A non-`SandboxError` failure in the sandbox reached the model as a tool error and the run carried on. | fixed | Converted to `SandboxError` after cleanup. `tests/test_sandbox.py`. |
| F4 | A broken output pipe was ignored, so a correct solution could be graded `failed`. | fixed | Raises `SandboxError`. `tests/test_sandbox.py`. An output reader that does not finish in 2 s still only warns. |
| F5 | `write_file` had no length limit on `path`. | fixed | `maxLength` 200. `tests/test_write_file.py`. |
| F6 | The model can read the tests, so it can hard-code the expected answers. | accepted | Reading the tests is part of the design. Read the final solutions when reporting results (roadmap 7.5.3, 8.1.3). |

The review found no path by which model output runs on the host or leaves the workspace, and no new way to fake a pass. This comes from reading the code; the Docker tests cover isolation, not every path.

Noted outside the scope and not fixed: `runner.py` writes a run record only for `LLMError` and `SandboxError`. Any other exception leaves no record. It cannot produce a pass.

## Pattern search

Searched `src/` for the forbidden patterns in `coding-standards.md` section 3:

- `subprocess` is imported and used only in `sandbox.py`, with argument lists and no `shell=True`.
- `print` appears only in `cli.py`.
- The `except Exception` handlers in `cli.py`, `runner.py` and `tools/registry.py` each report, log or re-raise.
- No `eval`, `exec`, `compile`, `__import__`, `os.system`, `os.popen`, `pickle`, `yaml.load`, `breakpoint` or bare `except`.

## Docker test result

- **Command:** `.\.venv\Scripts\python.exe -m pytest -q -m docker`
- **Result:** 26 passed, 784 deselected (Docker 29.8.1, image `coding-agent-sandbox`).
- No `coding-agent-` container was left afterwards.
- With the in-container `timeout` removed in a scratch copy, the new test fails because the container keeps running.

## Known limits

- **Fake pass (accepted):** solution code runs in the same process as pytest, so deliberately hostile code could fake a result (`coding-standards.md` section 4.5). Closing it is out of scope. Read the final solution when a pass looks suspicious.
- **Hard-coded answers:** see F6.
