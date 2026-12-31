"""Unit tests for coding_agent.logtext."""

from coding_agent.logtext import MAX_LOG_CHARS, safe_log_text


def test_normal_text_unchanged() -> None:
    assert safe_log_text("tool_name ok") == "tool_name ok"


def test_empty_string() -> None:
    assert safe_log_text("") == ""


def test_removes_control_characters() -> None:
    assert safe_log_text("a\x00b\x07c\x1bd\x7fe") == "abcde"


def test_removes_zero_width_characters() -> None:
    assert safe_log_text("foo\u200bbar\ufeff") == "foobar"


def test_removes_bidi_override() -> None:
    assert safe_log_text("file\u202eexe.py") == "fileexe.py"


def test_removes_private_use_and_surrogate_characters() -> None:
    assert safe_log_text("a\ue000b\ud800c") == "abc"


def test_over_length_bounded() -> None:
    result = safe_log_text("a" * (MAX_LOG_CHARS + 50))
    assert len(result) == MAX_LOG_CHARS


def test_newline_stays_on_one_line() -> None:
    result = safe_log_text("bad_name\ninjected_log_line\r\nanother")
    assert "\n" not in result
    assert "\r" not in result
    assert result == "bad_name injected_log_line another"


def test_other_line_separators_become_spaces() -> None:
    assert safe_log_text("a\u2028b\u2029c\x85d\ve\tf") == "a b c d e f"
