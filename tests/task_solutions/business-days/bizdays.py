"""Reference solution for business-days."""

from datetime import date, timedelta


def business_days(start: date, end: date, holidays: set[date] | None = None) -> int:
    """Count inclusive business days between start and end (negative if reversed)."""
    if start > end:
        return -business_days(end, start, holidays)
    holiday_set = holidays or set()
    count = 0
    current = start
    step = timedelta(days=1)
    while current <= end:
        if current.weekday() < 5 and current not in holiday_set:
            count += 1
        current += step
    return count
