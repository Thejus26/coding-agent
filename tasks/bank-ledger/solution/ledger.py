"""In-memory bank ledger."""


class Ledger:
    """Simple integer-balance account ledger."""

    def __init__(self) -> None:
        raise NotImplementedError

    def open_account(self, account_id: str, balance: int = 0) -> None:
        raise NotImplementedError

    def balance(self, account_id: str) -> int:
        raise NotImplementedError

    def deposit(self, account_id: str, amount: int) -> None:
        raise NotImplementedError

    def withdraw(self, account_id: str, amount: int) -> None:
        raise NotImplementedError

    def transfer(self, from_id: str, to_id: str, amount: int) -> None:
        raise NotImplementedError
