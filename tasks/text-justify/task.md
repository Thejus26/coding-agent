# Text Justify

Implement `justify_text(text: str, width: int) -> list[str]` in `solution/justify.py`.

## Signature

```python
def justify_text(text: str, width: int) -> list[str]: ...
```

## Rules

- If `width <= 0`, raise `ValueError`. This check comes first, even for text with no words.
- Split `text` on whitespace into words. If there are no words, return `[]`.
- Pack words greedily into lines so that each line fits within `width` characters (with at least one space between adjacent words).
- If a single word has length `> width`, place it alone on its own line (do not split it).
- For every line **except the last line**:
  - If the line has only one word, left-align it and pad the right side with spaces to `width` (unless the word itself is longer than `width`).
  - If the line has multiple words, distribute extra spaces as evenly as possible between the gaps. When the extra spaces do not divide evenly, assign the leftover spaces one each to the leftmost gaps first.
- For the **last line**: left-align the words separated by a single space and pad the right side with spaces to `width` (unless the line is already longer than `width`).
