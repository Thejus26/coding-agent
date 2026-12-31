import pytest
from ledger import Ledger


def test_open_deposit_and_balance() -> None:
    ledger = Ledger()
    ledger.open_account("a", 100)
    ledger.deposit("a", 50)
    assert ledger.balance("a") == 150


def test_overdraft_refused_without_changing_balance() -> None:
    ledger = Ledger()
    ledger.open_account("a", 50)
    with pytest.raises(ValueError):
        ledger.withdraw("a", 60)
    assert ledger.balance("a") == 50


def test_transfer_success() -> None:
    ledger = Ledger()
    ledger.open_account("a", 100)
    ledger.open_account("b", 20)
    ledger.transfer("a", "b", 40)
    assert ledger.balance("a") == 60
    assert ledger.balance("b") == 60


def test_transfer_is_all_or_nothing_on_insufficient_funds() -> None:
    ledger = Ledger()
    ledger.open_account("a", 10)
    ledger.open_account("b", 20)
    with pytest.raises(ValueError):
        ledger.transfer("a", "b", 50)
    assert ledger.balance("a") == 10
    assert ledger.balance("b") == 20


def test_transfer_to_missing_account_does_not_debit() -> None:
    ledger = Ledger()
    ledger.open_account("a", 100)
    with pytest.raises(KeyError):
        ledger.transfer("a", "missing", 10)
    assert ledger.balance("a") == 100


def test_duplicate_account_and_self_transfer_raise() -> None:
    ledger = Ledger()
    ledger.open_account("a", 100)
    with pytest.raises(ValueError):
        ledger.open_account("a", 0)
    with pytest.raises(ValueError):
        ledger.transfer("a", "a", 10)


def test_withdraw_full_balance() -> None:
    ledger = Ledger()
    ledger.open_account("a", 50)
    ledger.withdraw("a", 50)
    assert ledger.balance("a") == 0


def test_negative_opening_balance_raises() -> None:
    ledger = Ledger()
    with pytest.raises(ValueError):
        ledger.open_account("a", -1)
    with pytest.raises(KeyError):
        ledger.balance("a")


def test_default_balance_is_zero() -> None:
    ledger = Ledger()
    ledger.open_account("a")
    assert ledger.balance("a") == 0


@pytest.mark.parametrize(
    ("method", "args"),
    [("balance", ()), ("deposit", (10,)), ("withdraw", (10,))],
)
def test_missing_account_raises_key_error(method: str, args: tuple[int, ...]) -> None:
    ledger = Ledger()
    with pytest.raises(KeyError):
        getattr(ledger, method)("missing", *args)


def test_transfer_from_missing_account_does_not_credit() -> None:
    ledger = Ledger()
    ledger.open_account("b", 5)
    with pytest.raises(KeyError):
        ledger.transfer("missing", "b", 1)
    assert ledger.balance("b") == 5


@pytest.mark.parametrize("amount", [0, -10])
def test_non_positive_amount_raises(amount: int) -> None:
    ledger = Ledger()
    ledger.open_account("a", 100)
    ledger.open_account("b", 100)
    with pytest.raises(ValueError):
        ledger.deposit("a", amount)
    with pytest.raises(ValueError):
        ledger.withdraw("a", amount)
    with pytest.raises(ValueError):
        ledger.transfer("a", "b", amount)
    assert ledger.balance("a") == 100
    assert ledger.balance("b") == 100
