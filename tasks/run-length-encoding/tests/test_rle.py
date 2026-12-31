import pytest
from rle import decode, encode


@pytest.mark.parametrize(
    ("raw", "encoded"),
    [
        ("", ""),
        ("a", "1a"),
        ("aaabbc", "3a2b1c"),
        ("aaaaaaaaaaaa", "12a"),
        ("a" * 105 + "bb", "105a2b"),
    ],
)
def test_encode(raw: str, encoded: str) -> None:
    assert encode(raw) == encoded


@pytest.mark.parametrize("raw", ["abc1", "1abc", "a1b"])
def test_encode_rejects_digits(raw: str) -> None:
    with pytest.raises(ValueError):
        encode(raw)


@pytest.mark.parametrize(
    ("encoded", "raw"),
    [
        ("", ""),
        ("1a", "a"),
        ("3a2b1c", "aaabbc"),
        ("12a", "aaaaaaaaaaaa"),
        ("03a", "aaa"),
    ],
)
def test_decode(encoded: str, raw: str) -> None:
    assert decode(encoded) == raw


@pytest.mark.parametrize("bad", ["0a", "a", "3", "2a3"])
def test_decode_invalid(bad: str) -> None:
    with pytest.raises(ValueError):
        decode(bad)


def test_round_trip() -> None:
    text = "Hello,   world!!  --  zzzzzzzzzzzz"
    assert decode(encode(text)) == text
