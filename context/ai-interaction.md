# AI Interaction Guidelines: Coding Agent (Python)

## Communication

- Be concise, direct, and explain concepts simply (like I'm 15) using intuitive, real-world analogies and plain English.
- **Local Toolchain Note**: All Python runs through the project's `.venv` (see [`code-build.md`](code-build.md)). Never use the global `python`, `pip` or `pytest`; the only global use is `python -m venv .venv` to create the environment.
- Explain non-obvious design decisions clearly. This is a learning project, so say *why*, not just *what*. The sandbox settings and the grading rules deserve the most explanation.
- Ask before large refactors or architectural changes.
- Don't add features or dependencies not in the project scope ([`project-overview.md`](project-overview.md)). No agent frameworks (LangGraph, CrewAI, etc.).
- Don't add a capability the overview does not list: no shell or command tool, no file deletion, no network in the sandbox, no writing tests. Ask first if one ever seems necessary.
- Never delete files without explicit confirmation.
- Open decisions are the user's to make. Lay out the options and trade-offs, recommend one, and wait for the answer before building on it.

---

## Working With Code (Development Safety)

- Model-written code runs **only** inside the Docker sandbox. Never run it on the host, not even once to debug it.
- Develop and test against throwaway data: pytest's `tmp_path` in tests and the git-ignored `data/` folder for manual runs.
- Never point the agent at a real project or private code without the user's explicit say-so.
- Never write a test or script that changes anything outside a temporary folder or `data/`.
- Do not read files outside this project folder unless the user asks or the docs here point to them.
- Hostile-input tests (path escapes, injected text, infinite loops, network attempts) use data created inside `tmp_path`.
- Stop only containers this project started, by their own name. Never prune or remove other Docker containers, images or volumes.

---

## Workflow

This is the standard workflow used for every feature, tool, or bug fix:

1. **Document** - Document the feature/task in `context/current-feature.md`.
2. **Branch** - Create a new git branch for the feature/fix (e.g., `feature/[feature-name]` or `fix/[fix-name]`).
3. **Implement** - Implement the feature/fix adhering to [`coding-standards.md`](coding-standards.md) and the module boundaries in [`project-structure.md`](project-structure.md).
4. **Verify** - Run the quality gates through `.venv`: `pytest`, `ruff check`, `ruff format --check`, `mypy src`. Tests use fakes for every external service and never call a real API.
5. **Iterate** - Refine logic, error messages, prompts and tool descriptions as needed.
6. **Commit** - Only after the code is verified and the gates pass.
7. **Merge** - Merge into `master` (or `main`).
8. **Delete Branch** - Clean up the feature branch once merged.
9. **Review** - Review generated code periodically and on demand.
10. **Update Tracker** - Mark as completed in `context/current-feature.md` and add an entry to history.
11. **Learn** - Add what failed and what you learned to the project `README.md` ("Notes" section).

> Do NOT commit without permission and until the verification criteria pass. If tests or lint checks fail, resolve the issues first.

---

## Branching

- Create a new branch for every feature or fix.
- Name branches following the pattern:
  - `feature/[feature-name]` (e.g., `feature/docker-sandbox`, `feature/write-file-tool`)
  - `fix/[fix-name]` (e.g., `fix/output-truncation`, `fix/timeout-cleanup`)
  - `refactor/[module-name]` (e.g., `refactor/runner`)
- Ask to delete the branch once merged into `master` (or `main`).
- The enclosing git repository may be rooted above this folder. Always stage explicit paths inside this project; never `git add .` or `git add -A` from a parent directory.

---

## Commits

- Ask before committing (do not auto-commit).
- Use Conventional Commits format (`feat:`, `fix:`, `docs:`, `style:`, `refactor:`, `test:`, `chore:`).
  - Examples: `feat(sandbox): run tests in a container without network`, `fix(workspace): reject paths through symlinks`, `test(agent): cover the test-run limit`
- Keep commits atomic and focused (one logical change per commit).
- Never include AI attribution watermarks in commit messages.
- Never commit `.env`, `.venv/`, `data/` contents, caches, or API keys.

---

## When Stuck

- If something is not resolving after 2–3 attempts, stop and explain the issue clearly.
- Avoid trial-and-error guessing with a provider's message and tool-result format or a library API. Read the official docs (use `/research`) and compare against the exact request/response in the error.
- Check sandbox behavior by observing it: write a Docker test that tries the forbidden thing (network, write, endless loop) instead of assuming a flag blocks it.
- Ask for clarification if the provider, model, tool behavior or data is ambiguous.

---

## Code Changes

- Make minimal, targeted changes to accomplish the task.
- Do not refactor unrelated modules unless explicitly asked.
- Avoid unnecessary dependencies. Every package added to `requirements.txt` needs a reason.
- Maintain the module boundaries and naming conventions in [`project-structure.md`](project-structure.md).
- Any change to `sandbox.py` or `workspace.py` needs a matching hostile-input test in the same commit.

---

## Code Review & Quality Checklist

Review code periodically against [`coding-standards.md`](coding-standards.md), specifically ensuring:

- **Sandbox & workspace safety**:
  - Model-written code runs only in the container: no network, read-only mounts, resource limits, time limit, container removed afterwards.
  - Every file path goes through the workspace guard; `write_file` reaches only the task's solution files.
  - Pass or fail comes from the program's own grading run, never from the model's words.
- **Agent-Loop Correctness**:
  - The loop is bounded by `MAX_ITERATIONS` and ends cleanly on a final answer.
  - Every tool request has a matching tool result in the history, in the right order.
  - `run_tests` is refused after `MAX_TEST_RUNS`, and is absent in one-shot mode.
- **Tool Safety**:
  - No `eval`, `exec`, `os.system`, `shell=True`, `pickle.loads` or `yaml.load` on model-controlled input or external content.
  - Tool arguments are validated against the tool's JSON schema before execution.
  - External content (task text, files, test output) is untrusted data: kept in the tool-result role, cleaned, capped, and never allowed to change the agent's rules.
  - Every network call and subprocess has a timeout.
- **Error Architecture**:
  - Exceptions come from the `CodingAgentError` hierarchy. No bare `except:`, no silent `except Exception: pass`.
  - Tool failures and failing tests are returned to the model as a tool result instead of crashing the loop.
- **Secrets & Privacy**:
  - API keys come from `.env`, never from source, logs, tests, or commits, and are never passed into the container.
  - Private content and absolute host paths are not written to logs.
- **Logging**:
  - `logging` module with tool name and latency. Untrusted strings are sanitized before logging. `print()` only in `cli.py` (and `scripts/`).
- **Tests**:
  - Offline, fakes for every external service, temporary data, failure paths covered.
