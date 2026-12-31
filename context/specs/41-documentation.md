# 41. Documentation

- **Roadmap source**: `spec-roadmap.md`, Sprint 8 > Task 8.3 (subtasks 8.3.1 to 8.3.4)
- **Branch**: `docs/documentation`
- **Estimate**: 7.5 h
- **Status**: Not started

## 1. Overview

Write the project `README.md` and make the context documents match the code.

Business value: the notes on what failed are a deliverable, and stale documents mislead the next project.

Relation to the roadmap: third task of Sprint 8, after spec 40. Spec 42 closes the project.

## 2. Goals and Non-Goals

**Goals**
- A reader can set up and run one task.
- Failures and lessons written down.
- Documents that agree with the code and each other.

**Non-goals**
- Results (spec 40).
- Code changes, unless a document exposes a bug.
- The series README and trackers (spec 42).

## 3. Functional Requirements

1. `06-coding-agent/README.md` covers setup, run commands, the warning that task text, code and test output go to Gemini, the fake-pass limit, and a link to the results (subtask 8.3.1).
2. It lists the other known limits the specs send there: the unchecked base URL host and old workspaces piling up.
3. Its notes section holds what failed and what was learned, with "(fill in as you build)" gone (subtask 8.3.2).
4. `project-structure.md` lists every module, script and document that exists, including the `runner.py` import of `llm` (subtask 8.3.3).
5. `code-build.md` commands all exist, including `--results` and the script arguments.
6. `project-overview.md` has the current status and resolved open questions.
7. `.claude/rules/python-standards.md`, `.agents/rules/python-standards.md`, `CLAUDE.md`, `AGENTS.md` and the `code-scanner` agent agree with `coding-standards.md`, including the `task.md` exception (subtask 8.3.4).
8. No new test module. Each documented command is run, and each listed path is checked to exist.

## 4. Non-Functional Requirements

- **Clarity**: plain language.
- **Honesty**: limits and failures are stated.
- **Privacy**: no key, personal data or host path.

## 5. User Stories

**US-1: New reader**
- Given only the README
- When the steps are followed
- Then one task runs.

**US-2: Privacy**
- Given a reader about to use it
- When they read the setup
- Then they see what is sent to Gemini.

**US-3: Stale path**
- Given a listed file that does not exist
- When checked
- Then it is fixed.

## 6. Dependencies

- Specs 40 (results).
- Libraries: none.
- External: Gemini key and Docker to try the commands.

## 7. Data Model and Key Entities

Files: `README.md`, `context/project-structure.md`, `context/code-build.md`, `context/project-overview.md`, the rule files, `CLAUDE.md`, `AGENTS.md`, the `code-scanner` agent.

## 8. Interface Contracts

| Heading in `README.md` |
|---|
| Goal and what you'll learn |
| Setup and run |
| Privacy |
| Results |
| Known limits |
| Notes: what failed / what I learned |

## 9. Edge Cases and Error Handling

- **A command that costs quota**: run once, on one task.
- **`.claude/` and `.agents/` are git-ignored**: update them locally; they are not in a clone.

## 10. Open Questions and Assumptions

- **Assumption**: the notes go in the project README, which `project-overview.md` points to.
- **Assumption**: notes are gathered as you build, as `ai-interaction.md` asks, so this task only tidies them.

## 11. Milestones

1. **M1** (2 h): README (8.3.1).
2. **M2** (2 h): notes (8.3.2).
3. **M3** (2 h): context documents (8.3.3).
4. **M4** (1.5 h): rule and agent files (8.3.4).
