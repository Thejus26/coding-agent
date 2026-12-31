import pytest
from lru import LRUCache


def test_put_get_and_eviction() -> None:
    cache = LRUCache(2)
    cache.put("a", 1)
    cache.put("b", 2)
    assert cache.get("a") == 1
    cache.put("c", 3)
    assert cache.get("b") is None
    assert cache.get("a") == 1
    assert cache.get("c") == 3


def test_update_refreshes_recency_without_evicting() -> None:
    cache = LRUCache(2)
    cache.put("a", 1)
    cache.put("b", 2)
    cache.put("a", 10)
    cache.put("c", 3)
    assert cache.get("a") == 10
    assert cache.get("b") is None
    assert cache.get("c") == 3


def test_missing_key_returns_none() -> None:
    cache = LRUCache(2)
    assert cache.get("missing") is None


def test_zero_capacity() -> None:
    cache = LRUCache(0)
    cache.put("a", 1)
    assert cache.get("a") is None


def test_negative_capacity_raises() -> None:
    with pytest.raises(ValueError):
        LRUCache(-1)


def test_none_value_stored_and_refreshed() -> None:
    cache = LRUCache(2)
    cache.put("a", None)
    cache.put("b", 2)
    assert cache.get("a") is None
    cache.put("c", 3)
    assert cache.get("b") is None
    assert cache.get("c") == 3


def test_update_of_newest_key_does_not_evict() -> None:
    cache = LRUCache(2)
    cache.put("a", 1)
    cache.put("b", 2)
    cache.put("b", 20)
    assert cache.get("a") == 1
    assert cache.get("b") == 20
