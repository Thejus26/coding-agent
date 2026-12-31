# Word Frequency

Implement `top_words(text: str, n: int) -> list[tuple[str, int]]` in `solution/words.py`.

## Signature

```python
def top_words(text: str, n: int) -> list[tuple[str, int]]: ...
```

## Rules

- Extract words as contiguous sequences of ASCII letters and digits (`[A-Za-z0-9]+`). All other characters (spaces, punctuation, hyphens, apostrophes, etc.) act as separators.
- Convert words to lowercase before counting.
- Return at most `n` `(word, count)` tuples sorted by:
  1. descending `count`,
  2. ascending alphabetical `word` for ties.
- If `n == 0` or `text` has no words, return `[]`.
- If `n < 0`, raise `ValueError`.
