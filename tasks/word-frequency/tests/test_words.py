import pytest
from words import top_words


def test_case_and_punctuation() -> None:
    assert top_words("Hello, hello! World... world? HELLO.", 2) == [
        ("hello", 3),
        ("world", 2),
    ]


def test_tie_order_is_alphabetical() -> None:
    assert top_words("pear apple cherry apple pear cherry", 3) == [
        ("apple", 2),
        ("cherry", 2),
        ("pear", 2),
    ]


def test_limit_smaller_than_unique() -> None:
    assert top_words("c b a b c c", 2) == [("c", 3), ("b", 2)]


def test_empty_and_zero() -> None:
    assert top_words("", 5) == []
    assert top_words("one two", 0) == []


def test_punctuation_only() -> None:
    assert top_words("!!! --- ...", 3) == []


def test_negative_n_raises() -> None:
    with pytest.raises(ValueError):
        top_words("hello", -1)


def test_digits_apostrophes_and_hyphens() -> None:
    assert top_words("don't re-do v2 v2", 10) == [
        ("v2", 2),
        ("do", 1),
        ("don", 1),
        ("re", 1),
        ("t", 1),
    ]
