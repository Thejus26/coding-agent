# Current Feature: environment-and-tooling

## Status

In Progress

## Goals

Spec: `context/specs/01-environment-and-tooling.md` (roadmap task 1.1, 4 h). Branch: `feature/environment-and-tooling`.

A reproducible project-local environment and the tool settings every later spec relies on, with an empty `coding_agent` package and a green baseline from a clean clone.

### Deliverables

- [x] M1: `.venv` created with Python 3.10+
- [x] M1: `requirements.txt` with only `python-dotenv`, pinned with `==`
- [x] M1: `requirements-dev.txt` with `pytest`, `ruff`, `mypy`, pinned with `==`; both files install cleanly
- [x] M2: `pyproject.toml` matching `context/code-build.md` section 4
- [x] M2: `src/coding_agent/__init__.py` with a module docstring
- [x] M2: `pip install -e .` succeeds and `python -c "import coding_agent"` exits 0 (both via `.venv`)
- [x] M3: `.env.example` with placeholders only (see Notes)
- [x] M3: existing `.gitignore` kept and checked with `git check-ignore`
- [x] M3: `tests/__init__.py` and `tests/test_package.py`
- [x] M3: all four gates exit 0: `pytest -q` (1 passed), `ruff check .`, `ruff format --check .`, `mypy src`
- [x] M4: local `data/` folder; `git status` shows nothing under it
- [x] M4: hook checked by hand and the result, including the `docker` gap, recorded under Notes

### Key Signatures

None. This feature adds no functions or classes.

### Errors

None raised. `errors.py` belongs to spec 02.

### Tool Schema

Not applicable.

### Test Scenarios

- `tests/test_package.py`: import `coding_agent` and assert it has a docstring. This also stops pytest exiting with code 5 (no tests collected).
- `git check-ignore` matches `.env`, `.venv/`, `data/`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `.mypy_cache/`, `graphify-out/`, and does not match `.env.example`.
- Hook: a `.\.venv\Scripts\python.exe -m ...` command and `docker --version` are allowed; a plain global `pytest --version` is denied with a message naming the `.venv` command.

## Notes

### `pyproject.toml` contents

- `[build-system]`; `[project]` name `coding-agent`, `requires-python = ">=3.10"`; `[tool.setuptools.packages.find]` `where = ["src"]`.
- ruff: line length 100, target `py310`, `extend-exclude = [".claude", ".agents", "tasks", "data"]`, format excludes `*.md`, lint `E, F, I, B, UP, S, T20`, the three per-file ignores.
- mypy `strict = true`; pytest `pythonpath = ["src"]`, markers `live` and `docker`, both deselected by default.

### `.env.example` contents

- `LLM_API_KEY=your-key-here`
- `LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai`
- `MODEL_NAME=gemini-3.5-flash-lite`
- Commented optional names: `MAX_ITERATIONS`, `MAX_TEST_RUNS`, `TEST_TIMEOUT_SECONDS`, `SANDBOX_IMAGE`, `LLM_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES`
- One line noting that Gemini's free tier uses submitted content.

### Boundaries

- Out of scope: errors, config and `load_settings()` (spec 02); data types and fakes (spec 03); Dockerfile and image build (roadmap 3.1); CI, deployment, agent frameworks.
- Copy `.env.example` to `.env` only if `.env` does not exist. Never overwrite it.
- No code or test may assume `data/` exists.
- All Python runs through `.venv`; the only global use is `python -m venv .venv`. Commands must work from a path with spaces.

### Decisions and known gaps

- `jsonschema`, `types-jsonschema` (roadmap 4.1) and `httpx` (roadmap 5.1) are left out, although roadmap subtask 1.1.1 lists them. This follows `.claude/rules/build.md`: add a package when a feature first needs it.
- Both copies of `guard-python-env.py` were checked by hand. Both allow `.\.venv\Scripts\python.exe -m pytest -q` and `docker --version`, and deny a global `pytest --version`.
- Known gap: `.claude/hooks/guard-python-env.py` (used by Claude Code) allows any command containing the word `docker`, so it lets `pytest -q -m docker` and `python x.py; docker ps` through. `.agents/scripts/guard-python-env.py` denies both. Recorded, not fixed here.
- The hook also allows a command if the hook itself crashes, so it is a safety net only.
- `graphify` is not added to `requirements-dev.txt`.

## History

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
