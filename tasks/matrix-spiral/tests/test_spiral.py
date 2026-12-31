import copy

import pytest
from spiral import spiral_order


@pytest.mark.parametrize(
    ("matrix", "expected"),
    [
        ([], []),
        ([[]], []),
        ([[42]], [42]),
        ([[1, 2, 3, 4]], [1, 2, 3, 4]),
        ([[1], [2], [3], [4]], [1, 2, 3, 4]),
        (
            [
                [1, 2, 3],
                [4, 5, 6],
                [7, 8, 9],
            ],
            [1, 2, 3, 6, 9, 8, 7, 4, 5],
        ),
        (
            [
                [1, 2, 3, 4],
                [5, 6, 7, 8],
                [9, 10, 11, 12],
            ],
            [1, 2, 3, 4, 8, 12, 11, 10, 9, 5, 6, 7],
        ),
        ([[1, 2], [3, 4], [5, 6], [7, 8]], [1, 2, 4, 6, 8, 7, 5, 3]),
    ],
)
def test_spiral_order(matrix: list[list[int]], expected: list[int]) -> None:
    assert spiral_order(matrix) == expected


def test_ragged_matrix_raises() -> None:
    with pytest.raises(ValueError):
        spiral_order([[1, 2], [3]])


def test_input_is_not_mutated() -> None:
    matrix = [[1, 2, 3], [4, 5, 6], [7, 8, 9]]
    original = copy.deepcopy(matrix)
    spiral_order(matrix)
    assert matrix == original
