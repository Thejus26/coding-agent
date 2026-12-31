# 15. Tool Registry

- **Roadmap source**: `spec-roadmap.md`, Sprint 4 > Task 4.1 (subtasks 4.1.1 to 4.1.4)
- **Branch**: `feature/tool-registry`
- **Estimate**: 4 h
- **Status**: Not started

## 1. Overview

Copy `tools/registry.py` from `05-long-term-memory-agent` and adapt it: it stores each tool's schema and function, checks the model's arguments, and turns tool failures into `ToolError`.

Business value: model-supplied arguments are untrusted. One checked doorway keeps them that way for every tool.

Relation to the roadmap: first task of Sprint 4, after specs 02 and 03. Specs 17 to 21 register tools in it, and the loop (roadmap task 5.2) calls `execute`.

## 2. Goals and Non-Goals

**Goals**
- Register tools by name and reject duplicates.
- Validate arguments before a tool runs.
- Report tool failures as `ToolError`, and let every other project error through.

**Non-goals**
- The tools themselves (specs 17 to 20).
- Catching `ToolError` in the loop (roadmap task 5.3).
- Log-safe text (spec 16).

## 3. Functional Requirements

1. `ToolFunction` is a frozen dataclass of a `ToolSchema` and a handler returning `str`. The per-turn reset of project 05 is removed.
2. `ToolRegistry.register` raises `ValueError` for a duplicate name, an invalid JSON schema, a schema without `additionalProperties: false`, or a reference outside the schema.
3. `schemas()` returns the schemas in registration order.
4. `execute(name, arguments)` validates with `jsonschema.Draft202012Validator`.
5. It raises `UnknownToolError` for an unknown name, with the name sanitized, and `InvalidArgumentsError` for arguments that are not a JSON object, fail the schema or cannot be validated.
6. Validation messages never quote a rejected value or a key the model made up.
7. A `ToolError` from a handler passes through unchanged.
8. Any other `CodingAgentError`, such as `SandboxError`, also passes through unchanged. It must not become a tool error.
9. Any other exception, or a result that is not a string, raises `ToolExecutionError` with fixed wording and the cause chained.
10. `jsonschema` is added to `requirements.txt` and `types-jsonschema` to `requirements-dev.txt`, both pinned.
11. `tests/test_registry.py` covers: duplicate name; each refused schema; unknown tool; missing, wrong-type and extra fields; non-object and unparsable arguments; a handler that raises `ToolError`, `SandboxError` and `KeyError`; a non-string result; and that no message holds a rejected value.

## 4. Non-Functional Requirements

- **Safety**: no handler runs on unvalidated arguments.
- **Privacy**: messages shown to the model hold no argument values or host paths.
- **Isolation**: the registry imports no tool module, `agent` or `llm`.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Valid call**
- Given a registered tool
- When called with arguments that fit its schema
- Then its result is returned.

**US-2: Bad arguments**
- Given a missing required field
- When called
- Then `InvalidArgumentsError` names the field and the tool does not run.

**US-3: Docker failure**
- Given a tool whose handler raises `SandboxError`
- When called
- Then `SandboxError` reaches the caller.

## 6. Dependencies

- Specs 02 (errors), 03 (`ToolSchema`).
- Libraries: `jsonschema`.
- External: none.

## 7. Data Model and Key Entities

`ToolFunction`, `ToolRegistry`. Files: `src/coding_agent/tools/__init__.py`, `tools/registry.py`, `tests/test_registry.py`.

## 8. Interface Contracts

```python
def register(self, tool: ToolFunction) -> None: ...
def schemas(self) -> list[ToolSchema]: ...
def execute(self, name: str, arguments: dict[str, Any] | str) -> str: ...
```

Errors: `UnknownToolError`, `InvalidArgumentsError`, `ToolExecutionError`, plus any other `CodingAgentError` passed through.

## 9. Edge Cases and Error Handling

- **Very deeply nested arguments**: reported as invalid, not a crash.
- **Arguments that were not valid JSON**: they arrive as a string and are refused.
- **A tool name holding control characters**: sanitized before it appears anywhere.
- **The caller edits a returned schema**: validation is unaffected.
- **`KeyboardInterrupt`**: not caught.

## 10. Open Questions and Assumptions

- **Contradiction flagged**: project 05's registry catches every `Exception` from a handler. Copied as is, it would turn `SandboxError` into a message for the model, against `coding-standards.md` section 5. Requirement 8 changes it.
- **Contradiction flagged**: `project-structure.md` section 3 does not let the registry import `logtext`, but project 05's does. This spec allows it, since `logtext` uses only the standard library (inferred). Update the table.
- **Open** (roadmap questions 12 and 13, resolved): copy from project 05; use `jsonschema`.

## 11. Milestones

1. **M1** (1 h): copy and remove memory parts (4.1.1).
2. **M2** (1 h): validation (4.1.2).
3. **M3** (1 h): error mapping (4.1.3).
4. **M4** (1 h): tests (4.1.4).
