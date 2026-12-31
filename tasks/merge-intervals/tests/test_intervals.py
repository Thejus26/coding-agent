import pytest
from intervals import merge_intervals


def test_empty() -> None:
    assert merge_intervals([]) == []


def test_unsorted_and_overlapping() -> None:
    data = [(8, 10), (1, 3), (2, 6), (15, 18)]
    assert merge_intervals(data) == [(1, 6), (8, 10), (15, 18)]
    assert data == [(8, 10), (1, 3), (2, 6), (15, 18)]


def test_touching_intervals_merge() -> None:
    assert merge_intervals([(1, 3), (3, 5), (5, 7)]) == [(1, 7)]


def test_contained_interval() -> None:
    assert merge_intervals([(1, 10), (2, 3), (4, 8)]) == [(1, 10)]


def test_single_point_intervals() -> None:
    assert merge_intervals([(2, 2), (2, 3), (5, 5)]) == [(2, 3), (5, 5)]


def test_invalid_interval_raises() -> None:
    with pytest.raises(ValueError):
        merge_intervals([(5, 2)])


def test_adjacent_intervals_do_not_merge() -> None:
    assert merge_intervals([(1, 2), (3, 4)]) == [(1, 2), (3, 4)]
