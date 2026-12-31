import pytest
from csvline import parse_csv_line


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("", [""]),
        ("a,b,c", ["a", "b", "c"]),
        ('a,"b,c",d', ["a", "b,c", "d"]),
        ('a,"b""c",d', ["a", 'b"c', "d"]),
        ("a,,b", ["a", "", "b"]),
        (",", ["", ""]),
        ('"hello, world"\r\n', ["hello, world"]),
        ("a\n", ["a"]),
        ("a\r", ["a"]),
        ("a\n\n", ["a\n"]),
        ('""', [""]),
        ("a,", ["a", ""]),
    ],
)
def test_parse_csv_line(line: str, expected: list[str]) -> None:
    assert parse_csv_line(line) == expected


@pytest.mark.parametrize("bad", ['"unclosed', '"a"b', 'a"b'])
def test_parse_csv_line_invalid(bad: str) -> None:
    with pytest.raises(ValueError):
        parse_csv_line(bad)
