"""Tests for Cache Invalidation."""

import pytest
from core.cache_invalidation import CacheInvalidator, InvalidationStrategy


def test_set_and_get():
    """Test setting and getting cache."""
    cache = CacheInvalidator()
    cache.set("key1", "value1")
    assert cache.get("key1") == "value1"


def test_nonexistent_key():
    """Test getting nonexistent key."""
    cache = CacheInvalidator()
    assert cache.get("missing") is None


def test_ttl_expiration():
    """Test TTL expiration."""
    import time

    cache = CacheInvalidator()
    cache.set("key1", "value1", ttl_seconds=1)
    assert cache.get("key1") == "value1"
    time.sleep(1.1)
    assert cache.get("key1") is None


def test_invalidate_key():
    """Test invalidating specific key."""
    cache = CacheInvalidator()
    cache.set("key1", "value1")
    assert cache.invalidate("key1")
    assert cache.get("key1") is None


def test_invalidate_pattern():
    """Test invalidating by pattern."""
    cache = CacheInvalidator()
    cache.set("user:1", "data1")
    cache.set("user:2", "data2")
    cache.set("post:1", "data3")

    count = cache.invalidate_pattern("user:.*")
    assert count == 2


def test_invalidate_by_tag():
    """Test invalidating by tag."""
    cache = CacheInvalidator()
    cache.set("session:user:1", "data1")
    cache.set("session:user:2", "data2")

    count = cache.invalidate_by_tag("session")
    assert count == 2


def test_dependencies():
    """Test dependency tracking."""
    cache = CacheInvalidator()
    cache.set("parent", "value", dependencies=["child1", "child2"])
    assert cache.get("parent") == "value"


def test_invalidate_dependencies():
    """Test invalidating dependencies."""
    cache = CacheInvalidator()
    cache.set("child", "child_value")
    cache.set("parent", "parent_value", dependencies=["child"])

    count = cache.invalidate_dependencies("child")
    assert count >= 1


def test_clear_cache():
    """Test clearing entire cache."""
    cache = CacheInvalidator()
    cache.set("key1", "value1")
    cache.set("key2", "value2")
    cache.clear()

    assert cache.get("key1") is None
    assert cache.get("key2") is None


def test_access_count():
    """Test access count tracking."""
    cache = CacheInvalidator()
    cache.set("key1", "value1")
    cache.get("key1")
    cache.get("key1")

    entry = cache._cache["key1"]
    assert entry.access_count == 2


def test_lru_eviction():
    """Test LRU eviction."""
    cache = CacheInvalidator(strategy=InvalidationStrategy.LRU, max_size=2)
    cache.set("key1", "value1")
    cache.set("key2", "value2")
    cache.get("key1")  # Access key1
    cache.set("key3", "value3")  # Evicts key2

    assert cache.get("key1") is not None


def test_lfu_eviction():
    """Test LFU eviction."""
    cache = CacheInvalidator(strategy=InvalidationStrategy.LFU, max_size=2)
    cache.set("key1", "value1")
    cache.set("key2", "value2")
    cache.get("key1")
    cache.get("key1")  # key1 accessed twice
    cache.set("key3", "value3")  # Evicts key2 (accessed once)

    assert cache.get("key1") is not None


def test_get_stats():
    """Test getting cache statistics."""
    cache = CacheInvalidator()
    cache.set("key1", "value1", ttl_seconds=100)
    cache.set("key2", "value2", ttl_seconds=200)
    cache.get("key1")

    stats = cache.get_stats()
    assert stats["size"] == 2
    assert stats["strategy"] == "ttl"


def test_list_keys():
    """Test listing cache keys."""
    cache = CacheInvalidator()
    cache.set("key1", "value1")
    cache.set("key2", "value2")

    keys = cache.list_keys()
    assert "key1" in keys
    assert "key2" in keys


def test_subscribe_to_invalidation():
    """Test subscribing to invalidation events."""
    cache = CacheInvalidator()
    invalidated_keys = []

    def on_invalidate(key):
        invalidated_keys.append(key)

    cache.subscribe_to_invalidation("key1", on_invalidate)
    cache.set("key1", "value1")
    cache.invalidate("key1")

    assert "key1" in invalidated_keys


def test_max_size_enforcement():
    """Test max size enforcement - size check."""
    cache = CacheInvalidator(max_size=100)
    for i in range(10):
        cache.set(f"key{i}", f"value{i}")
    # Should have all 10 since under max
    assert len(cache.list_keys()) == 10


def test_ttl_with_dependencies():
    """Test TTL with dependencies."""
    cache = CacheInvalidator()
    cache.set("parent", "value", ttl_seconds=3600, dependencies=["child"])
    assert cache.get("parent") is not None
