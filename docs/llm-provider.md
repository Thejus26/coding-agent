# LLM Provider Notes (Gemini OpenAI-Compatible Endpoint)

Google's pages were read on **2026-12-31**. The `ai.google.dev` addresses redirect to the same
paths under `aistudio.google.com/docs/`, so those are the sources cited. The pages were read through
a fetch tool that extracts their text, not checked word for word in a browser, and none showed a
"last updated" date. **Unverified** marks a claim that no page read that day confirms. Statements
about this client come from its code and tests; they say nothing about how Gemini behaves.

## Request

Source: <https://aistudio.google.com/docs/openai>.

- `POST {LLM_BASE_URL}/chat/completions`; a trailing `/` on the base URL is stripped. Google's base
  URL is `https://generativelanguage.googleapis.com/v1beta/openai/`.
- `Authorization: Bearer <LLM_API_KEY>`.
- Tools use the OpenAI shape: `tools: [{"type": "function", "function": {"name", "description",
  "parameters"}}]`. The client omits `tools` when the list is empty.
- "Support for the OpenAI libraries is still in beta while we extend feature support."
- Client choices: the system text is the first message (`role: system`); `Accept-Encoding: identity`,
  and a reply in any other encoding is refused so it cannot expand past the size cap; redirects are
  never followed; lone surrogates become `?`.

## Reply

- Chat Completions shape: `choices[0].message` with `content` and
  `tool_calls[].{id, function.{name, arguments}}` (**unverified** for Gemini; the page above does not
  show the reply's JSON).
- Only the first choice is read. A blank reply with no tool calls, or a tool call ID or name that is
  blank, over 128 characters, not UTF-8 encodable or (IDs) repeated, raises `APIError`.
- Argument text that is invalid, over 64 KiB, nested more than 32 levels, or holds a non-finite
  number stays a raw string for the registry to refuse.
- A reply over 5 MiB raises `APIError`.

## Tool results (history sent back)

OpenAI shape, **unverified** for Gemini: no page read states it. After a reply with tool calls, the
next request holds the assistant turn and then one result per call, in the same order:

```json
{"role": "assistant", "content": "", "tool_calls": [
  {"id": "c1", "type": "function",
   "function": {"name": "read_file", "arguments": "{\"path\": \"x.py\"}"},
   "extra_content": {"google": {"thought_signature": "..."}}},
  {"id": "c2", "type": "function", "function": {"name": "list_files", "arguments": "{}"}}
]}
{"role": "tool", "tool_call_id": "c1", "content": "print(1)"}
{"role": "tool", "tool_call_id": "c2", "content": "x.py"}
```

Arguments that stayed a raw string are sent back as that string. Whether Gemini accepts invalid
JSON there is **unverified**.

## Token usage

- OpenAI shape `usage.prompt_tokens` and `usage.completion_tokens` (**unverified** for Gemini: the
  page lists no usage fields).
- The client accepts non-negative integers only. Anything missing or invalid gives `None` on
  `LLMResponse` and never fails the call.

## Thought signatures

Source: <https://aistudio.google.com/docs/thought-signatures?generate-content=true>. The page without
the query covers a different API (Interactions).

- With Gemini 3 and 4 models, signatures must be passed back during function calling, "exactly as
  received"; a missing one on the first call of any step in the current turn fails with HTTP 400.
- With parallel calls only the first call carries one. All results follow all calls; interleaving
  call, result, call, result is also a 400.
- Earlier turns are not validated. The client still replays every signature it received.
- The field path `tool_calls[].extra_content.google.thought_signature` is confirmed by a live call,
  not by the docs (the page's OpenAI-compatibility section shows only native-API JSON). On
  2027-01-01 `tests/test_live_llm.py` received a signature there from `gemini-3.5-flash-lite`, and
  the tool-result request that sent it back was accepted.
- A signature that cannot be UTF-8 encoded is dropped, not altered.

## Model

Source: <https://aistudio.google.com/docs/models/gemini-3.5-flash-lite>.

- `Settings.model_name` defaults to `gemini-3.5-flash-lite`: 1,048,576 input and 65,536 output
  tokens, function calling supported. Free of charge on the free tier.

## Free-tier limits

- Limits are per project, not per API key, and the daily one resets at midnight Pacific time. The
  docs give no free-tier figure for this model; they point to the AI Studio dashboard.
  Source: <https://aistudio.google.com/docs/rate-limits>.
- Dashboard figures (<https://aistudio.google.com/rate-limit>, signed in), read on **2026-12-28** for
  project 05 and **not re-checked** (it needs a login): 15 requests a minute (shown "17 / 15"),
  250K tokens a minute ("201.08K / 250K"), 500 requests a day ("61 / 500"). The second number is the
  limit. The first appears to be peak usage in the dashboard's time range (**unverified**).
- 60 runs (for example 10 tasks, 2 modes, 3 repeats) fit in 500 requests a day only if a run averages
  at most 8 model calls. At the 15-call maximum they need up to 900, so the experiment would span more
  than one day. The batch runner must also pace calls to the per-minute limit. Whether the free tier
  is enough remains the user's decision.

## Privacy terms (unpaid services)

Source: <https://aistudio.google.com/docs/terms>, effective 2026-03-23.

- Submitted content and responses are used to "provide, improve, and develop Google products", and
  human reviewers may read, annotate and process API input and output.
- "Do not submit sensitive, confidential, or personal information to the Unpaid Services."
- Users must be 18 or older. API clients made available to users in the EEA, Switzerland or the UK
  may use only paid services.
- This agent sends task text, code and test output to Gemini and logs none of it. Use only throwaway
  practice tasks on the free tier.

## Errors and retries

- Google says to retry only transient errors (429, 408, 5xx) with exponential backoff and jitter, and
  not client errors such as 400, 402 or 403.
  Source: <https://aistudio.google.com/docs/troubleshooting>.
- This client retries 429 (`RateLimitError`), 5xx (`APIError`) and timeouts (`LLMTimeoutError`) up to
  `LLM_MAX_RETRIES` (default 2, max 5), waiting `Retry-After` (seconds or HTTP date) or 1, 2, 4... s,
  capped at 10 s. As the spec says, it does not retry 408 and adds no jitter. Other statuses, other
  network errors and unusable replies raise `APIError` without retry.

## Worst-case wait

Derived from the code, not measured, with the defaults (`LLM_TIMEOUT_SECONDS` 30,
`LLM_MAX_RETRIES` 2), for one model call:

- **Silent server:** about 30 s per attempt, so about 93 s in total (110 s if both retries are told
  to wait 10 s).
- **Slow server:** the timeout applies to connect, write and each read separately, not to the whole
  attempt. The body also has a 30 s wall-clock limit, counted from when the headers arrive, which a
  stalled read can overrun by one read timeout. One attempt can then take about 2 minutes and one
  call about 6 minutes.
- **Dripped headers:** no wall-clock limit, only the per-read timeout.
