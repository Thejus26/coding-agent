import pytest
from roman import from_roman, to_roman


@pytest.mark.parametrize(
    ("value", "numeral"),
    [
        (1, "I"),
        (4, "IV"),
        (9, "IX"),
        (14, "XIV"),
        (42, "XLII"),
        (90, "XC"),
        (400, "CD"),
        (944, "CMXLIV"),
        (1999, "MCMXCIX"),
        (3999, "MMMCMXCIX"),
    ],
)
def test_to_roman_valid(value: int, numeral: str) -> None:
    assert to_roman(value) == numeral


@pytest.mark.parametrize("bad", [0, -1, 4000, True, False])
def test_to_roman_out_of_range(bad: int) -> None:
    with pytest.raises(ValueError):
        to_roman(bad)


@pytest.mark.parametrize(
    ("numeral", "value"),
    [
        ("III", 3),
        ("IV", 4),
        ("IX", 9),
        ("LVIII", 58),
        ("CMXLIV", 944),
        ("MCMXCIV", 1994),
        ("MMMCMXCIX", 3999),
    ],
)
def test_from_roman_valid(numeral: str, value: int) -> None:
    assert from_roman(numeral) == value


@pytest.mark.parametrize("bad", ["", "iv", "IIII", "VV", "IC", "MMMM", " IV", "X1", "IV ", "Iv", "VX"])
def test_from_roman_invalid(bad: str) -> None:
    with pytest.raises(ValueError):
        from_roman(bad)
