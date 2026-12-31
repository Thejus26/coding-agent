# Balanced Brackets

Implement `is_balanced(text: str) -> bool` in `solution/brackets.py`.

## Signature

```python
def is_balanced(text: str) -> bool: ...
```

## Rules

- Track three bracket pairs: `()`, `[]`, and `{}`.
- Ignore all other characters (letters, digits, spaces, punctuation, etc.).
- Return `True` if every opening bracket is closed by the matching bracket type in proper LIFO nesting order, and no brackets remain unclosed.
- Return `False` otherwise.
- An empty string `""` or a string with no brackets returns `True`.
