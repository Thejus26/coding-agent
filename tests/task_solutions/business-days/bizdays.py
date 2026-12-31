"""Reference solution for business-days."""

from datetime import date


def business_days(start: date, end: date, holidays: set[date] | None = None) -> int:
    """Count inclusive business days between start and end (negative if reversed)."""
    if start > end:
        return -business_days(end, start, holidays)
    holiday_set = holidays or set()
    count = 0
    # Ordinals, so stepping past date.max cannot overflow.
    for ordinal in range(start.toordinal(), end.toordinal() + 1):
        current = date.fromordinal(ordinal)
        if current.weekday() < 5 and current not in holiday_set:
            count += 1
    return count
