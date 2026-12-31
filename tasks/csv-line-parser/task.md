# CSV Line Parser

Implement `parse_csv_line(line: str) -> list[str]` in `solution/csvline.py`.

## Signature

```python
def parse_csv_line(line: str) -> list[str]: ...
```

## Rules

- Parse a single RFC-4180 style comma-separated line into a list of string fields.
- Strip a single trailing `\r\n`, `\n`, or `\r` if present. Any other newline characters are kept as ordinary characters.
- Fields may be enclosed in double quotes (`"`). Inside quotes, commas are treated as literal characters.
- Inside a quoted field, a doubled quote (`""`) represents a single literal `"`.
- Empty fields are preserved (e.g. `"a,,b"` -> `["a", "", "b"]`, `","` -> `["", ""]`).
- An empty line `""` returns `[""]`.
- Raise `ValueError` for malformed quoting:
  - an unclosed quote,
  - characters immediately after a closing quote before the next comma or end of line,
  - a quote appearing inside an unquoted field.
