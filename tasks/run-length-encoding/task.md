# Run-Length Encoding

Implement `encode(text: str) -> str` and `decode(encoded: str) -> str` in `solution/rle.py`.

## Signatures

```python
def encode(text: str) -> str: ...
def decode(encoded: str) -> str: ...
```

## Rules

- `encode(text)` compresses consecutive identical characters into `<count><char>` tokens (for example, `"aaabbc"` -> `"3a2b1c"`).
- Counts may have multiple digits (runs of 10 or more, e.g. `"a" * 12` -> `"12a"`).
- `encode("")` returns `""`.
- `encode(text)` raises `ValueError` if `text` contains any ASCII digit (`0`-`9`).
- `decode(encoded)` reverses `encode`.
- `decode("")` returns `""`.
- `decode` accepts leading zeros in a non-zero count (`"03a"` -> `"aaa"`).
- `decode(encoded)` raises `ValueError` for malformed input:
  - a count of `0` (e.g. `"0a"`),
  - a character without a preceding count (e.g. `"a"`),
  - a trailing count with no character (e.g. `"3"`).
- `decode(encode(text)) == text` for any valid input `text`.
