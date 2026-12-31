"""Unit tests for coding_agent.tools._text."""

import re

import pytest

from coding_agent.tools._text import clean_text, truncate_head, truncate_middle


class TestCleanText:
    def test_normal_text_unchanged(self) -> None:
        assert clean_text("hello world") == "hello world"

    def test_empty_string(self) -> None:
        assert clean_text("") == ""

    def test_removes_control_characters(self) -> None:
        assert clean_text("a\x00b\x07c\x1bd\x7fe") == "abcde"

    def test_removes_zero_width_characters(self) -> None:
        assert clean_text("foo\u200bbar\u200cbaz\ufeff") == "foobarbaz"

    def test_removes_bidi_override(self) -> None:
        assert clean_text("file\u202eexe.py") == "fileexe.py"

    def test_removes_lone_surrogate(self) -> None:
        assert clean_text("ab\ud800cd") == "abcd"

    def test_crlf_becomes_lf(self) -> None:
        assert clean_text("line1\r\nline2\r\n") == "line1\nline2\n"

    def test_indented_python_unchanged(self) -> None:
        code = "def f():\n\treturn 1\n    # four spaces\n"
        assert clean_text(code) == code

    def test_surrounding_whitespace_unchanged(self) -> None:
        code = "    x = 1   \n\n\n\ty  "
        assert clean_text(code) == code

    def test_removes_private_use_characters(self) -> None:
        assert clean_text("a\ue000b") == "ab"


class TestTruncateHead:
    def test_under_limit_unchanged(self) -> None:
        assert truncate_head("abc", 10) == "abc"

    def test_at_limit_unchanged(self) -> None:
        assert truncate_head("abcde", 5) == "abcde"

    def test_over_limit_length_and_count(self) -> None:
        text = "0123456789" * 10  # 100 chars
        result = truncate_head(text, 50)
        assert len(result) == 50
        match = re.search(r"\.\.\. \[truncated, (\d+) more characters\]$", result)
        assert match is not None
        removed = int(match.group(1))
        prefix = result[: match.start()]
        assert text.startswith(prefix)
        assert len(prefix) + removed == len(text)

    def test_digit_boundary(self) -> None:
        text = "x" * 120
        for limit in range(40, 70):
            result = truncate_head(text, limit)
            assert len(result) == limit
            match = re.search(r"\.\.\. \[truncated, (\d+) more characters\]$", result)
            assert match is not None
            removed = int(match.group(1))
            prefix = result[: match.start()]
            assert text.startswith(prefix)
            assert len(prefix) + removed == len(text)

    def test_exact_output(self) -> None:
        text = "0123456789" * 10
        assert truncate_head(text, 50) == text[:15] + "... [truncated, 85 more characters]"

    def test_smallest_limit(self) -> None:
        assert truncate_head("a" * 100, 36) == "a... [truncated, 99 more characters]"
        with pytest.raises(ValueError):
            truncate_head("a" * 100, 35)

    def test_too_small_raises(self) -> None:
        with pytest.raises(ValueError, match="at least 36"):
            truncate_head("a" * 100, 10)

    def test_zero_max_chars_raises(self) -> None:
        with pytest.raises(ValueError):
            truncate_head("a", 0)

    def test_marker_text_in_input_is_kept(self) -> None:
        marker = "... [truncated, 5 more characters]"
        text = f"head {marker} tail"
        assert truncate_head(text, len(text)) == text
        result = truncate_head(text + " extra padding" * 5, len(text) + 40)
        assert marker in result


class TestTruncateMiddle:
    def test_under_limit_unchanged(self) -> None:
        assert truncate_middle("abc", 10) == "abc"

    def test_at_limit_unchanged(self) -> None:
        assert truncate_middle("abcde", 5) == "abcde"

    def test_over_limit_length_and_count(self) -> None:
        text = "0123456789" * 10  # 100 chars
        result = truncate_middle(text, 60)
        assert len(result) == 60
        match = re.search(r"\n\.\.\. \[truncated, (\d+) characters\] \.\.\.\n", result)
        assert match is not None
        removed = int(match.group(1))
        head = result[: match.start()]
        tail = result[match.end() :]
        assert text.startswith(head)
        assert text.endswith(tail)
        assert len(head) + len(tail) + removed == len(text)

    def test_first_and_last_lines_present(self) -> None:
        lines = [f"line-{i:03d}" for i in range(50)]
        text = "\n".join(lines)
        result = truncate_middle(text, 80)
        assert "line-000" in result
        assert "line-049" in result

    def test_digit_boundary(self) -> None:
        text = "y" * 120
        for limit in range(40, 70):
            result = truncate_middle(text, limit)
            assert len(result) == limit
            match = re.search(r"\n\.\.\. \[truncated, (\d+) characters\] \.\.\.\n", result)
            assert match is not None
            removed = int(match.group(1))
            head = result[: match.start()]
            tail = result[match.end() :]
            assert text.startswith(head)
            assert text.endswith(tail)
            assert len(head) + len(tail) + removed == len(text)

    @pytest.mark.parametrize(("limit", "head", "tail"), [(60, 12, 12), (61, 13, 12)])
    def test_split_is_even(self, limit: int, head: int, tail: int) -> None:
        text = "a" * 50 + "b" * 50
        marker = f"\n... [truncated, {100 - head - tail} characters] ...\n"
        assert truncate_middle(text, limit) == "a" * head + marker + "b" * tail

    def test_smallest_limit(self) -> None:
        marker = "\n... [truncated, 99 characters] ...\n"
        assert truncate_middle("a" * 100, 37) == "a" + marker
        assert truncate_middle("a" * 99, 36) == marker
        with pytest.raises(ValueError):
            truncate_middle("a" * 100, 36)

    def test_too_small_raises(self) -> None:
        with pytest.raises(ValueError, match="at least 37"):
            truncate_middle("a" * 100, 10)

    def test_zero_max_chars_raises(self) -> None:
        with pytest.raises(ValueError):
            truncate_middle("a", 0)

    def test_marker_text_in_input_is_kept(self) -> None:
        marker = "... [truncated, 5 characters] ..."
        result = truncate_middle(marker + "x" * 200, 120)
        assert len(result) == 120
        assert result.startswith(marker)
