# 21. Default Registry

- **Roadmap source**: `spec-roadmap.md`, Sprint 4 > Task 4.7 (subtasks 4.7.1 to 4.7.3)
- **Branch**: `feature/default-registry`
- **Estimate**: 2.5 h
- **Status**: Not started

## 1. Overview

Add `build_default_registry` in `tools/__init__.py`, the one place that decides which tools the model gets.

Business value: least privilege. A capability that is not registered cannot be asked for.

Relation to the roadmap: last task of Sprint 4, after specs 17 to 20. The runner (roadmap task 6.2) calls it.

## 2. Goals and Non-Goals

**Goals**
- Exactly four tools in loop mode.
- Exactly three in one-shot mode.
- A test that fails if a tool is added.

**Non-goals**
- The tools' behavior (specs 17 to 20).
- The system prompt per mode (roadmap task 6.1).
- Plugins or configurable tool lists.

## 3. Functional Requirements

1. `build_default_registry(workspace, sandbox, mode, limits, *, counter=None) -> ToolRegistry` registers, in order, `list_files`, `read_file`, `write_file` and `run_tests`.
2. `mode` is `loop` or `one-shot`. Any other value raises `ValueError` (inferred).
3. `limits` is a frozen dataclass `ToolLimits` with the file, observation and test-run limits (inferred).
4. In `one-shot` mode `run_tests` is not registered, and calling it raises `UnknownToolError`. The sandbox is not called.
5. Each call returns a new registry with its own run count. `counter`, when given, is the one `run_tests` updates.
6. Every schema has `additionalProperties: false` and a description.
7. `tests/test_default_registry.py` covers: the exact names in each mode; the test failing if an extra tool appears; unknown mode; `run_tests` absent in one-shot; two registries counting separately; and valid schemas.

## 4. Non-Functional Requirements

- **Least privilege**: no delete, rename, shell or install tool exists.
- **Isolation**: `tools/__init__.py` imports no `agent`, `llm` or `config`.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Loop mode**
- Given mode `loop`
- When built
- Then four tools are offered.

**US-2: One-shot mode**
- Given mode `one-shot`
- When `run_tests` is called
- Then `UnknownToolError` is raised.

**US-3: Guard against growth**
- Given someone registers a fifth tool here
- When the tests run
- Then the least-privilege test fails.

## 6. Dependencies

- Specs 17, 18, 19, 20 (the four tools).
- Libraries: standard library.
- External: none.

## 7. Data Model and Key Entities

`ToolLimits`. Files: `src/coding_agent/tools/__init__.py`, `tests/test_default_registry.py`.

## 8. Interface Contracts

```python
def build_default_registry(
    workspace: Workspace,
    sandbox: Sandbox,
    mode: Literal["loop", "one-shot"],
    limits: ToolLimits,
    *,
    counter: RunCounter | None = None,
) -> ToolRegistry: ...
```

## 9. Edge Cases and Error Handling

- **Docker missing in one-shot mode**: the tools still build. Grading needs Docker later and fails then.
- **A limit of zero**: rejected earlier by configuration.
- **Building twice for one run**: gives two counts; the runner builds once.

## 10. Open Questions and Assumptions

- **Deviation from the structure doc**: none in code yet, but `project-structure.md` section 3 shows the signature without `counter`. Update it (see spec 20).
- **Contradiction flagged**: section 3 lets `tools/__init__.py` import only the registry and tool modules, yet the signature names `Workspace` and `Sandbox`. Import them for type checking only (inferred).
- **Assumption**: `ToolLimits` and the mode strings, which match the CLI's `--mode`.
- **Open** (roadmap question 5, resolved): no shell tool.

## 11. Milestones

1. **M1** (1 h): the factory (4.7.1).
2. **M2** (0.5 h): one-shot mode (4.7.2).
3. **M3** (1 h): least-privilege test (4.7.3).
