"""Tests for count_down."""

from solution.loop import count_down


def test_count_down_three() -> None:
    assert count_down(3) == [3, 2, 1]


def test_count_down_zero() -> None:
    assert count_down(0) == []
