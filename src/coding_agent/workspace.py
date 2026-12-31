"""Workspace copier: creates an isolated per-run copy of a task folder."""

from __future__ import annotations

import re
import secrets
import stat
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import TypeVar

from coding_agent.errors import TaskError

_RUN_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_RESERVED_NAMES = frozenset(
    {"CON", "PRN", "AUX", "NUL"} | {f"{dev}{n}" for dev in ("COM", "LPT") for n in range(10)}
)
# resolve() raises ValueError for a NUL byte and RuntimeError for a symlink loop.
_RESOLVE_ERRORS = (OSError, ValueError, RuntimeError)
_T = TypeVar("_T")


@dataclass(frozen=True)
class Workspace:
    """Isolated per-run copy of a task's listed files."""

    root: Path
    run_id: str
    files: frozenset[str]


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
    st = _attempt(path.lstat, "Workspace entry could not be inspected.")
    if stat.S_ISLNK(st.st_mode):
        return True
    attributes = getattr(st, "st_file_attributes", 0)
    return bool(attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)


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
