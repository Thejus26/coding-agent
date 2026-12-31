# Expression Evaluator

Implement `evaluate(expr: str) -> float` in `solution/calc.py`.

## Signature

```python
def evaluate(expr: str) -> float: ...
```

## Rules

- Do **not** use `eval`, `exec`, or `ast.literal_eval`.
- Support non-negative integer and decimal literals made of the ASCII digits `0`-`9` (e.g. `42`, `3.5`). A literal has at least one digit and at most one `.`, so `.5` and `3.` are valid, while `.` and `1.2.3` are not.
- Support whitespace anywhere between tokens.
- Support binary operators `+`, `-`, `*`, `/` with standard precedence (`*`, `/` bind tighter than `+`, `-`) and left associativity.
- Support unary `-` and unary `+` (including chained unary signs such as `--3` or `-(2 + 3)`).
- Support parentheses `(` and `)` nested up to 50 levels deep (deeper input is not tested).
- Raise `ZeroDivisionError` on division by zero.
- Raise `ValueError` for invalid expressions (empty string, mismatched parentheses, unknown characters, missing operands, trailing operators, etc.).
