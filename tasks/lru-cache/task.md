# LRU Cache

Implement `LRUCache` in `solution/lru.py`.

## Signatures

```python
class LRUCache:
    def __init__(self, capacity: int) -> None: ...
    def get(self, key: str) -> object | None: ...
    def put(self, key: str, value: object) -> None: ...
```

## Rules

- `capacity` must be a non-negative integer (`>= 0`). If `capacity < 0`, raise `ValueError`.
- If `capacity == 0`, `put` stores nothing and `get` always returns `None`.
- `get(key)` returns the stored value if `key` is present and marks `key` as most recently used; otherwise returns `None`.
- `put(key, value)` inserts or updates `key` with `value` and marks `key` as most recently used.
- Updating an existing `key` does not evict another entry.
- Inserting a new `key` when the cache is at capacity evicts the least recently used entry.
