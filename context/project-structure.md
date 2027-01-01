# Project Structure & Repository Layout: Coding Agent

- **Document**: `context/project-structure.md`
- **Component**: Architecture, Repository Layout & Module Organization
- **Reference Documents**: [`project-overview.md`](project-overview.md), [`coding-standards.md`](coding-standards.md), [`code-build.md`](code-build.md), [`ai-interaction.md`](ai-interaction.md)
- **Target Architecture**: Small Python 3.10+ package with a hand-written tool-calling loop (no framework), reusing the core loop from project 01, plus a Docker sandbox and a guarded workspace
- **Status**: Proposed layout. No code exists yet. Module names are provisional. Update this file whenever a module is added, moved, or removed.

---

## 1. Overview & Architectural Principles

The CLI names a task folder. The runner loads the task, copies it to a fresh workspace and starts the agent. The agent reads and writes files and asks for test runs until it answers or hits a limit. The runner then grades the workspace itself and records the result. Running code happens in one module (`sandbox.py`) and touching files happens in one module (`workspace.py`).

The package is named `coding_agent`.

Principles:
1. **One job per module**: the loop, the LLM client, the tools, the workspace, the sandbox, the runner and the CLI do not mix.
2. **Dependencies point one way**: `cli -> runner -> agent -> llm / tools -> workspace / sandbox -> config / errors`. Lower layers never import higher ones.
3. **Two gates**: only `workspace.py` resolves file paths, only `sandbox.py` starts processes.
4. **Least privilege**: the tools are `list_files`, `read_file`, `write_file`, `run_tests`. No other capability exists, so the model cannot ask for one.
5. **External services are replaceable**: the loop talks to small protocols, so tests can pass in scripted fakes.
6. **External content is untrusted**: cleaned and capped inside the tool, kept in the tool-result role, never changes the agent's rules.

```
                cli.py
                  |
              runner.py ----- task.py
                  |
              agent.py
             /        \
        llm.py       tools/
                    /      \
          workspace.py    sandbox.py
        config.py   errors.py   models.py
```

---

## 2. Repository Layout

Everything below `context/` is planned unless it already exists.

```
06-coding-agent/
├── .claude/                  # Claude Code config: settings, hooks, rules, skills, agents (git-ignored)
├── .agents/                  # Same configuration for the other agent runtime (git-ignored)
├── context/                  # Project documentation (this folder)
│   ├── project-overview.md
│   ├── project-structure.md
│   ├── coding-standards.md
│   ├── code-build.md
│   ├── ai-interaction.md
│   ├── current-feature.md    # the feature being built (managed by /feature)
│   ├── feature-history.md    # archive of completed features
│   ├── research/             # (planned) research prompts for /research
│   └── specs/                # (planned) spec-roadmap.md (task list) + feature specs
├── docker/
│   └── Dockerfile            # sandbox image
├── docs/                     # write-ups and saved live runs
│   ├── sandbox.md            # Docker behaviour the sandbox relies on
│   ├── llm-provider.md       # (planned)
│   ├── scenarios.md          # (planned)
│   ├── results.md            # (planned) one-shot vs fix-loop comparison
│   └── transcripts/          # saved live runs and review notes
├── tasks/                    # (planned) the practice tasks, committed
├── scripts/                  # run_all.py, run_live.py (may print)
├── data/                     # workspaces and run results (git-ignored)
├── src/                      # (planned)
│   └── coding_agent/
│       ├── __init__.py
│       ├── __main__.py       # `python -m coding_agent` -> cli.main()
│       ├── cli.py            # entry point; the only library module that prints
│       ├── runner.py         # one run: workspace, agent, grading, result record
│       ├── task.py           # load and check a task folder
│       ├── agent.py          # SYSTEM_PROMPT + Agent tool-calling loop
│       ├── llm.py            # LLMClient protocol, Gemini client, build_llm_client
│       ├── workspace.py      # task copy and path guard
│       ├── sandbox.py        # Sandbox protocol, DockerSandbox, TestResult parsing
│       ├── logtext.py        # log-safe text sanitization
│       ├── config.py         # env loading, Settings, limits
│       ├── errors.py         # CodingAgentError hierarchy
│       ├── models.py         # Message, ToolRequest, ToolResult, ToolSchema, LLMResponse, TestResult
│       └── tools/
│           ├── __init__.py   # build_default_registry(...) -> ToolRegistry
│           ├── registry.py   # ToolRegistry, ToolFunction, jsonschema validation
│           ├── _text.py      # clean_text and head-and-tail truncation
│           ├── list_files.py
│           ├── read_file.py
│           ├── write_file.py
│           └── run_tests.py  # also counts test runs
├── tests/                    # (planned)
│   ├── __init__.py
│   ├── conftest.py           # tmp_path sample tasks
│   ├── fakes.py              # FakeLLM, FakeSandbox, response builders, assert_history_valid
│   └── test_<module>.py      # one per source module, plus test_live_llm.py and test_docker_sandbox.py
├── README.md                 # goal and lessons learned
├── pyproject.toml            # (planned)
├── requirements.txt          # (planned) pinned runtime dependencies
├── requirements-dev.txt      # (planned) pinned pytest, ruff, mypy, stubs
├── .env.example              # (planned)
├── .env                      # real key (git-ignored)
└── .gitignore
```

Add a module only when a feature needs it.

---

## 3. Module Responsibilities

| Module | Responsibility | May import | Must not import |
|---|---|---|---|
| `cli.py` | Parse arguments (task folder, `--mode`, `-v`), configure logging on `stderr`, wire settings, LLM and sandbox, print the outcome, map errors to exit codes | `runner`, `llm`, `sandbox`, `config`, `errors` | individual tool modules |
| `runner.py` | Load the task, create the workspace, build the registry for the mode, run the agent, grade, append the result record | `task`, `workspace`, `agent`, `tools`, `sandbox`, `models`, `errors`, `llm` (`LLMClient`), `logtext` | `cli` |
| `task.py` | Load and validate a task folder | `models`, `errors` | `agent`, `tools`, `sandbox` |
| `agent.py` | Keep immutable message `history`, expose `SYSTEM_PROMPT`, call the LLM, dispatch tool requests in order, enforce `max_iterations`, truncate observations, log | `llm` (`LLMClient`), `logtext`, `models`, `tools.registry`, `errors` | `cli`, `runner`, `config`, individual tool modules |
| `llm.py` | `LLMClient` protocol, Gemini client, `build_llm_client`: requests, timeout, response size cap, bounded retries, secret-safe error mapping | `httpx`, `models`, `config`, `errors` | `agent`, `tools` |
| `workspace.py` | Copy the task, resolve and check paths, list, read and write | stdlib, `errors` | `agent`, `llm`, `tools`, `sandbox` |
| `sandbox.py` | `Sandbox` protocol and `DockerSandbox`: build the `docker run` arguments, enforce the timeout, kill and remove the container, parse counts | stdlib, `models`, `errors` | `agent`, `llm`, `tools` |
| `tools/registry.py` | Store schemas and handlers, look up by name, validate arguments, convert failures to `ToolError` subclasses | `jsonschema`, `models`, `errors`, `logtext` | `agent`, `llm`, individual tool modules |
| `tools/__init__.py` | `build_default_registry(workspace, sandbox, mode, limits, *, counter=None)` | `tools.registry`, the tool modules | `agent`, `llm` |
| `tools/list_files.py`, `read_file.py`, `write_file.py` | One tool each, with its JSON schema | `workspace`, `tools._text`, `models`, `errors` | `agent`, `llm`, `sandbox` |
| `tools/run_tests.py` | Count runs, refuse past the limit, run the sandbox, format the output | `sandbox`, `tools._text`, `models`, `errors` | `agent`, `llm` |
| `tools/_text.py` | Drop control and invisible characters, cap length keeping head and tail | stdlib | everything else in the package |
| `logtext.py` | `safe_log_text` | stdlib | `agent`, `llm`, `tools`, `cli` |
| `models.py` | Shared data types | stdlib | everything else in the package |
| `config.py` | Load `.env` via `dotenv_values`, immutable `Settings` (API key with `repr=False`), limits, LLM timeout `30.0` s, retries `2` | stdlib, `python-dotenv`, `errors` | everything else in the package |
| `errors.py` | `ToolError` (`UnknownToolError`, `InvalidArgumentsError`, `ToolExecutionError`), `LLMError` (`APIError`, `RateLimitError`, `LLMTimeoutError`), `MaxIterationsError`, `ConfigError`, `SandboxError`, `TaskError` | nothing | everything else in the package |

---

## 4. Data Flow

```mermaid
sequenceDiagram
    participant U as User
    participant R as runner
    participant A as agent
    participant L as LLM
    participant T as tools
    participant S as sandbox
    U->>R: run tasks/NAME
    R->>R: copy task to data/workspaces
    R->>A: task text
    loop until final answer or MAX_ITERATIONS
        A->>L: history + tool schemas
        L-->>A: tool requests or answer
        A->>T: validated call
        T->>S: run_tests (up to MAX_TEST_RUNS)
        S-->>T: counts and output
        T-->>A: observation (errors and failures included)
    end
    R->>S: final grading run
    S-->>R: result
    R-->>U: passed or failed, test runs, turns
```

---

## 5. File Naming & Placement Rules

- Modules, packages and test files: `snake_case.py`. Classes: `PascalCase`. Functions and variables: `snake_case`. Constants: `UPPER_SNAKE_CASE`. Task folders: `kebab-case`.
- Tests mirror source: `src/coding_agent/<path>/<module>.py` is tested by `tests/test_<module>.py`.
- Each tool lives in its own file under `tools/` and exposes its JSON schema next to its function.
- Model names, limits and timeouts live in `config.py`, never inline. Secrets come from `.env`.
- Tests build their data with `tmp_path`. They never touch `data/`.
- New feature specs go in `context/specs/<feature-name>.md`. Research output goes in `docs/` or `context/specs/`.
- Scenarios live in `docs/scenarios.md`; saved runs go in `docs/transcripts/<scenario-slug>.md`; the pre-live safety review lives in `docs/safety-review.md`; `scripts/run_live.py` runs one scenario live.
- Never commit `.env`, `.venv/`, `data/` contents, caches, or `graphify-out/`.

---

## 6. Updating This Document

When a feature adds, moves or removes a module, update sections 2 and 3 in the same commit, and mark it in `context/current-feature.md`.

Open decisions from `project-overview.md` that will change this repository once settled:
- **Task set**: affects `tasks/` and `docs/results.md`.
- **Rate limits**: affects `scripts/run_all.py` (pacing, resume) and `llm.py` retries.
- **Sandbox image and limits**: image decided (`python:3.10-slim`); limits (`512m` memory, `1` CPU, `128` PIDs) kept after the spec 13 isolation tests; task fit is checked in spec 14. Affects `docker/Dockerfile`, `sandbox.py` and `config.py`.
