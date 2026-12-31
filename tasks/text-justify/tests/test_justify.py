import pytest
from justify import justify_text


def test_even_and_left_biased_spacing() -> None:
    text = "This is an example of text justification."
    assert justify_text(text, 16) == [
        "This    is    an",
        "example  of text",
        "justification.  ",
    ]


def test_last_line_is_left_aligned() -> None:
    text = "What must be acknowledgment shall be"
    assert justify_text(text, 16) == [
        "What   must   be",
        "acknowledgment  ",
        "shall be        ",
    ]


def test_word_longer_than_width_stays_on_own_line() -> None:
    assert justify_text("hi superlongword ok", 5) == [
        "hi   ",
        "superlongword",
        "ok   ",
    ]


def test_empty_text() -> None:
    assert justify_text("   ", 10) == []


def test_non_positive_width_raises() -> None:
    with pytest.raises(ValueError):
        justify_text("hello", 0)
    with pytest.raises(ValueError):
        justify_text("", 0)


def test_over_long_last_line_is_not_padded() -> None:
    assert justify_text("superlongword", 5) == ["superlongword"]


def test_leftover_spaces_go_to_leftmost_gaps() -> None:
    assert justify_text("aa bb cc dd eeeeeeeeee", 13) == [
        "aa  bb  cc dd",
        "eeeeeeeeee   ",
    ]
