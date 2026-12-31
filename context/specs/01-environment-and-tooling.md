# 01. Environment and Tooling

- **Roadmap source**: `spec-roadmap.md`, Sprint 1 > Task 1.1 (subtasks 1.1.1 to 1.1.6)
- **Branch**: `feature/environment-and-tooling`
- **Estimate**: 4 h
- **Status**: Not started

## 1. Overview

Create the reproducible, project-local Python environment and the tool settings that every later spec relies on (pytest, ruff, mypy), with an empty `coding_agent` package. It also creates the git-ignored `data/` folder and checks that the project hooks guard the right commands.

Business value: a fresh clone reaches a green baseline in one pass, and the safety habits (venv only, pinned dependencies, secrets out of git) hold from the first commit.

Relation to the roadmap: first task of Sprint 1. Every other spec depends on it. The sandbox image is built later (roadmap task 3.1).

## 2. Goals and Non-Goals

**Goals**
- A repeatable setup from a clean clone.
- Pinned runtime and dev requirements.
- One `pyproject.toml` holding ruff, mypy and pytest settings.
- A safe `.env.example` and a checked `.gitignore`.
- The four quality gates running green on an empty package.

**Non-goals**
- Errors, configuration and `load_settings()` (spec 02).
- Data types and test fakes (spec 03).
- The Dockerfile and the image build (roadmap task 3.1).
- CI, deployment and agent frameworks (out of scope in the overview).

## 3. Functional Requirements

1. `python -m venv .venv` creates the environment, and both install commands in `context/code-build.md` section 2 succeed in it on Windows with Python 3.10.
2. `requirements.txt` pins every package with `==`. At this stage it holds only `python-dotenv` (see section 10).
3. `requirements-dev.txt` pins `pytest`, `ruff` and `mypy` with `==`.
4. `pyproject.toml` matches `context/code-build.md` section 4: `[build-system]`, `[project]` (name `coding-agent`, `requires-python = ">=3.10"`), `[tool.setuptools.packages.find]` (`where = ["src"]`), `[tool.ruff]` (line length 100, target `py310`, `extend-exclude = [".claude", ".agents", "tasks", "data"]`), `[tool.ruff.format]` (excludes `*.md`), `[tool.ruff.lint]` (`E, F, I, B, UP, S, T20`), the three per-file ignores, `[tool.mypy]` (`strict = true`) and `[tool.pytest.ini_options]` (`pythonpath = ["src"]`, markers `live` and `docker`, both deselected by default).
5. `src/coding_agent/__init__.py` exists with a module docstring.
6. `.\.venv\Scripts\python.exe -m pip install -e .` succeeds, and `.\.venv\Scripts\python.exe -c "import coding_agent"` exits 0.
7. `.env.example` holds `LLM_API_KEY=your-key-here`, `LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai`, `MODEL_NAME=gemini-3.5-flash-lite`, the commented optional names `MAX_ITERATIONS`, `MAX_TEST_RUNS`, `TEST_TIMEOUT_SECONDS`, `SANDBOX_IMAGE`, `LLM_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES`, a one-line note that Gemini's free tier uses submitted content, and no real value.
8. The existing `.gitignore` is kept, and `git check-ignore` matches `.env`, `.venv/`, `data/`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `.mypy_cache/` and `graphify-out/`, but not `.env.example`.
9. `data/` exists locally, and `git status` shows nothing under it.
10. The project hooks are checked by hand: a documented `.\.venv\Scripts\python.exe -m ...` command and `docker --version` are allowed, and a plain global `pytest --version` is denied. The result, including the gap in section 10, is written in the feature notes.
11. `tests/__init__.py` and `tests/test_package.py` exist. The test imports `coding_agent` and asserts it has a docstring. All four gates exit 0: `pytest -q`, `ruff check .`, `ruff format --check .`, `mypy src`.

## 4. Non-Functional Requirements

- **Reproducibility**: installing the two requirements files into a new venv gives the same versions each time.
- **Privacy**: no secret appears in any committed file.
- **Isolation**: every Python command runs through `.venv`; nothing is installed globally.
- **Portability**: commands are PowerShell and work from a path that contains spaces.
- **Typing**: `mypy --strict` passes on `src/`.

## 5. User Stories

**US-1: Set up from a clean clone**
- Given a fresh clone and Python 3.10 installed
- When the developer runs the setup commands
- Then `.venv` exists and `import coding_agent` works.

**US-2: Secrets stay out of git**
- Given a developer who creates `.env` with a real key
- When they run `git status`
- Then `.env`, `.venv/` and `data/` do not appear.

**US-3: Global Python is refused**
- Given the project hooks are active
- When a global `pytest --version` is attempted
- Then it is denied with a message naming the `.venv` command.

## 6. Dependencies

- Specs: none.
- Libraries: `python-dotenv`, `pytest`, `ruff`, `mypy`.
- External: Python 3.10+, PyPI access during install. Docker is used only for the hook check.

## 7. Data Model and Key Entities

Not applicable. Files created or checked: `requirements.txt`, `requirements-dev.txt`, `pyproject.toml`, `.env.example`, `.gitignore`, `src/coding_agent/__init__.py`, `tests/__init__.py`, `tests/test_package.py` and the local-only `data/` folder.

## 8. Interface Contracts

| Command (PowerShell, project root) | Expected result |
|---|---|
| `python -m venv .venv` | `.venv\Scripts\python.exe` exists |
| `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` | exit 0 |
| `.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt` | exit 0 |
| `.\.venv\Scripts\python.exe -m pip install -e .` | exit 0 |
| `.\.venv\Scripts\python.exe -m pytest -q` | 1 passed, exit 0 |
| `.\.venv\Scripts\python.exe -m ruff check .` | exit 0 |
| `.\.venv\Scripts\python.exe -m ruff format --check .` | exit 0 |
| `.\.venv\Scripts\python.exe -m mypy src` | exit 0 |

## 9. Edge Cases and Error Handling

- **No tests collected**: pytest exits with code 5. `test_package.py` prevents this.
- **Existing `.env`**: setup copies `.env.example` only if `.env` does not exist, and never overwrites it.
- **Python older than 3.10**: the editable install fails on `requires-python`.
- **`data/` missing on a fresh clone**: it is git-ignored, so no code or test may assume it exists.
- **Hook failure**: `guard-python-env.py` allows the command if it crashes, so the hook is a safety net, not a guarantee.

## 10. Open Questions and Assumptions

- **Contradiction flagged**: roadmap subtask 1.1.1 lists `httpx`, `jsonschema` and `types-jsonschema` in this task. `.claude/rules/build.md` and `context/code-build.md` say a package is added and pinned only when a feature first needs it. This spec follows the rules: `jsonschema` and `types-jsonschema` arrive with roadmap task 4.1, `httpx` with task 5.1. If you prefer the roadmap, add them to requirements 2 and 3.
- **Contradiction flagged**: `guard-python-env.py` allows any command that contains the word `docker`, so a global `pytest -q -m docker` or `python x.py; docker ps` is not blocked, although `.claude/rules/build.md` forbids global Python. This spec records the gap and does not change the hook. Fixing it is your decision.
- **Assumption**: exact versions are chosen at implementation. The pins in `05-long-term-memory-agent` are a sensible starting point (inferred).
- **Assumption**: `graphify` is not added to `requirements-dev.txt` here.

## 11. Milestones

1. **M1** (1 h): venv and both requirements files installed (1.1.1).
2. **M2** (1 h): `pyproject.toml`, `__init__.py`, editable install (1.1.2).
3. **M3** (1 h): `.env.example`, `.gitignore` check, `test_package.py`, four gates green (1.1.3, 1.1.4).
4. **M4** (1 h): `data/` folder and hook check (1.1.5, 1.1.6).
