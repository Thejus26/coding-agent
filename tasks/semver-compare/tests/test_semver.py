import pytest
from semver import compare_semver


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        ("1.0.0", "1.0.0", 0),
        ("1.2.3", "1.10.0", -1),
        ("2.0.0", "1.9.9", 1),
        ("1.0.0-alpha", "1.0.0", -1),
        ("1.0.0-alpha.1", "1.0.0-alpha.2", -1),
        ("1.0.0-alpha.2", "1.0.0-alpha.10", -1),
        ("1.0.0-alpha", "1.0.0-alpha.1", -1),
        ("1.0.0+build.1", "1.0.0+build.2", 0),
        ("1.0.0", "1.0.0-alpha", 1),
        ("1.0.0-alpha.10", "1.0.0-alpha.2", 1),
        ("1.0.0-1", "1.0.0-alpha", -1),
        ("1.0.0-beta", "1.0.0-alpha", 1),
        ("1.0.0-Beta", "1.0.0-alpha", -1),
        ("1.0.0-alpha+001", "1.0.0-alpha", 0),
    ],
)
def test_compare_semver(a: str, b: str, expected: int) -> None:
    assert compare_semver(a, b) == expected


@pytest.mark.parametrize(
    "bad",
    ["1.0", "01.0.0", "1.0.0\n", "1.0.0-01", "1.0.0-", "1.0.0-a..b", "1.0.0+"],
)
def test_invalid_semver_raises(bad: str) -> None:
    with pytest.raises(ValueError):
        compare_semver(bad, "1.0.0")
    with pytest.raises(ValueError):
        compare_semver("1.0.0", bad)
