"""Reference solution for bank-ledger."""


class Ledger:
    """Simple integer-balance account ledger."""

    def __init__(self) -> None:
        self._balances: dict[str, int] = {}

    def open_account(self, account_id: str, balance: int = 0) -> None:
        if account_id in self._balances:
            raise ValueError(f"Account already exists: {account_id}")
        if balance < 0:
            raise ValueError("Initial balance must be non-negative")
        self._balances[account_id] = balance

    def balance(self, account_id: str) -> int:
        return self._balances[account_id]

    def deposit(self, account_id: str, amount: int) -> None:
        if account_id not in self._balances:
            raise KeyError(account_id)
        if amount <= 0:
            raise ValueError("Deposit amount must be positive")
        self._balances[account_id] += amount

    def withdraw(self, account_id: str, amount: int) -> None:
        if account_id not in self._balances:
            raise KeyError(account_id)
        if amount <= 0:
            raise ValueError("Withdrawal amount must be positive")
        if self._balances[account_id] < amount:
            raise ValueError("Insufficient funds")
        self._balances[account_id] -= amount

    def transfer(self, from_id: str, to_id: str, amount: int) -> None:
        if from_id not in self._balances:
            raise KeyError(from_id)
        if to_id not in self._balances:
            raise KeyError(to_id)
        if from_id == to_id:
            raise ValueError("Cannot transfer to the same account")
        if amount <= 0:
            raise ValueError("Transfer amount must be positive")
        if self._balances[from_id] < amount:
            raise ValueError("Insufficient funds")
        self._balances[from_id] -= amount
        self._balances[to_id] += amount
