# Semver Compare

Implement `compare_semver(a: str, b: str) -> int` in `solution/semver.py`.

## Signature

```python
def compare_semver(a: str, b: str) -> int: ...
```

## Rules

- Return `-1` if `a < b`, `0` if `a == b`, and `1` if `a > b`.
- Version format: `MAJOR.MINOR.PATCH[-PRERELEASE][+BUILD]`.
  - `MAJOR`, `MINOR`, `PATCH` are non-negative integers without leading zeros (unless the value is `0`).
  - `PRERELEASE` is dot-separated identifiers containing `[0-9A-Za-z-]`; numeric-only identifiers must not have leading zeros (except `"0"`).
  - `BUILD` is dot-separated identifiers containing `[0-9A-Za-z-]`.
- Build metadata (`+...`) is ignored when comparing precedence.
- A normal version has higher precedence than a pre-release version with the same `MAJOR.MINOR.PATCH` (e.g. `1.0.0-alpha < 1.0.0`).
- Pre-release identifiers are compared left to right:
  - Both numeric: compare numerically (`2 < 10`).
  - Both non-numeric: compare lexically in ASCII sort order.
  - Numeric always has lower precedence than non-numeric (`1 < alpha`).
  - If all compared identifiers are equal, the version with fewer identifiers has lower precedence (`1.0.0-alpha < 1.0.0-alpha.1`).
- Raise `ValueError` for invalid version strings.
