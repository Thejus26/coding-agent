"""Text cleaning and truncation helpers for untrusted tool inputs and outputs."""

import unicodedata

_BLOCKED_CATEGORIES = frozenset({"Cc", "Cf", "Cs", "Co"})
_ALLOWED_CONTROLS = frozenset({"\n", "\t"})


def clean_text(text: str) -> str:
    """Remove invisible/control characters while preserving layout.

    Drops characters in Unicode categories ``Cc``, ``Cf``, ``Cs``, and ``Co``
    except ``\\n`` and ``\\t``. Does not collapse whitespace or strip ends, so
    ``\\r\\n`` becomes ``\\n`` and indentation is preserved.
    """
    return "".join(
        ch
        for ch in text
        if ch in _ALLOWED_CONTROLS or unicodedata.category(ch) not in _BLOCKED_CATEGORIES
    )


def _check_room(max_chars: int, min_chars: int) -> None:
    """Raise :class:`ValueError` if ``max_chars`` cannot hold the truncation marker."""
    if max_chars < min_chars:
        raise ValueError(f"max_chars ({max_chars}) is too small; need at least {min_chars}.")


def truncate_head(text: str, max_chars: int) -> str:
    """Keep the start of ``text`` and append a truncation marker if over ``max_chars``.

    Returns ``text`` unchanged when ``len(text) <= max_chars``. The returned
    string, including the marker, is never longer than ``max_chars``. Raises
    :class:`ValueError` when truncation is needed and ``max_chars`` is too
    small to hold the marker.
    """
    if len(text) <= max_chars:
        return text
    # The longest marker is the one that reports every character as removed.
    _check_room(max_chars, len(f"... [truncated, {len(text)} more characters]"))

    removed = len(text) - max_chars
    while True:
        marker = f"... [truncated, {removed} more characters]"
        keep = max_chars - len(marker)
        new_removed = len(text) - keep
        if new_removed == removed:
            return f"{text[:keep]}{marker}"
        removed = new_removed


def truncate_middle(text: str, max_chars: int) -> str:
    """Keep the start and end of ``text`` with a marker line between them.

    Returns ``text`` unchanged when ``len(text) <= max_chars``. Splits the
    remaining budget roughly evenly between head and tail. The returned
    string, including the marker, is never longer than ``max_chars``. Raises
    :class:`ValueError` when truncation is needed and ``max_chars`` is too
    small to hold the marker.
    """
    if len(text) <= max_chars:
        return text
    # The longest marker is the one that reports every character as removed.
    _check_room(max_chars, len(f"\n... [truncated, {len(text)} characters] ...\n"))

    removed = len(text) - max_chars
    while True:
        marker = f"\n... [truncated, {removed} characters] ...\n"
        keep = max_chars - len(marker)
        new_removed = len(text) - keep
        if new_removed == removed:
            head_len = (keep + 1) // 2
            tail_len = keep - head_len
            tail = text[-tail_len:] if tail_len > 0 else ""
            return f"{text[:head_len]}{marker}{tail}"
        removed = new_removed
