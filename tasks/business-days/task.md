# Business Days

Implement `business_days(start: date, end: date, holidays: set[date] | None = None) -> int` in `solution/bizdays.py`.

## Signature

```python
from datetime import date

def business_days(start: date, end: date, holidays: set[date] | None = None) -> int: ...
```

## Rules

- Count business days (Monday through Friday, excluding any date in `holidays`) in the **inclusive** range from `start` to `end`.
- If `start == end`, return `1` if that date is a business day, else `0`.
- If `start > end`, return the **negative** of `business_days(end, start, holidays)` (so reversed ranges have negative magnitude, or `0` if there are no business days in the range).
- `holidays` defaults to `None` (no holidays). Holidays that fall on weekends do not double-subtract.
