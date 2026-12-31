from datetime import date

from bizdays import business_days


def test_full_work_week() -> None:
    assert business_days(date(2024, 1, 1), date(2024, 1, 5)) == 5


def test_excludes_weekends() -> None:
    assert business_days(date(2024, 1, 1), date(2024, 1, 7)) == 5


def test_excludes_holidays_and_ignores_weekend_holidays() -> None:
    holidays = {date(2024, 1, 1), date(2024, 1, 6)}
    assert business_days(date(2024, 1, 1), date(2024, 1, 7), holidays) == 4


def test_same_day_weekday_and_weekend() -> None:
    assert business_days(date(2024, 1, 3), date(2024, 1, 3)) == 1
    assert business_days(date(2024, 1, 6), date(2024, 1, 6)) == 0


def test_reversed_dates_are_negative() -> None:
    assert business_days(date(2024, 1, 5), date(2024, 1, 1)) == -5


def test_reversed_weekend_only_is_zero() -> None:
    assert business_days(date(2024, 1, 7), date(2024, 1, 6)) == 0


def test_reversed_range_excludes_holidays() -> None:
    holidays = {date(2024, 1, 1)}
    assert business_days(date(2024, 1, 5), date(2024, 1, 1), holidays) == -4


def test_full_month() -> None:
    assert business_days(date(2024, 1, 1), date(2024, 1, 31)) == 23


def test_friday_to_monday() -> None:
    assert business_days(date(2024, 1, 5), date(2024, 1, 8)) == 2
