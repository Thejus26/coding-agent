# Python Environment & Verification Plan (`.venv`)

- **Document**: `context/code-build.md`
- **Component**: Environment, Dependencies, Testing Harness & Quality Gates
- **Target Stack**: Python 3.10+, `.venv` virtual environment, pytest, ruff, mypy, Docker
- **Status**: Planned build specification. The project has not started, so file contents below are the intended setup.
- **Enforced by**: `.claude/rules/build.md` and the `guard-python-env.py` hook (mirrored in `.agents/`)

---

## 1. Overview & Philosophy

This project has no compile step. "Building" means creating a clean, reproducible Python environment, building the sandbox image, and running the quality gates.

1. **Project-local environment**: every host Python command runs through `.venv`. Nothing is installed globally.
2. **Pinned dependencies**: `requirements.txt` (runtime) and `requirements-dev.txt` (test and lint tools) pin exact versions. Add a package only when the current feature needs it.
3. **Offline, deterministic tests**: the default suite uses a fake LLM, a fake sandbox and temporary folders (pytest `tmp_path`). It needs no API key, no Docker and no network.
4. **Safe by construction**: model-written code only ever runs in the container; runs work on a copy of the task in `data/`.
5. **Secrets stay out of the repo**: keys live in `.env`; only `.env.example` is committed.
6. **Live runs are opt-in**: the real LLM is only used by `python -m coding_agent`, `scripts/run_all.py` and tests marked `live`.

```mermaid
flowchart TD
    Sys["System Python 3.10+<br/>(used once)"] -->|python -m venv .venv| Venv[".venv/"]
    Req["requirements.txt<br/>requirements-dev.txt"] -->|pip install -r| Venv
    Venv --> Tests["pytest -q<br/>(fakes + tmp_path, offline)"]
    Venv --> Lint["ruff check . / ruff format --check ."]
    Venv --> Types["mypy src"]
    Venv --> Run["python -m coding_agent tasks/NAME<br/>(real LLM, needs .env)"]
    Env[".env<br/>(API key, settings, git-ignored)"] --> Run
    Dockerfile["docker/Dockerfile"] -->|docker build| Image["sandbox image"]
    Image --> Run
    Image --> DockerTests["pytest -q -m docker<br/>(isolation tests)"]
    Tasks["tasks/"] -->|copied per run| Data["data/workspaces/"]
    Data --> Run
```

---

## 2. One-Time Setup (PowerShell, from the project root)

Docker Desktop must be installed and running.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip install -e .     # makes `python -m coding_agent` work from src/
docker build -t coding-agent-sandbox docker/       # needs network once
Copy-Item .env.example .env   # then put your real API key in .env
New-Item -ItemType Directory -Force data           # workspaces and run results
```

| File | Contents |
|---|---|
| `requirements.txt` | `httpx`, `jsonschema`, `python-dotenv` (pin exact versions when each package is first added) |
| `requirements-dev.txt` | `pytest`, `ruff`, `mypy`, `types-jsonschema` |
| `docker/Dockerfile` | Python slim image with a pinned `pytest` and a non-root user |
| `.env.example` | `LLM_API_KEY=your-key-here`, `LLM_BASE_URL`, `MODEL_NAME`; commented optional `MAX_ITERATIONS`, `MAX_TEST_RUNS`, `TEST_TIMEOUT_SECONDS`, `SANDBOX_IMAGE`, `LLM_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES` |
| `.gitignore` | `.venv/`, `.env`, `.env.*` (`!.env.example`), `data/`, `build/`, `dist/`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, `.ruff_cache/`, `.mypy_cache/`, `graphify-out/`, `*.egg-info/`, `.agents/`, `.claude/` |

Offline tests need no key, no Docker and no data folder: they build their own in `tmp_path`.

---

## 3. Daily Commands

| Action | Command |
|---|---|
| **Run tests** | `.\.venv\Scripts\python.exe -m pytest -q` |
| **Run one test** | `.\.venv\Scripts\python.exe -m pytest -q tests\test_<module>.py -k <keyword>` |
| **Lint** | `.\.venv\Scripts\python.exe -m ruff check .` |
| **Auto-fix lint** | `.\.venv\Scripts\python.exe -m ruff check . --fix` |
| **Format** | `.\.venv\Scripts\python.exe -m ruff format .` |
| **Format check** | `.\.venv\Scripts\python.exe -m ruff format --check .` |
| **Type check** | `.\.venv\Scripts\python.exe -m mypy src` |
| **Build the sandbox image** | `docker build -t coding-agent-sandbox docker/` |
| **Solve one task** | `.\.venv\Scripts\python.exe -m coding_agent tasks\<name>` (`--mode loop` default or `--mode one-shot`; `-v` INFO, `-vv` DEBUG; `--results PATH` default `data/results/runs.jsonl`) |
| **Run the whole task set** | `.\.venv\Scripts\python.exe scripts\run_all.py` (both modes, 3 runs each) |
| **Sandbox isolation tests** (opt-in, needs Docker) | `.\.venv\Scripts\python.exe -m pytest -q -m docker` |
| **Live smoke test** (opt-in) | `.\.venv\Scripts\python.exe -m pytest -q -m live` |
| **Add a dependency** | install it with `.\.venv\Scripts\python.exe -m pip install <pkg>`, then pin it in the right requirements file |

Never call the global `python`, `pip`, `pytest`, `ruff`, or `mypy`. The hook denies it.

CLI exit codes: `0` task passed, `1` LLM error, `2` usage error, `3` config error, `4` task not passed (limits reached or the agent gave up), `5` sandbox error, `6` invalid task folder, `130` interrupted (`Ctrl+C`).

---

## 4. Quality Gates

A feature is ready to commit only when all four pass:

1. **Tests**: `pytest -q` is green. New logic has tests for the happy path and the failure paths listed in [`coding-standards.md`](coding-standards.md) section 9. Changes to `workspace.py` or `sandbox.py` need hostile-input tests.
2. **Lint**: `ruff check .` reports nothing.
3. **Format**: `ruff format --check .` reports nothing.
4. **Types**: `mypy src` reports nothing.

Further checks done by hand, before a feature that touches the loop, the tools, the sandbox or the workspace is called done:

- **Docker tests**: `pytest -q -m docker` is green after any sandbox change.
- **Scenario review**: run the scenarios in `docs/scenarios.md` live (opt-in), read the transcript and the diff of the solution files, and save transcripts in `docs/transcripts/`.
- **Notes**: add what failed and what you learned to `README.md` (a project deliverable).

The `pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=64"]
build-backend = "setuptools.build_meta"

[project]
name = "coding-agent"
version = "0.1.0"
requires-python = ">=3.10"

[tool.setuptools.packages.find]
where = ["src"]

[tool.ruff]
line-length = 100
target-version = "py310"
# Hooks are stdlib-only guard tooling; task starter code may be deliberately wrong.
extend-exclude = [".claude", ".agents", "tasks", "data"]

[tool.ruff.format]
# ruff also formats Python code blocks inside Markdown; keep the spec docs as written.
exclude = ["*.md"]

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP", "S", "T20"]   # T20 flags print(); S flags eval/exec/shell=True

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["S101", "S105", "S106"]       # assert, and fake keys in tests
"src/coding_agent/cli.py" = ["T201"]        # only cli.py may print
"scripts/**" = ["T201"]                     # helper scripts may print

[tool.mypy]
python_version = "3.10"
strict = true

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["src"]
addopts = "-m 'not live and not docker' --strict-markers"
markers = [
    "live: marks tests that call a real LLM or network (deselected by default)",
    "docker: marks tests that need a running Docker daemon (deselected by default)",
]
```

Starting the `docker` command from Python uses `subprocess` with an argument list, which ruff's `S603`/`S607` rules may flag. Ignore them for `sandbox.py` only, with a comment saying why.

---

## 5. Continuous Integration (optional, later)

CI is out of scope for this project. If added later, use GitHub Actions with a manual `workflow_dispatch` trigger, run the four gates, and never put real API keys in it.

---

## 6. Docker

Docker is part of the product here, not just the build: it is the sandbox where model-written code runs. This is where Docker first appears in the series. The agent itself runs on the host in `.venv`; only the tests (and the code they import) run in the container. The exact container settings are in [`coding-standards.md`](coding-standards.md) section 4.
