"""Reference solution for roman-numerals."""

_PAIRS: tuple[tuple[int, str], ...] = (
    (1000, "M"),
    (900, "CM"),
    (500, "D"),
    (400, "CD"),
    (100, "C"),
    (90, "XC"),
    (50, "L"),
    (40, "XL"),
    (10, "X"),
    (9, "IX"),
    (5, "V"),
    (4, "IV"),
    (1, "I"),
)


def to_roman(n: int) -> str:
    """Convert an integer in 1..3999 to a canonical uppercase Roman numeral."""
    if isinstance(n, bool) or not (1 <= n <= 3999):
        raise ValueError(f"Value out of range: {n}")
    parts: list[str] = []
    remaining = n
    for value, symbol in _PAIRS:
        count, remaining = divmod(remaining, value)
        if count:
            parts.append(symbol * count)
    return "".join(parts)


def from_roman(s: str) -> int:
    """Convert a canonical uppercase Roman numeral to an integer in 1..3999."""
    if not s:
        raise ValueError("Empty Roman numeral")
    idx = 0
    total = 0
    for value, symbol in _PAIRS:
        while s.startswith(symbol, idx):
            total += value
            idx += len(symbol)
    if idx != len(s) or not (1 <= total <= 3999) or to_roman(total) != s:
        raise ValueError(f"Invalid Roman numeral: {s!r}")
    return total
