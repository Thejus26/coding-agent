import pytest
from brackets import is_balanced


@pytest.mark.parametrize(
    "text",
    [
        "",
        "hello world",
        "()",
        "({[]})",
        "fn(a[0], {k: (1 + 2)})",
        "[]{}()",
    ],
)
def test_balanced(text: str) -> None:
    assert is_balanced(text) is True


@pytest.mark.parametrize(
    "text",
    [
        "(",
        ")",
        "(]",
        "([)]",
        "((())",
        "text { a [ b } ]",
    ],
)
def test_unbalanced(text: str) -> None:
    assert is_balanced(text) is False
