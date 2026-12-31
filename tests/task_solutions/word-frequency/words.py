"""Reference solution for word-frequency."""

import re
from collections import Counter

_WORD_RE = re.compile(r"[A-Za-z0-9]+")


def top_words(text: str, n: int) -> list[tuple[str, int]]:
    """Return the top n lowercase alphanumeric words and their counts."""
    if n < 0:
        raise ValueError("n must be non-negative")
    if n == 0 or not text:
        return []
    counts = Counter(m.group(0).lower() for m in _WORD_RE.finditer(text))
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return ranked[:n]
