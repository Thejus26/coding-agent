# 16. Text Cleaning and Log Sanitization

- **Roadmap source**: `spec-roadmap.md`, Sprint 4 > Task 4.2 (subtasks 4.2.1 to 4.2.3)
- **Branch**: `feature/text-cleaning-and-log-sanitization`
- **Estimate**: 3.5 h
- **Status**: Not started

## 1. Overview

Build two small helpers: `tools/_text.py`, which cleans and caps text going to the model, and `logtext.py`, which makes untrusted text safe for one log line.

Business value: the model needs code with its indentation intact, and test errors sit at both ends of long output. Project 05's helper would destroy both.

Relation to the roadmap: second task of Sprint 4, after spec 01. Specs 17 to 20 use it.

## 2. Goals and Non-Goals

**Goals**
- Remove control and invisible characters but keep code layout.
- Cap length from the head alone, or from head and tail.
- One-line, bounded log text.

**Non-goals**
- Truncating observations in the loop (roadmap task 5.4).
- Capping captured container output (spec 11).
- Redacting secrets inside file contents. Contents are never logged.

## 3. Functional Requirements

1. `clean_text(text: str) -> str` removes characters of Unicode categories `Cc`, `Cf`, `Cs` and `Co`, except `\n` and `\t`.
2. It does not collapse or strip whitespace. `\r\n` therefore becomes `\n`.
3. `truncate_head(text: str, max_chars: int) -> str` keeps the start and appends `... [truncated, N more characters]`.
4. `truncate_middle(text: str, max_chars: int) -> str` keeps the head and the tail and puts `... [truncated, N characters] ...` on its own line between them. The split is about half each (inferred).
5. Both results, marker included, are never longer than `max_chars`. Text already within the limit is returned unchanged.
6. A `max_chars` too small for the marker raises `ValueError`.
7. `_text.py` imports only the standard library.
8. `logtext.py` is copied from project 05: `safe_log_text(text: str) -> str` returns one line of at most `200` characters with no control or invisible characters.
9. `tests/test_text.py` and `tests/test_logtext.py` cover: normal, empty, control-character, zero-width, bidirectional-override and over-length input; indented code unchanged; lengths under, at and over the limit; both ends kept; the marker count correct; and a name with a newline logging as one line.

## 4. Non-Functional Requirements

- **Safety**: invisible characters cannot hide instructions in tool output.
- **Boundedness**: every output has a stated maximum.
- **Isolation**: neither module imports other package modules.
- **Typing**: `mypy --strict` passes.

## 5. User Stories

**US-1: Code survives**
- Given indented Python source
- When cleaned
- Then it is unchanged.

**US-2: Long test output**
- Given output far over the limit
- When truncated in the middle
- Then the first and last lines are both present.

**US-3: Hostile name**
- Given a file name with a newline
- When logged
- Then it stays on one line.

## 6. Dependencies

- Specs 01 (environment).
- Libraries: standard library.
- External: none.

## 7. Data Model and Key Entities

Files: `src/coding_agent/tools/_text.py`, `logtext.py`, `tests/test_text.py`, `tests/test_logtext.py`. Constant: `MAX_LOG_CHARS = 200`.

## 8. Interface Contracts

```python
def clean_text(text: str) -> str: ...
def truncate_head(text: str, max_chars: int) -> str: ...
def truncate_middle(text: str, max_chars: int) -> str: ...
def safe_log_text(text: str) -> str: ...
```

## 9. Edge Cases and Error Handling

- **Emoji joined with zero-width joiners**: the joiners are removed. Acceptable for practice tasks.
- **A lone surrogate**: removed.
- **A code file that holds a real control character in a string**: the model sees it without that character, and rewriting the file would drop it. Practice tasks have none.
- **The marker text already present in the input**: kept; it is only data.
- **Invisible characters outside `Cc`, `Cf`, `Cs` and `Co`** (for example variation selectors such as U+E0100, or the Hangul filler U+3164): kept by both `clean_text` and `safe_log_text`, so they can carry hidden text. Accepted limit for practice tasks; "invisible characters" in this spec means the four listed categories.

## 10. Open Questions and Assumptions

- **Contradiction flagged**: project 05's `clean_text` collapses all whitespace and cuts only the end. Roadmap 4.2.1 and standards section 4.3 need layout and both ends, so it is rewritten, not copied.
- **Assumption**: three functions instead of one, and the middle marker text.
- No roadmap open question is touched.

## 11. Milestones

1. **M1** (1.5 h): `_text.py` (4.2.1).
2. **M2** (0.5 h): `logtext.py` (4.2.2).
3. **M3** (1.5 h): tests (4.2.3).
