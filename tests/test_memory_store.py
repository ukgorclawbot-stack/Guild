"""
Tests for MemoryStore - In-process key-value storage with durability features.

Track 1: Memory Substrate Foundation
Tests cover:
- Basic get/set/delete operations
- TTL expiration handling
- Snapshot/restore functionality
- LRU eviction
- Statistics tracking
"""

import pytest
import json
from datetime import datetime, timedelta, timezone
from kernel.hive.memory_store import MemoryStore, MemoryEntry, MemorySnapshot
from kernel.hive.exceptions import StateNotFound

pytestmark = pytest.mark.asyncio


# ==================== Basic Operations Tests ====================


class TestMemoryEntry:
    """Test MemoryEntry data structure."""

    def test_entry_creation(self):
        """Test creating a memory entry."""
        entry = MemoryEntry(key="test", value={"data": "value"})
        assert entry.key == "test"
        assert entry.value == {"data": "value"}
        assert entry.ttl_seconds is None
        assert entry.access_count == 0

    def test_entry_with_ttl(self):
        """Test entry with TTL."""
        entry = MemoryEntry(key="test", value="value", ttl_seconds=3600)
        assert entry.ttl_seconds == 3600
        assert not entry.is_expired

    def test_entry_expiration(self):
        """Test entry expiration check."""
        past = datetime.now(timezone.utc) - timedelta(seconds=10)
        entry = MemoryEntry(key="test", value="value", ttl_seconds=5, updated_at=past)
        assert entry.is_expired

    def test_entry_serialization(self):
        """Test entry serialization."""
        entry = MemoryEntry(key="test", value="value", ttl_seconds=3600)
        d = entry.to_dict()
        assert d["key"] == "test"
        assert d["value"] == "value"
        assert d["ttl_seconds"] == 3600

    def test_entry_deserialization(self):
        """Test entry deserialization."""
        d = {
            "key": "test",
            "value": {"data": "value"},
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "ttl_seconds": 3600,
            "access_count": 5,
        }
        entry = MemoryEntry.from_dict(d)
        assert entry.key == "test"
        assert entry.value == {"data": "value"}
        assert entry.access_count == 5


class TestMemoryStoreBasicOps:
    """Test basic memory store operations."""

    def test_set_and_get(self):
        """Test setting and getting a value."""
        store = MemoryStore()
        store.set("key1", "value1")
        assert store.get("key1") == "value1"

    def test_set_multiple_values(self):
        """Test setting multiple values."""
        store = MemoryStore()
        store.set("key1", "value1")
        store.set("key2", "value2")
        store.set("key3", "value3")
        assert store.get("key1") == "value1"
        assert store.get("key2") == "value2"
        assert store.get("key3") == "value3"

    def test_set_overwrites_existing(self):
        """Test that set overwrites existing value."""
        store = MemoryStore()
        store.set("key1", "old_value")
        store.set("key1", "new_value")
        assert store.get("key1") == "new_value"

    def test_get_nonexistent_key_raises(self):
        """Test that getting nonexistent key raises StateNotFound."""
        store = MemoryStore()
        with pytest.raises(StateNotFound):
            store.get("nonexistent")

    def test_get_or_default(self):
        """Test get_or_default method."""
        store = MemoryStore()
        store.set("key1", "value1")
        assert store.get_or_default("key1") == "value1"
        assert store.get_or_default("nonexistent") is None
        assert store.get_or_default("nonexistent", "default") == "default"

    def test_delete_existing_key(self):
        """Test deleting an existing key."""
        store = MemoryStore()
        store.set("key1", "value1")
        assert store.delete("key1") is True
        with pytest.raises(StateNotFound):
            store.get("key1")

    def test_delete_nonexistent_key(self):
        """Test deleting a nonexistent key returns False."""
        store = MemoryStore()
        assert store.delete("nonexistent") is False

    def test_exists_for_valid_key(self):
        """Test exists method for valid key."""
        store = MemoryStore()
        store.set("key1", "value1")
        assert store.exists("key1") is True

    def test_exists_for_missing_key(self):
        """Test exists method for missing key."""
        store = MemoryStore()
        assert store.exists("nonexistent") is False

    def test_clear_all_entries(self):
        """Test clearing all entries."""
        store = MemoryStore()
        store.set("key1", "value1")
        store.set("key2", "value2")
        store.clear()
        with pytest.raises(StateNotFound):
            store.get("key1")
        with pytest.raises(StateNotFound):
            store.get("key2")


# ==================== TTL and Expiration Tests ====================


class TestMemoryStoreTTL:
    """Test TTL and expiration handling."""

    def test_set_with_ttl(self):
        """Test setting value with TTL."""
        store = MemoryStore()
        store.set("key1", "value1", ttl_seconds=3600)
        assert store.get("key1") == "value1"

    def test_expired_entry_not_returned(self):
        """Test that expired entries are not returned."""
        store = MemoryStore()
        # Manually set entry with past timestamp
        entry = MemoryEntry(
            key="key1",
            value="value1",
            ttl_seconds=5,
            updated_at=datetime.now(timezone.utc) - timedelta(seconds=10),
        )
        store._entries["key1"] = entry
        with pytest.raises(StateNotFound):
            store.get("key1")

    def test_cleanup_expired_entries(self):
        """Test cleanup of expired entries."""
        store = MemoryStore()
        # Add expired entry
        entry = MemoryEntry(
            key="expired",
            value="value",
            ttl_seconds=5,
            updated_at=datetime.now(timezone.utc) - timedelta(seconds=10),
        )
        store._entries["expired"] = entry
        store._access_order.append("expired")

        # Add valid entry
        store.set("valid", "value")

        # Cleanup
        count = store.cleanup_expired()
        assert count == 1
        assert "expired" not in store._entries
        assert "valid" in store._entries

    def test_get_or_default_with_expired_entry(self):
        """Test get_or_default with expired entry."""
        store = MemoryStore()
        entry = MemoryEntry(
            key="expired",
            value="value",
            ttl_seconds=5,
            updated_at=datetime.now(timezone.utc) - timedelta(seconds=10),
        )
        store._entries["expired"] = entry
        result = store.get_or_default("expired", "default")
        assert result == "default"


# ==================== Snapshot and Restore Tests ====================


class TestMemoryStoreSnapshot:
    """Test snapshot and restore functionality."""

    def test_snapshot_creation(self):
        """Test creating a snapshot."""
        store = MemoryStore()
        store.set("key1", "value1")
        store.set("key2", "value2")

        snapshot = store.snapshot("snap1")
        assert snapshot.snapshot_id == "snap1"
        assert snapshot.entry_count == 2
        assert "key1" in snapshot.entries
        assert "key2" in snapshot.entries

    def test_snapshot_includes_metadata(self):
        """Test snapshot metadata."""
        store = MemoryStore()
        store.set("key1", "value1")
        snapshot = store.snapshot("snap1")
        assert snapshot.metadata["entry_count"] == 1
        assert snapshot.metadata["created_from_memory_node"] is True

    def test_snapshot_size_calculation(self):
        """Test snapshot size calculation."""
        store = MemoryStore()
        store.set("key1", "value1")
        snapshot = store.snapshot("snap1")
        assert snapshot.size_bytes > 0

    def test_restore_from_snapshot(self):
        """Test restoring from snapshot."""
        store1 = MemoryStore()
        store1.set("key1", "value1")
        store1.set("key2", "value2")
        snapshot = store1.snapshot("snap1")

        store2 = MemoryStore()
        store2.restore(snapshot)
        assert store2.get("key1") == "value1"
        assert store2.get("key2") == "value2"

    def test_restore_overwrites_existing(self):
        """Test that restore overwrites existing data."""
        store = MemoryStore()
        store.set("key1", "old_value")
        store.set("key3", "value3")

        snapshot = MemorySnapshot(
            snapshot_id="snap1",
            entries={
                "key1": {
                    "key": "key1",
                    "value": "new_value",
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                    "ttl_seconds": None,
                    "access_count": 0,
                },
            },
        )

        store.restore(snapshot)
        assert store.get("key1") == "new_value"
        with pytest.raises(StateNotFound):
            store.get("key3")

    def test_snapshot_serialization(self):
        """Test snapshot serialization."""
        store = MemoryStore()
        store.set("key1", "value1")
        snapshot = store.snapshot("snap1")

        d = snapshot.to_dict()
        assert d["snapshot_id"] == "snap1"
        assert "entries" in d
        assert "metadata" in d

    def test_snapshot_deserialization(self):
        """Test snapshot deserialization."""
        d = {
            "snapshot_id": "snap1",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "entries": {
                "key1": {
                    "key": "key1",
                    "value": "value1",
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                    "ttl_seconds": None,
                    "access_count": 0,
                }
            },
            "metadata": {"entry_count": 1},
        }
        snapshot = MemorySnapshot.from_dict(d)
        assert snapshot.snapshot_id == "snap1"
        assert snapshot.entry_count == 1


# ==================== LRU Eviction Tests ====================


class TestMemoryStoreLRU:
    """Test LRU eviction behavior."""

    def test_lru_eviction_by_count(self):
        """Test LRU eviction when max entries exceeded."""
        store = MemoryStore(max_entries=3)
        store.set("key1", "value1")
        store.set("key2", "value2")
        store.set("key3", "value3")
        store.set("key4", "value4")  # Should evict key1

        with pytest.raises(StateNotFound):
            store.get("key1")
        assert store.get("key4") == "value4"

    def test_lru_tracks_access_order(self):
        """Test that LRU tracks access order."""
        store = MemoryStore(max_entries=2)
        store.set("key1", "value1")
        store.set("key2", "value2")
        _ = store.get("key1")  # Access key1, making it more recent
        store.set("key3", "value3")  # Should evict key2

        assert store.get("key1") == "value1"
        with pytest.raises(StateNotFound):
            store.get("key2")
        assert store.get("key3") == "value3"

    def test_lru_eviction_by_size(self):
        """Test LRU eviction when size exceeded."""
        store = MemoryStore(max_size_mb=1)  # 1 MB limit
        # Add large entries (each ~10KB)
        entries_added = 0
        for i in range(200):
            try:
                store.set(f"key{i}", "x" * 10000)  # ~10KB each
                entries_added += 1
            except:
                break
        # With 1MB limit, should evict entries to stay under limit
        current_size = store._estimate_size_mb()
        assert current_size <= 1.2, f"Size {current_size} MB exceeds limit"


# ==================== Statistics Tests ====================


class TestMemoryStoreStatistics:
    """Test statistics tracking."""

    def test_get_stats_empty_store(self):
        """Test stats for empty store."""
        store = MemoryStore()
        stats = store.get_stats()
        assert stats["total_entries"] == 0
        assert stats["total_keys"] == 0
        assert stats["snapshot_count"] == 0

    def test_get_stats_with_entries(self):
        """Test stats with entries."""
        store = MemoryStore()
        store.set("key1", "value1")
        store.set("key2", "value2")

        stats = store.get_stats()
        assert stats["total_entries"] == 2
        assert stats["total_keys"] == 2
        assert stats["approximate_size_mb"] > 0

    def test_get_stats_oldest_entry_age(self):
        """Test oldest entry age in stats."""
        store = MemoryStore()
        store.set("key1", "value1")
        stats = store.get_stats()
        assert stats["oldest_entry_age_seconds"] >= 0

    def test_list_keys(self):
        """Test listing keys."""
        store = MemoryStore()
        store.set("key1", "value1")
        store.set("key2", "value2")
        store.set("other", "value3")

        keys = store.list_keys()
        assert len(keys) == 3
        assert "key1" in keys

    def test_list_keys_with_prefix(self):
        """Test listing keys with prefix filter."""
        store = MemoryStore()
        store.set("key1", "value1")
        store.set("key2", "value2")
        store.set("other", "value3")

        keys = store.list_keys(prefix="key")
        assert len(keys) == 2
        assert "key1" in keys
        assert "key2" in keys
        assert "other" not in keys


# ==================== Complex Scenarios ====================


class TestMemoryStoreComplexScenarios:
    """Test complex scenarios."""

    def test_set_get_update_delete_cycle(self):
        """Test full lifecycle of an entry."""
        store = MemoryStore()
        # Set
        store.set("key1", "value1")
        assert store.get("key1") == "value1"
        # Update
        store.set("key1", "value1_updated")
        assert store.get("key1") == "value1_updated"
        # Delete
        store.delete("key1")
        assert not store.exists("key1")

    def test_concurrent_operations_sequential(self):
        """Test multiple operations."""
        store = MemoryStore()
        # Simulate concurrent writes
        for i in range(100):
            store.set(f"key{i}", f"value{i}")
        # Verify all wrote correctly
        for i in range(100):
            assert store.get(f"key{i}") == f"value{i}"

    def test_large_value_storage(self):
        """Test storing large values."""
        store = MemoryStore()
        large_value = "x" * 1000000  # 1MB string
        store.set("large", large_value)
        assert store.get("large") == large_value

    def test_complex_value_types(self):
        """Test storing complex value types."""
        store = MemoryStore()
        # Dict
        store.set("dict", {"nested": {"data": [1, 2, 3]}})
        assert store.get("dict")["nested"]["data"] == [1, 2, 3]
        # List
        store.set("list", [1, 2, 3, {"key": "value"}])
        assert store.get("list")[3]["key"] == "value"

    def test_snapshot_after_expiration_cleanup(self):
        """Test snapshot after cleaning expired entries."""
        store = MemoryStore()
        store.set("valid", "value")
        # Add expired entry directly
        entry = MemoryEntry(
            key="expired",
            value="value",
            ttl_seconds=5,
            updated_at=datetime.now(timezone.utc) - timedelta(seconds=10),
        )
        store._entries["expired"] = entry

        snapshot = store.snapshot("snap1")
        assert snapshot.entry_count == 1  # Only valid entry
        assert "valid" in snapshot.entries


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
