"""Reference solution for semver-compare."""

import re

_SEMVER_RE = re.compile(
    r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
    r"(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
    r"(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
)


def _parse(version: str) -> tuple[tuple[int, int, int], tuple[str, ...] | None]:
    match = _SEMVER_RE.fullmatch(version)
    if not match:
        raise ValueError(f"Invalid semantic version: {version!r}")
    core = (int(match.group(1)), int(match.group(2)), int(match.group(3)))
    pre_raw = match.group(4)
    if pre_raw is None:
        return core, None
    pre = tuple(pre_raw.split("."))
    for ident in pre:
        if ident.isdigit() and len(ident) > 1 and ident.startswith("0"):
            raise ValueError(f"Leading zero in pre-release identifier: {version!r}")
    return core, pre


def _cmp_int(x: int, y: int) -> int:
    return (x > y) - (x < y)


def _cmp_str(x: str, y: str) -> int:
    return (x > y) - (x < y)


def compare_semver(a: str, b: str) -> int:
    """Compare two semantic version strings, returning -1, 0, or 1."""
    core_a, pre_a = _parse(a)
    core_b, pre_b = _parse(b)
    if core_a != core_b:
        return 1 if core_a > core_b else -1
    if pre_a is None and pre_b is None:
        return 0
    if pre_a is None:
        return 1
    if pre_b is None:
        return -1
    for ia, ib in zip(pre_a, pre_b, strict=False):
        if ia == ib:
            continue
        na, nb = ia.isdigit(), ib.isdigit()
        if na and nb:
            return _cmp_int(int(ia), int(ib))
        if na:
            return -1
        if nb:
            return 1
        return _cmp_str(ia, ib)
    return _cmp_int(len(pre_a), len(pre_b))
