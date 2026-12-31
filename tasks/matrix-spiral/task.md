# Matrix Spiral

Implement `spiral_order(matrix: list[list[int]]) -> list[int]` in `solution/spiral.py`.

## Signature

```python
def spiral_order(matrix: list[list[int]]) -> list[int]: ...
```

## Rules

- Return the elements of `matrix` in clockwise spiral order starting from the top-left corner.
- If `matrix` is empty (`[]`) or contains only empty rows (`[[]]`), return `[]`.
- Works for rectangular matrices, single-row matrices, single-column matrices, and 1x1 matrices.
- If rows do not all have the same length, raise `ValueError`.
- Do not mutate the input matrix.
