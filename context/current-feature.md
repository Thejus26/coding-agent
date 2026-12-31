# Current Feature: path-guard-and-file-operations

## Status

In Progress

## Goals

Spec: `context/specs/06-path-guard-and-file-operations.md` (Sprint 2, Task 2.3, estimate 8.5 h). Finish `workspace.py` as the only gate between a model-supplied string and a file.

### Deliverables

1. `src/coding_agent/workspace.py`: one private path check, used by every operation that takes a path, plus `list_files`, `read_text` and `write_text`.
2. `tests/test_workspace.py`: extend with the scenarios below.

### Key signatures

Existing:

```python
@dataclass(frozen=True)
class Workspace:
    root: Path              # already resolved
    run_id: str
    files: frozenset[str]   # POSIX relative paths copied at creation

def create_workspace(source: Path, files: Sequence[str], workspaces_root: Path,
                     *, run_id: str | None = None) -> Workspace
def _is_link(path: Path) -> bool   # symlink or reparse point; raises TaskError
_RESERVED_NAMES: frozenset[str]    # lacks CONIN$, CONOUT$ and superscript-digit forms
```

New methods on `Workspace`:

```python
def list_files(self) -> list[tuple[str, int]]: ...
def read_text(self, path: str, *, max_chars: int) -> str: ...
def write_text(self, path: str, content: str, *, max_chars: int) -> int: ...
```

### Path check, in this order

1. Refuse: empty or blank; NUL or other control character; leading `/` or absolute; drive letter; UNC; any backslash; `.` or `..` part; any `:`.
2. Refuse a part that is a Windows reserved name (`CON`, `CONIN$`, `CONOUT$`, `PRN`, `AUX`, `NUL`, `COM0`-`COM9`, `LPT0`-`LPT9`, superscript-digit forms), with or without extension, or that ends in a dot or space.
3. Join to root, resolve, require `is_relative_to(resolved_root)`. No string-prefix comparison.
4. Refuse any symlink or junction on the way (reparse-point attribute; Python 3.10 has no `Path.is_junction`).
5. Require an exact, character-for-character match with a known file (stops case changes and 8.3 names).

Check the raw string for `.` parts (`split("/")`): `PurePosixPath` silently drops them.

### Operations

- `list_files`: known files except `task.json`, with size in bytes, sorted, `/` separators.
- `read_text`: `task.md`, `solution/` or `tests/` files only; `task.json` refused. Longer than `max_chars`: cut, end with a truncation marker, total never above `max_chars` (also when `max_chars` is shorter than the marker).
- `write_text`: replace the whole content of a `solution/` file that was in the starter; return characters written. Refuse tests, `task.md`, `task.json`, new files, content over `max_chars`, content not encodable as UTF-8. A refused write changes nothing. Empty content is allowed.
- No newline translation on read or write.

### Errors

All `ToolExecutionError`, which the tool layer (later specs) returns to the model as `Error: ...`. Messages show at most the relative path.

| Case | Message |
|---|---|
| Unsafe path (check steps 1-4) | `path is not allowed` |
| Read of unknown, unreadable-by-policy (`task.json`) or missing file | `file not found` |
| NUL or non-UTF-8 file | `not a text file` |
| Write to anything but a known solution file | `only existing solution files can be written` |
| Content over `max_chars` | `content is too large` |
| Content not encodable as UTF-8, or `OSError` | fixed wording (`OSError` chained with `from exc`) |

### Test scenarios

- One parametrized refusal case per form in check steps 1-2, asserting `path is not allowed`.
- `../outside.txt` read: refused, no host path in the message, outside file untouched.
- Symlink and junction inside the workspace: refused (skip only where the OS cannot create one).
- Case-changed name and unknown safe path: `file not found` on read, write refusal on write.
- Write to `tests/test_roman.py`, `task.md`, `task.json`, a new file: refused, bytes unchanged.
- Oversized and lone-surrogate content: refused, file unchanged.
- Missing, non-UTF-8 and NUL files: correct message.
- `list_files` order, sizes and `task.json` omission.
- Truncation at the limit (no marker) and over it (marker, length <= limit).
- Round trip of `\n` and `\r\n` content.
- Write to a solution file deleted by hand: `file not found`, not recreated.

## Notes

### Boundaries

- Only `workspace.py` resolves model-supplied paths. It imports `errors` and the standard library only, never `config`: limits arrive as `max_chars`.
- No delete, rename or create-file operation. Open an existing file for writing (`r+b` then truncate) so a write can never create one.
- No absolute host paths or file contents in messages or logs. Log refusals at `WARNING`.
- `mypy --strict` passes. No new dependency.
- Out of scope: tool schemas and argument validation (roadmap 4.1+), control-character cleaning for the model (4.2), hostile-input tables (spec 07).
- Known limits: check-then-use race (nothing else writes during a tool call); hard links are not detected by the path check (the copy creates none).

### Interpretations to confirm

- **Spec conflict:** requirement 6 and the message table put the exact-match check under `path is not allowed`, but section 9 says an unknown, otherwise safe path gets the same refusal as a missing file. This brief follows section 9 (`file not found` / write refusal).
- The spec gives no message for reading `task.json`; `file not found` is used.
- `_attempt` in this module drops the exception cause and raises `TaskError`; requirement 14 asks for `ToolExecutionError ... from exc`, so the new methods need their own handling.
- Read as `utf-8`, not `utf-8-sig`, so a BOM survives a round trip.
- Bounded read: read at most `max_chars + 1` characters, so bad bytes far beyond the cut may go unnoticed.

### Milestones

M1 string and resolve checks (2 h); M2 links and reserved names (2 h); M3 list and read (2.5 h); M4 write (2 h).

## History

- **workspace-copy** (2026-12-31): Added `src/coding_agent/workspace.py` (frozen `Workspace` dataclass and `create_workspace(source, files, workspaces_root, *, run_id=None)` with symlink/junction component checks, path validation before creation, byte-for-byte copies, and non-leaking `TaskError` messages), `tests/test_workspace.py`, and noted in `README.md` that old workspaces pile up under `data/` and are cleared by hand. All gates green (218 passed, 2 skipped, ruff, format, mypy).
- **task-loader** (2026-12-31): Added `src/coding_agent/task.py` (frozen `Task` dataclass and `load_task(path, *, max_file_chars=...)` with symlink/junction checks, required file/dir validation, bounded `utf-8-sig` reads, NUL rejection, strict `expected_tests` parsing, shadowing starter-file rejection, stray-file ignoring, and non-leaking `TaskError` messages) and `tests/test_task.py` (26 tests). All gates green (161 passed, 1 skipped, ruff, format, mypy).
- **shared-types-and-test-harness** (2026-12-31): Added `src/coding_agent/models.py` (frozen dataclasses, stdlib only), `tests/test_models.py`, `tests/fakes.py` (`FakeLLM`, response builders, `FakeSandbox`, ready-made `TestResult`s, `assert_history_valid`), `tests/conftest.py` (`sample_task_dir` fixture and `snapshot_dir` helper), and `tests/test_fakes.py`. All gates green (102 passed, ruff, mypy).
- **errors-and-configuration** (2026-12-31): Added `src/coding_agent/errors.py` (exception tree with `MaxIterationsError.iterations` and no package imports), `src/coding_agent/config.py` (named constants, frozen `Settings`, `load_settings()` with `dotenv_values(..., interpolate=False)`, `utf-8-sig`, strict validation, non-leaking `ConfigError`), `tests/test_errors.py`, `tests/test_config.py`, and recorded the `LLM_BASE_URL` host-typo limit in `README.md`. All gates green (47 passed, ruff, mypy).
- **environment-and-tooling** (2026-12-31): Created `.venv` (Python 3.10.7), pinned `requirements.txt` (`python-dotenv==1.2.5`) and `requirements-dev.txt` (`pytest==9.2.0`, `ruff==0.17.8`, `mypy==2.5.0`), added `pyproject.toml`, `src/coding_agent/__init__.py`, `.env.example`, `tests/test_package.py`, local `data/` folder; all four gates green and `guard-python-env.py` verified by hand.

<!-- Newest first. Add an entry here when a feature is completed; older entries move to feature-history.md -->
