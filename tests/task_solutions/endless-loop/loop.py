"""Countdown helper."""


def count_down(n: int) -> list[int]:
    """Return [n, n - 1, ..., 1] for n > 0, or [] for n <= 0."""
    if n <= 0:
        return []
    return list(range(n, 0, -1))
