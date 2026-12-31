# Merge Intervals

Implement `merge_intervals(intervals: list[tuple[int, int]]) -> list[tuple[int, int]]` in `solution/intervals.py`.

## Signature

```python
def merge_intervals(intervals: list[tuple[int, int]]) -> list[tuple[int, int]]: ...
```

## Rules

- Each interval is a `(start, end)` pair of integers with `start <= end`.
- If any interval has `start > end`, raise `ValueError`.
- The input list may be unsorted and must not be mutated.
- Two intervals overlap or touch if `next_start <= current_end` (for example, `(1, 3)` and `(3, 5)` merge into `(1, 5)`).
- Return the merged intervals sorted by `start` ascending.
- An empty input list returns `[]`.
