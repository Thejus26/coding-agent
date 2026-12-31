import ast
import builtins

import pytest
from calc import evaluate


@pytest.mark.parametrize(
    ("expr", "expected"),
    [
        ("1 + 2", 3.0),
        ("2 + 3 * 4", 14.0),
        ("(2 + 3) * 4", 20.0),
        ("10 - 3 - 2", 5.0),
        ("8 / 4 / 2", 1.0),
        ("-5 + 2", -3.0),
        ("-(2 + 3) * -2", 10.0),
        ("3.5 * 2", 7.0),
        ("+3", 3.0),
        ("--3", 3.0),
        ("2 - -+2", 4.0),
        (".5 + 3.", 3.5),
        ("(" * 50 + "1" + ")" * 50, 1.0),
    ],
)
def test_evaluate_valid(expr: str, expected: float) -> None:
    assert evaluate(expr) == pytest.approx(expected)


def test_division_by_zero() -> None:
    with pytest.raises(ZeroDivisionError):
        evaluate("10 / (2 - 2)")


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "1 +",
        "(1 + 2",
        "1 + 2)",
        "2 $ 3",
        "* 2",
        "1 * / 2",
        "()",
        "1 2",
        "1.2.3",
        ".",
        "\uff13 + 1",
    ],
)
def test_evaluate_invalid(bad: str) -> None:
    with pytest.raises(ValueError):
        evaluate(bad)


def test_does_not_use_eval(monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(*args: object, **kwargs: object) -> None:
        raise AssertionError("eval, exec and ast.literal_eval are not allowed")

    with monkeypatch.context() as patch:
        patch.setattr(builtins, "eval", forbidden)
        patch.setattr(builtins, "exec", forbidden)
        patch.setattr(ast, "literal_eval", forbidden)
        result = evaluate("2 * (3 + 4)")
    assert result == pytest.approx(14.0)
