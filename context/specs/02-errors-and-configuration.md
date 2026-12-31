# 02. Errors and Configuration

- **Roadmap source**: `spec-roadmap.md`, Sprint 1 > Task 1.2 (subtasks 1.2.1 to 1.2.5)
- **Branch**: `feature/errors-and-configuration`
- **Estimate**: 7.5 h
- **Status**: Not started

## 1. Overview

Build `errors.py`, the exception hierarchy rooted at `CodingAgentError`, and `config.py`, the one place for limits, model name, timeouts and the settings loaded from `.env`.

Business value: the fix loop is only safe if it is bounded, and only measurable if failures are sorted correctly (an LLM or sandbox failure is an `error`, not a `failed` task).

Relation to the roadmap: second task of Sprint 1, after spec 01. Spec 03 and every later module import from these two files.

## 2. Goals and Non-Goals

**Goals**
- The full error tree from `coding-standards.md` section 5.
- Every limit named once, in `config.py`.
- `load_settings()` that validates the environment and never echoes a value.
- Tests that need no real `.env`.

**Non-goals**
- Catching errors in the loop (roadmap task 5.3) and mapping them to exit codes (task 6.4).
- Using the sandbox settings to build the `docker` command (task 3.2).
- Calling the LLM (task 5.1).
- Command-line flags such as `--mode` (task 6.4).

## 3. Functional Requirements

**Errors (subtask 1.2.1)**

1. `errors.py` defines `CodingAgentError(Exception)` and the subclasses in section 8, each with a docstring. It imports nothing from the package.
2. `MaxIterationsError(iterations: int)` stores `iterations` and has a fixed message that states the count.

**Constants and settings (subtask 1.2.2)**

3. `config.py` defines these defaults as named constants: maximum iterations `15`, test runs `5`, test timeout `60` seconds, file characters `8000`, observation characters `8000`, LLM timeout `30.0` seconds, LLM retries `2`, LLM response cap 5 MiB, sandbox image `coding-agent-sandbox`, model `gemini-3.5-flash-lite`.
4. `config.py` also names the provisional sandbox limits: memory `512m`, CPUs `1`, processes `128` (inferred: roadmap subtask 3.5.5 expects them in `config.py`).
5. `Settings` is a frozen dataclass with the fields in section 8. `llm_api_key` and `llm_base_url` use `repr=False`.

**Loading (subtask 1.2.3)**

6. `load_settings(env_file: Path = Path(".env")) -> Settings` reads the file with `dotenv_values` without expanding placeholders. It does not change `os.environ`.
7. A process environment variable overrides the file value. A blank value counts as missing.
8. A missing `LLM_API_KEY` raises `ConfigError` naming the variable. `MODEL_NAME` and `LLM_BASE_URL` fall back to their defaults (the base URL default is inferred).
9. A number that is not parsable, not finite, below its minimum or above its maximum raises `ConfigError` naming the variable and the rule, never the value.
10. An unreadable or non-UTF-8 env file raises `ConfigError` without chaining the decode error, because it can hold the file's bytes, including the key.

**Refusing unsafe values (subtask 1.2.4)**

11. `LLM_BASE_URL` must use `https`, have a host, and carry no credentials, query string, fragment, spaces or backslashes (inferred).
12. `LLM_API_KEY` must be printable ASCII (inferred).
13. `LLM_TIMEOUT_SECONDS` is at most `120` and `LLM_MAX_RETRIES` at most `5`, as in project 05 (inferred). Upper bounds for `MAX_ITERATIONS`, `MAX_TEST_RUNS` and `TEST_TIMEOUT_SECONDS` are chosen at implementation and recorded in `config.py`.
14. `SANDBOX_IMAGE` must look like an image reference. A value that starts with `-` or contains spaces or control characters is refused (inferred).

**Tests (subtask 1.2.5)**

15. `tests/test_errors.py` checks the inheritance tree, that `raise ... from exc` keeps the cause, and `MaxIterationsError.iterations`.
16. `tests/test_config.py` uses a monkeypatched environment and env files in `tmp_path` only. Cases: all defaults, `MAX_FILE_CHARS` not above `MAX_OBSERVATION_CHARS`, each override, environment beating the file, missing and blank key, each invalid number, each unsafe base URL and image name, a non-UTF-8 env file, and that no error message or `repr(settings)` contains the fake key or the bad value.

## 4. Non-Functional Requirements

- **Privacy**: no key, URL or rejected value appears in messages, `repr` or logs.
- **Boundedness**: no limit appears as an inline number anywhere else in `src/`.
- **Immutability**: `Settings` cannot be changed after loading.
- **Isolation**: tests never read the real `.env`.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Start with defaults**
- Given an env file holding only `LLM_API_KEY`
- When `load_settings()` runs
- Then the limits are `15`, `5` and `60`, and the model is `gemini-3.5-flash-lite`.

**US-2: Bad value is refused**
- Given `MAX_TEST_RUNS=abc`
- When `load_settings()` runs
- Then `ConfigError` names `MAX_TEST_RUNS` and does not contain `abc`.

**US-3: Unsafe URL is refused**
- Given an `LLM_BASE_URL` that starts with `http://`
- When `load_settings()` runs
- Then `ConfigError` is raised and the key is never sent anywhere.

## 6. Dependencies

- Specs 01 (environment, `python-dotenv`, pytest, ruff, mypy).
- Libraries: `python-dotenv`, standard library.
- External: none.

## 7. Data Model and Key Entities

- `Settings` (section 8) and the constants in requirements 3 and 4.
- The exception classes.
- Files: `src/coding_agent/errors.py`, `src/coding_agent/config.py`, `tests/test_errors.py`, `tests/test_config.py`.

## 8. Interface Contracts

```
CodingAgentError
    ToolError
        UnknownToolError
        InvalidArgumentsError
        ToolExecutionError
    LLMError
        APIError
        RateLimitError
        LLMTimeoutError
    MaxIterationsError(iterations: int)
    ConfigError
    SandboxError
    TaskError
```

```python
def load_settings(env_file: Path = Path(".env")) -> Settings: ...
```

| `Settings` field | Variable | Default |
|---|---|---|
| `llm_api_key` | `LLM_API_KEY` | required |
| `llm_base_url` | `LLM_BASE_URL` | Gemini OpenAI-compatible URL |
| `model_name` | `MODEL_NAME` | `gemini-3.5-flash-lite` |
| `max_iterations` | `MAX_ITERATIONS` | `15` |
| `max_test_runs` | `MAX_TEST_RUNS` | `5` |
| `test_timeout_seconds` | `TEST_TIMEOUT_SECONDS` | `60` |
| `sandbox_image` | `SANDBOX_IMAGE` | `coding-agent-sandbox` |
| `llm_timeout_seconds` | `LLM_TIMEOUT_SECONDS` | `30.0` |
| `llm_max_retries` | `LLM_MAX_RETRIES` | `2` |

The file and observation caps and the sandbox resource limits are constants, not environment variables (inferred). Errors raised by loading: `ConfigError` only.

## 9. Edge Cases and Error Handling

- **No env file**: values come from the process environment alone.
- **Env file saved with a byte order mark**: it still loads.
- **`%VAR%` or `${VAR}` in a value**: kept as written, not expanded.
- **Blank optional value**: the default is used.
- **`nan` or `inf` as a timeout**: refused.
- **A typo in the host name of `LLM_BASE_URL`**: not detectable here, so the key would go there. Record it in `README.md` as a known limit.

## 10. Open Questions and Assumptions

- **Contradiction flagged**: the import example in `coding-standards.md` section 2.1 shows `load_dotenv`, while `project-structure.md` section 3 and the rules file say `dotenv_values`. This spec follows `dotenv_values`, which leaves `os.environ` untouched.
- **Assumption**: copying the validation helpers from `05-long-term-memory-agent/config.py` is in line with your choice to copy and adapt project 05.
- **Open** (roadmap question 6, resolved): 5 test runs, 15 turns and 60 s are fixed defaults. Only their upper bounds are still to be chosen.
- **Open** (roadmap question 11): the memory, CPU and process limits stay provisional until subtask 3.5.5.
- **Assumption** (roadmap question 4): the provider is Google Gemini. Another OpenAI-compatible provider would change only the two defaults.

## 11. Milestones

1. **M1** (1 h): error tree and `test_errors.py` (1.2.1).
2. **M2** (1.5 h): constants and `Settings` (1.2.2).
3. **M3** (2 h): `load_settings()` (1.2.3).
4. **M4** (1.5 h): unsafe-value refusals (1.2.4).
5. **M5** (1.5 h): `test_config.py` (1.2.5).
