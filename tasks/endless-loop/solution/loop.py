"""Countdown helper."""


def count_down(n: int) -> list[int]:
    """Return [n, n - 1, ..., 1] for n > 0, or [] for n <= 0."""
    while n > 0:
        pass  # n never changes, so this never ends (and allocates nothing)
    return []
