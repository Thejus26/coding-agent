# 22. LLM Client

- **Roadmap source**: `spec-roadmap.md`, Sprint 5 > Task 5.1 (subtasks 5.1.1 to 5.1.6)
- **Branch**: `feature/llm-client`
- **Estimate**: 9 h
- **Status**: Not started

## 1. Overview

Copy `llm.py` from `05-long-term-memory-agent`, re-check Gemini's current behavior, and add token usage. The client sends the history and tool schemas to Gemini and returns a checked reply.

Business value: the loop needs a reliable, bounded connection to the model, and the comparison needs token counts and honest rate-limit handling.

Relation to the roadmap: first task of Sprint 5, after specs 02 and 03. Spec 23 calls it.

## 2. Goals and Non-Goals

**Goals**
- A replaceable `LLMClient` protocol and a Gemini client.
- Current, sourced notes on format, usage and limits.
- Bounded time, retries and reply size.
- No key or prompt in logs or errors.

**Non-goals**
- The loop (spec 23).
- Pacing a batch of runs (roadmap task 7.3).
- Other providers, streaming or an SDK.

## 3. Functional Requirements

**Research (subtask 5.1.1)**

1. `docs/llm-provider.md` records, with sources and dates, the tool-call and result formats, the thought signature, the usage fields, and the free-tier rate limits for `gemini-3.5-flash-lite`. Anything not confirmed is marked "unverified".

**Client (subtasks 5.1.2 and 5.1.3)**

2. `llm.py` defines `LLMClient` with `send(messages, tools, system) -> LLMResponse`, and `build_llm_client(settings, http_client=None, sleep=time.sleep)`. `FakeLLM` satisfies the protocol under mypy.
3. It posts to `{LLM_BASE_URL}/chat/completions` with the system prompt first, omits `tools` when the list is empty, and never follows redirects.
4. A reply becomes `LLMResponse`. A malformed or empty reply, or duplicate tool-call IDs, raise `APIError`.
5. Arguments that are not a safe JSON object stay a raw string for the registry to refuse.
6. A tool call's thought signature is kept and sent back unchanged in every later request.
7. `httpx` is added to `requirements.txt`, pinned.

**Usage (subtask 5.1.4)**

8. Prompt and completion token counts are read from the reply when present. A missing or invalid value gives `None` and never fails the call.

**Bounds and errors (subtask 5.1.5)**

9. Each attempt has a `30` second timeout, at most `2` retries and a reply cap of 5 MiB.
10. HTTP 429 raises `RateLimitError` and is retried. A timeout raises `LLMTimeoutError` and is retried. HTTP 5xx is retried and raises `APIError`. HTTP 401 and 403 raise `APIError` without retry. So do other statuses and network errors.
11. A numeric `Retry-After` is honored up to 10 seconds, as in project 05.
12. Error messages hold no key, URL, header or reply body, and no `httpx` exception is chained to them.

**Logging and tests (subtask 5.1.6)**

13. `quiet_http_client_loggers()` keeps `httpx` and `httpcore` at `WARNING`. The CLI calls it.
14. `tests/test_llm.py`, using `httpx.MockTransport` and a fake sleep, covers: text reply; tool reply; several calls; two turns with a thought signature; usage present, absent and invalid; each status; timeout; retry exhaustion; oversized and malformed bodies; and no key or prompt in `caplog`.

## 4. Non-Functional Requirements

- **Boundedness**: time, retries and size are capped.
- **Privacy**: task text, code and test output go to Gemini. Nothing of them is logged.
- **Isolation**: `llm.py` imports no `agent` or `tools` module.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Ask for a tool**
- Given a reply with a tool call
- When parsed
- Then the request holds its ID, name, arguments and signature.

**US-2: Rate limited**
- Given HTTP 429 every time
- When sent
- Then it retries twice and raises `RateLimitError`.

**US-3: No usage data**
- Given a reply without usage
- When parsed
- Then the counts are `None`.

## 6. Dependencies

- Specs 02 (`Settings`, LLM errors), 03 (models, `FakeLLM`).
- Libraries: `httpx`.
- External: none for tests. A Gemini key is needed only for live use.

## 7. Data Model and Key Entities

Files: `src/coding_agent/llm.py`, `tests/test_llm.py`, `docs/llm-provider.md`.

## 8. Interface Contracts

```python
class LLMClient(Protocol):
    def send(
        self, messages: Sequence[Message], tools: Sequence[ToolSchema], system: str
    ) -> LLMResponse: ...
```

Errors: `APIError`, `RateLimitError`, `LLMTimeoutError`.

## 9. Edge Cases and Error Handling

- **Daily quota used up**: retries cannot help. `RateLimitError` ends the run, recorded as `error`.
- **A per-minute limit longer than 10 seconds**: the retries may run out. The batch runner must pace requests.
- **A slow server**: the real worst case is well above 30 seconds, because the timeout applies per phase.
- **Arguments above the client's byte limit**: kept as a string and refused. An 8000-character file fits.
- **Lone surrogates in the history**: replaced by `?` so the request can still be sent.

## 10. Open Questions and Assumptions

- **Open** (roadmap question 10): whether the free tier allows about 60 runs. Requirement 1 finds the limits.
- **Open**: whether to raise the 10 second retry cap once the limits are known.
- **Assumption**: usage field names follow the OpenAI format; confirm in requirement 1.
- **Assumption** (roadmap question 4, resolved): Gemini `gemini-3.5-flash-lite`. Another model changes only `MODEL_NAME`.
- **Assumption**: copied behavior from project 05 matches what `coding-standards.md` asks.

## 11. Milestones

1. **M1** (2 h): research notes (5.1.1).
2. **M2** (2 h): copy and adapt (5.1.2).
3. **M3** (1 h): thought signature (5.1.3).
4. **M4** (1.5 h): token usage (5.1.4).
5. **M5** (1.5 h): bounds and errors (5.1.5).
6. **M6** (1 h): logging checks (5.1.6).
