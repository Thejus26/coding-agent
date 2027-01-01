# Project Overview: 06. Coding agent

- **Level:** Intermediate
- **Status:** Not started
- **Part of:** Agentic AI Learning Projects (see `../../README.md`)

## Purpose
Practice iterative self-correction driven by a concrete, measurable feedback loop (test results).

## Goal
Build an agent that writes code, runs tests in a sandbox (Docker), reads the errors, and fixes the code until the tests pass.

For example: `python -m coding_agent tasks/roman-numerals`. The agent reads the task text, the starter file and the tests, writes a solution, runs the tests, sees that `IV` comes out as `IIII`, fixes the subtractive cases, runs the tests again and stops when they pass. The program then runs the tests once more itself and reports pass or fail, the number of test runs and the number of model turns. A good run ends with a pass it earned from unchanged tests, within the limits.

## What you'll learn
- Iterative self-correction with a concrete, measurable feedback loop
- Running model-written code safely in a locked-down Docker container
- Why the program, not the model, must decide whether a task passed
- How an agent can "cheat" a test, and how to block it
- Keeping test output small enough for the model while keeping the useful part
- Measuring what the fix loop adds over a single attempt

## Scope
**In scope**
- Four tools: `list_files`, `read_file`, `write_file` (whole file), `run_tests`
- Loop: generate -> run -> read errors -> fix, bounded by `MAX_ITERATIONS` model turns and `MAX_TEST_RUNS` test runs
- One task per run from the command line; a script runs the whole task set
- A fresh workspace copy of the task for every run; the original task folder is never changed
- Read-only tests: the agent can read them but cannot change them
- Sandbox isolation: no network, resource limits, a time limit per test run, read-only mounts
- A final grading run by the program after the agent stops, which alone decides pass or fail
- About 10 small Python tasks of our own (description, starter file, tests), some hard enough to need several fix rounds
- Tracking pass/fail, test runs, model turns and stop reason per run
- A comparison of one-shot (no test feedback) against the fix loop, 3 live runs per task per mode
- Caps on file size and on test output passed to the model, and graceful handling of failed calls (test failures, timeouts, Docker unavailable, LLM API errors, rate limits)

**Out of scope**
- Large repository navigation, deployment, CI integration
- Any shell, arbitrary command or code snippet tool; search-and-replace editing; deleting or renaming files
- Running model-written code outside Docker, or giving it network access
- Installing packages at the agent's request
- Languages other than Python, interactive chat, benchmark datasets
- Long-term memory, planning and multi-agent designs
- Agent frameworks (LangGraph, CrewAI, LangChain, LlamaIndex, etc.)

## Stack
- Python 3.10+, hand-written tool-calling loop in `src/coding_agent/` (no agent framework), reusing the loop from project 01
- LLM provider: Google Gemini through its OpenAI-compatible endpoint, called with `httpx`. Starting model `gemini-3.5-flash-lite`, the one project 05 used. Gemini tool calls carry a thought signature that must be sent back unchanged (see `../../04-agentic-rag/docs/llm-provider.md`)
- Sandbox: Docker, using a small Python image with a pinned `pytest`, started through the `docker` command line
- Tool argument validation with `jsonschema`
- Runtime dependencies in `requirements.txt`, dev dependencies in `requirements-dev.txt`; versions are pinned when each package is first added
- Committed task set in `tasks/`; a git-ignored `data/` folder for workspaces and run results; pytest `tmp_path` fixtures and a fake sandbox for offline tests

> **Privacy:** Gemini's free tier uses submitted content to improve Google's products. Task text, code and test output are sent to it. Use only throwaway practice tasks.

## Deliverables
- Working coding agent with sandboxed execution
- About 10 coding tasks with recorded outcomes
- One-shot vs fix-loop comparison: pass rate and test runs used, 3 live runs per task per mode
- Offline tests for the loop, the tools and the path guard, plus opt-in Docker tests that prove the sandbox blocks network access, writes and runaway code
- Saved live transcripts, including a task that needed several fixes and a hostile case (a task file containing injected instructions)
- Notes in `../README.md` on failures and lessons

## Depends on
`01-tool-calling-assistant` (tool loop); path-guard ideas from `03-personal-file-assistant`; the Gemini client from `05-long-term-memory-agent`. Feeds into `11-evaluation-harness` and `12-safe-agent-design`.

## Open questions
- **Resolved (2026-12-31):** Which task set? About 10 small tasks of our own, so difficulty is under control. Results are not comparable to public benchmarks.
- **Resolved (2026-12-31):** Which language in the sandbox? Python only, with pytest.
- **Resolved (2026-12-31):** Can the agent change the tests? No. It reads them; it can only write the task's solution files.
- **Resolved (2026-12-31):** Which LLM provider? Google Gemini (flash-lite).
- **Resolved (2026-12-31):** Which tools? List, read, whole-file write, run tests. No shell.
- **Resolved (2026-12-31):** Limits? 5 test runs and 15 model turns per task, 60 s per test run.
- **Resolved (2026-12-31):** How is success judged? One-shot against the fix loop, 3 live runs each.
- **Resolved (2026-12-31):** How is it run? One task per run; a script runs the set.
- **Resolved (2027-01-01):** Which 10 tasks? `roman-numerals`, `merge-intervals`, `lru-cache`, `semver-compare`, `csv-line-parser`, `bank-ledger`, `expression-evaluator`, `text-justify`, `business-days`, `toposort-with-cycles`. Chosen from trial results, so the set is not an unbiased sample; see `docs/task-selection.md`.
- **Open:** Do Gemini's free-tier rate limits allow the full experiment (about 60 runs)? Options: spread runs over days, fewer tasks or repeats, or a paid tier.
- **Decided:** Sandbox image is `python:3.10-slim` (pinned to a patch version in `docker/Dockerfile`). Resource limits are memory `512m`, CPU `1`, and PIDs `128` (spec 13 isolation tests show they stop hostile probes; whether every task fits is checked in spec 14).
