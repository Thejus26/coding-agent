"""Reference solution for matrix-spiral."""


def spiral_order(matrix: list[list[int]]) -> list[int]:
    """Return matrix elements in clockwise spiral order."""
    if not matrix:
        return []
    width = len(matrix[0])
    if any(len(row) != width for row in matrix):
        raise ValueError("Matrix rows must all have the same length")
    if width == 0:
        return []

    top, bottom = 0, len(matrix) - 1
    left, right = 0, width - 1
    result: list[int] = []
    while top <= bottom and left <= right:
        for col in range(left, right + 1):
            result.append(matrix[top][col])
        top += 1
        for row in range(top, bottom + 1):
            result.append(matrix[row][right])
        right -= 1
        if top <= bottom:
            for col in range(right, left - 1, -1):
                result.append(matrix[bottom][col])
            bottom -= 1
        if left <= right:
            for row in range(bottom, top - 1, -1):
                result.append(matrix[row][left])
            left += 1
    return result
