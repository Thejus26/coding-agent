"""Reference solution for balanced-brackets."""

_MATCH: dict[str, str] = {")": "(", "]": "[", "}": "{"}
_OPEN: frozenset[str] = frozenset(_MATCH.values())


def is_balanced(text: str) -> bool:
    """Return True if (), [], and {} brackets in text are properly balanced."""
    stack: list[str] = []
    for ch in text:
        if ch in _OPEN:
            stack.append(ch)
        elif ch in _MATCH:
            if not stack or stack.pop() != _MATCH[ch]:
                return False
    return not stack
