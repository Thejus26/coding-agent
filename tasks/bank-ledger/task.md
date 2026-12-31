# Bank Ledger

Implement `Ledger` in `solution/ledger.py`.

## Signatures

```python
class Ledger:
    def __init__(self) -> None: ...
    def open_account(self, account_id: str, balance: int = 0) -> None: ...
    def balance(self, account_id: str) -> int: ...
    def deposit(self, account_id: str, amount: int) -> None: ...
    def withdraw(self, account_id: str, amount: int) -> None: ...
    def transfer(self, from_id: str, to_id: str, amount: int) -> None: ...
```

## Rules

- Balances and amounts are integers (representing minor units such as cents).
- `open_account(account_id, balance=0)`:
  - Raises `ValueError` if `account_id` already exists or if `balance < 0`.
- `balance(account_id)`:
  - Raises `KeyError` if `account_id` does not exist.
- `deposit(account_id, amount)`:
  - Raises `KeyError` if `account_id` does not exist.
  - Raises `ValueError` if `amount <= 0`.
- `withdraw(account_id, amount)`:
  - Raises `KeyError` if `account_id` does not exist.
  - Raises `ValueError` if `amount <= 0` or if funds are insufficient (`balance < amount`).
- `transfer(from_id, to_id, amount)`:
  - Atomic (all-or-nothing): if any check fails, neither balance changes.
  - Raises `KeyError` if either account does not exist.
  - Raises `ValueError` if `amount <= 0`, if `from_id == to_id`, or if `from_id` has insufficient funds.
