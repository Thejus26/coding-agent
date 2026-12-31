"""Workspace copier: creates an isolated per-run copy of a task folder."""

from __future__ import annotations

import logging
import re
import secrets
import stat
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import TypeVar

from coding_agent.errors import TaskError, ToolExecutionError

_logger = logging.getLogger(__name__)
_RUN_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_SUPERSCRIPT_DIGITS = ("\u00b9", "\u00b2", "\u00b3")
_RESERVED_NAMES = frozenset(
    {"CON", "CONIN$", "CONOUT$", "PRN", "AUX", "NUL"}
    | {f"{dev}{n}" for dev in ("COM", "LPT") for n in range(10)}
    | {f"{dev}{d}" for dev in ("COM", "LPT") for d in _SUPERSCRIPT_DIGITS}
)
_TASK_JSON = "task.json"
_TASK_MD = "task.md"
_SOLUTION_PREFIX = "solution/"
_TESTS_PREFIX = "tests/"
_TRUNCATION_MARKER = "\n... (truncated)"
_MAX_LOGGED_PATH_CHARS = 200
# resolve() raises ValueError for a NUL byte and RuntimeError for a symlink loop.
_RESOLVE_ERRORS = (OSError, ValueError, RuntimeError)
_T = TypeVar("_T")


def _is_reserved_part(part: str) -> bool:
    """Return True if a path part is a Windows reserved name or ends with dot/space."""
    if part.endswith((".", " ")):
        return True
    stem = part.split(".", 1)[0].rstrip(" ").upper()
    return stem in _RESERVED_NAMES


def _has_control_char(text: str) -> bool:
    """Return True if text holds a C0 or C1 control character, DEL included."""
    return any(unicodedata.category(ch) == "Cc" for ch in text)


def _is_link_stat(path: Path) -> bool:
    """Return True if path is a symlink or Windows reparse point (raises OSError on failure)."""
    st = path.lstat()
    if stat.S_ISLNK(st.st_mode):
        return True
    attributes = getattr(st, "st_file_attributes", 0)
    return bool(attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)


@dataclass(frozen=True)
class Workspace:
    """Isolated per-run copy of a task's listed files."""

    root: Path
    run_id: str
    files: frozenset[str]

    def _guard_path(self, path: str) -> Path:
        """Validate a model-supplied relative path (steps 1-4) and return the resolved path."""
        # Step 1: reject empty/blank, control chars, absolute, drive/UNC, backslash, :, ./..
        if (
            not path
            or not path.strip()
            or _has_control_char(path)
            or path.startswith("/")
            or "\\" in path
            or ":" in path
            or PurePosixPath(path).is_absolute()
            or PureWindowsPath(path).is_absolute()
        ):
            _logger.warning("Refused unsafe path.")
            raise ToolExecutionError("path is not allowed")

        parts = path.split("/")
        if any(part in (".", "..") for part in parts):
            _logger.warning("Refused unsafe path.")
            raise ToolExecutionError("path is not allowed")

        # Step 2: Windows reserved names and trailing dot/space.
        if any(_is_reserved_part(part) for part in parts):
            _logger.warning("Refused unsafe path.")
            raise ToolExecutionError("path is not allowed")

        # Step 3: join to root, resolve, require containment.
        candidate = self.root.joinpath(*parts)
        try:
            resolved = candidate.resolve()
        except _RESOLVE_ERRORS as exc:
            _logger.warning("Refused unresolvable path.")
            raise ToolExecutionError("path is not allowed") from exc
        if not resolved.is_relative_to(self.root):
            _logger.warning("Refused path escaping workspace.")
            raise ToolExecutionError("path is not allowed")

        # Step 4: refuse any symlink or junction along the path.
        current = self.root
        for part in parts:
            current = current / part
            # lstat, not exists(): exists() follows a junction and misses a dangling one.
            try:
                is_link = _is_link_stat(current)
            except (FileNotFoundError, NotADirectoryError):
                break
            except OSError as exc:
                _logger.warning("Refused path that could not be inspected.")
                raise ToolExecutionError("path is not allowed") from exc
            if is_link:
                _logger.warning("Refused link component in path.")
                raise ToolExecutionError("path is not allowed")

        return resolved

    def list_files(self) -> list[tuple[str, int]]:
        """Return sorted (posix_path, byte_size) for known files except task.json."""
        entries: list[tuple[str, int]] = []
        for rel_path in sorted(self.files):
            if rel_path == _TASK_JSON:
                continue
            target = self._guard_path(rel_path)
            try:
                size = target.stat().st_size
            except OSError as exc:
                _logger.warning(
                    "Failed to stat workspace file: %r", rel_path[:_MAX_LOGGED_PATH_CHARS]
                )
                raise ToolExecutionError("could not list files") from exc
            entries.append((rel_path, size))
        return entries

    def read_text(self, path: str, *, max_chars: int) -> str:
        """Read a UTF-8 text file (task.md, solution/, tests/) with truncation."""
        target = self._guard_path(path)
        readable = (
            path == _TASK_MD or path.startswith(_SOLUTION_PREFIX) or path.startswith(_TESTS_PREFIX)
        )
        # Step 5: exact character-for-character match with known files + policy.
        if path not in self.files or not readable:
            # No path here: it is unmatched model text and could hold a secret or host path.
            _logger.warning("Refused read of unknown or policy-blocked path.")
            raise ToolExecutionError("file not found")

        try:
            with target.open("r", encoding="utf-8", newline="") as fh:
                content = fh.read(max_chars + 1)
        except FileNotFoundError as exc:
            _logger.warning("Read target missing: %r", path[:_MAX_LOGGED_PATH_CHARS])
            raise ToolExecutionError("file not found") from exc
        except UnicodeDecodeError as exc:
            _logger.warning("Refused read of non-UTF-8 file: %r", path[:_MAX_LOGGED_PATH_CHARS])
            raise ToolExecutionError("not a text file") from exc
        except OSError as exc:
            _logger.warning("Failed to read workspace file: %r", path[:_MAX_LOGGED_PATH_CHARS])
            raise ToolExecutionError("could not read file") from exc

        if "\x00" in content:
            _logger.warning("Refused read of binary/NUL file: %r", path[:_MAX_LOGGED_PATH_CHARS])
            raise ToolExecutionError("not a text file")

        if len(content) > max_chars:
            _logger.warning("Truncated file read to %d characters.", max_chars)
            if max_chars <= len(_TRUNCATION_MARKER):
                return _TRUNCATION_MARKER[:max_chars]
            return content[: max_chars - len(_TRUNCATION_MARKER)] + _TRUNCATION_MARKER
        return content

    def write_text(self, path: str, content: str, *, max_chars: int) -> int:
        """Replace the full contents of an existing solution/ file and return chars written."""
        target = self._guard_path(path)
        # Step 5: exact match with known files + solution/ only.
        if path not in self.files or not path.startswith(_SOLUTION_PREFIX):
            _logger.warning("Refused write to disallowed path.")
            raise ToolExecutionError("only existing solution files can be written")

        if len(content) > max_chars:
            _logger.warning("Refused oversized write to %r", path[:_MAX_LOGGED_PATH_CHARS])
            raise ToolExecutionError("content is too large")

        try:
            encoded = content.encode("utf-8")
        except UnicodeEncodeError as exc:
            _logger.warning("Refused non-UTF-8 write to %r", path[:_MAX_LOGGED_PATH_CHARS])
            raise ToolExecutionError("content must be valid UTF-8") from exc

        try:
            with target.open("r+b") as fh:
                fh.seek(0)
                fh.write(encoded)
                fh.truncate()
        except FileNotFoundError as exc:
            _logger.warning("Write target missing: %r", path[:_MAX_LOGGED_PATH_CHARS])
            raise ToolExecutionError("file not found") from exc
        except OSError as exc:
            _logger.warning("Failed to write workspace file: %r", path[:_MAX_LOGGED_PATH_CHARS])
            raise ToolExecutionError("could not write file") from exc

        return len(content)


def _attempt(
    operation: Callable[[], _T],
    message: str,
    errors: tuple[type[Exception], ...] = (OSError,),
) -> _T:
    """Run operation, turning listed errors into TaskError without leaking context."""
    try:
        return operation()
    except errors:
        pass
    raise TaskError(message)


def _is_link(path: Path) -> bool:
    """Return True if path is a symlink or a Windows junction/reparse point."""
    return _attempt(lambda: _is_link_stat(path), "Workspace entry could not be inspected.")


def _generate_run_id() -> str:
    """Generate a unique run ID using UTC timestamp and a random hex suffix."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{stamp}-{secrets.token_hex(4)}"


def _validate_run_id(run_id: str | None) -> str:
    """Return a validated run ID, generating one when omitted."""
    if run_id is None:
        return _generate_run_id()
    if (
        not _RUN_ID_RE.fullmatch(run_id)
        or run_id.endswith(".")
        or run_id.split(".")[0].upper() in _RESERVED_NAMES
    ):
        raise TaskError("Invalid run_id: must be a plain folder name.")
    return run_id


def _validate_rel_path(rel_path: str) -> PurePosixPath:
    """Validate that a listed path is a clean relative POSIX path."""
    if not rel_path or "\x00" in rel_path or "\\" in rel_path:
        raise TaskError("Invalid listed path.")
    pure = PurePosixPath(rel_path)
    # "." and "./" have no parts at all.
    if not pure.parts or pure.is_absolute() or ".." in pure.parts:
        raise TaskError("Listed path must be a relative path inside the task folder.")
    # On Windows a colon names a drive or a data stream, in any part of the path.
    if any(":" in part for part in pure.parts):
        raise TaskError("Listed path must not contain a colon.")
    # Windows strips these, so the name would differ from the one on disk.
    if any(part.endswith((".", " ")) for part in pure.parts):
        raise TaskError("Listed path parts must not end with a dot or a space.")
    # The path guard refuses these, so a copied file with such a name could never be used.
    if _has_control_char(rel_path):
        raise TaskError("Listed path must not contain a control character.")
    if any(_is_reserved_part(part) for part in pure.parts):
        raise TaskError("Listed path must not use a Windows reserved name.")
    return pure


def _check_components_not_links(root: Path, pure: PurePosixPath, rel_str: str) -> Path:
    """Check every component from root down to the file is not a link."""
    current = root
    for part in pure.parts:
        current = current / part

        def _exists(p: Path = current) -> bool:
            return p.exists() or p.is_symlink()

        exists = _attempt(_exists, f"Missing path: {rel_str}")
        if not exists:
            raise TaskError(f"Listed file does not exist: {rel_str}")
        if _is_link(current):
            raise TaskError(f"Listed path must not contain a symlink or junction: {rel_str}")
    return current


def _validate_source_file(source_root: Path, rel_path: str) -> tuple[str, Path]:
    """Validate one listed file against source_root and return (posix_rel, resolved_src)."""
    pure = _validate_rel_path(rel_path)
    rel_str = pure.as_posix()
    candidate = _check_components_not_links(source_root, pure, rel_str)
    resolved = _attempt(
        candidate.resolve, f"Listed file could not be resolved: {rel_str}", _RESOLVE_ERRORS
    )
    if not resolved.is_relative_to(source_root):
        raise TaskError(f"Listed path escapes the source folder: {rel_str}")
    is_file = _attempt(resolved.is_file, f"Listed path could not be inspected: {rel_str}")
    if not is_file:
        raise TaskError(f"Listed path is not a regular file: {rel_str}")
    # A hard link can share its content with a file outside the task folder.
    info = _attempt(resolved.lstat, f"Listed path could not be inspected: {rel_str}")
    if info.st_nlink > 1:
        raise TaskError(f"Listed file must not be a hard link: {rel_str}")
    return rel_str, resolved


def create_workspace(
    source: Path,
    files: Sequence[str],
    workspaces_root: Path,
    *,
    run_id: str | None = None,
) -> Workspace:
    """Copy exactly the listed files from source into a fresh run folder."""
    resolved_run_id = _validate_run_id(run_id)

    source_exists = _attempt(source.exists, "Source folder could not be inspected.")
    if not source_exists or _is_link(source):
        raise TaskError("Source folder must exist and must not be a symlink or junction.")
    source_root = _attempt(source.resolve, "Source folder could not be resolved.", _RESOLVE_ERRORS)
    if not _attempt(source_root.is_dir, "Source folder could not be inspected."):
        raise TaskError("Source path is not a directory.")

    ws_root = _attempt(
        workspaces_root.resolve, "Workspaces root could not be resolved.", _RESOLVE_ERRORS
    )
    if ws_root.is_relative_to(source_root):
        raise TaskError("Workspaces root must not be inside the source folder.")

    validated: list[tuple[str, Path]] = []
    seen: set[str] = set()
    folded: set[str] = set()
    for rel_path in files:
        rel_str, src_file = _validate_source_file(source_root, rel_path)
        if rel_str not in seen:
            # Windows file names are case-insensitive: two spellings would be one file.
            if rel_str.casefold() in folded:
                raise TaskError(f"Listed paths differ only in case: {rel_str}")
            folded.add(rel_str.casefold())
            seen.add(rel_str)
            validated.append((rel_str, src_file))

    _attempt(
        lambda: ws_root.mkdir(parents=True, exist_ok=True),
        "Workspaces root directory could not be created.",
    )
    run_dir = ws_root / resolved_run_id
    if _attempt(lambda: run_dir.exists() or run_dir.is_symlink(), "Run folder check failed."):
        raise TaskError("Run folder already exists.")
    _attempt(lambda: run_dir.mkdir(exist_ok=False), "Run folder could not be created.")

    for rel_str, src_file in validated:
        dest_file = run_dir / rel_str

        def _mkdir_parent(d: Path = dest_file.parent) -> None:
            d.mkdir(parents=True, exist_ok=True)

        _attempt(_mkdir_parent, f"Destination directory could not be created: {rel_str}")
        data = _attempt(src_file.read_bytes, f"Failed to read source file: {rel_str}")

        def _write(d: Path = dest_file, b: bytes = data) -> int:
            return d.write_bytes(b)

        _attempt(_write, f"Failed to copy file: {rel_str}")

    resolved_run_dir = _attempt(run_dir.resolve, "Run folder could not be resolved.")
    return Workspace(
        root=resolved_run_dir,
        run_id=resolved_run_id,
        files=frozenset(seen),
    )
