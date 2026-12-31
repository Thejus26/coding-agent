"""Business day calculator."""

from datetime import date


def business_days(start: date, end: date, holidays: set[date] | None = None) -> int:
    """Count inclusive business days between start and end (negative if reversed)."""
    raise NotImplementedError
