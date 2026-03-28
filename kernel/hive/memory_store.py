"""
MemoryStore - In-process key-value storage with snapshot/restore capability.

Provides:
- Get/Set/Delete operations
- TTL support (time-to-live for entries)
- Snapshot/Restore for durability
- LRU eviction with size bounds
- Statistics tracking
"""

import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, List
from .exceptions import StateNotFound


@dataclass
class MemoryEntry:
    """A single entry in the memory store."""

    key: str
    value: Any
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    ttl_seconds: Optional[int] = None
    access_count: int = 0

    @property
    def is_expired(self) -> bool:
        """Check if entry has expired based on TTL."""
        if self.ttl_seconds is None:
            return False
        expiry = self.updated_at + timedelta(seconds=self.ttl_seconds)
        return datetime.now(timezone.utc) > expiry

    def to_dict(self) -> Dict[str, Any]:
        """Serialize entry to dictionary."""
        return {
            "key": self.key,
            "value": self.value,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "ttl_seconds": self.ttl_seconds,
            "access_count": self.access_count,
        }

    @staticmethod
    def from_dict(d: Dict) -> "MemoryEntry":
        """Deserialize entry from dictionary."""
        return MemoryEntry(
            key=d["key"],
            value=d["value"],
            created_at=datetime.fromisoformat(d["created_at"]),
            updated_at=datetime.fromisoformat(d["updated_at"]),
            ttl_seconds=d.get("ttl_seconds"),
            access_count=d.get("access_count", 0),
        )


@dataclass
class MemorySnapshot:
    """A snapshot of memory store state at a point in time."""

    snapshot_id: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    entries: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def size_bytes(self) -> int:
        """Approximate size of snapshot in bytes."""
        return len(json.dumps(self.to_dict()).encode("utf-8"))

    @property
    def entry_count(self) -> int:
        """Number of entries in snapshot."""
        return len(self.entries)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize snapshot."""
        return {
            "snapshot_id": self.snapshot_id,
            "timestamp": self.timestamp.isoformat(),
            "entries": self.entries,
            "metadata": self.metadata,
        }

    @staticmethod
    def from_dict(d: Dict) -> "MemorySnapshot":
        """Deserialize snapshot."""
        return MemorySnapshot(
            snapshot_id=d["snapshot_id"],
            timestamp=datetime.fromisoformat(d["timestamp"]),
            entries=d.get("entries", {}),
            metadata=d.get("metadata", {}),
        )


class MemoryStore:
    """In-process key-value store with durability features."""

    def __init__(self, max_size_mb: int = 1024, max_entries: int = 100000):
        """
        Initialize memory store.

        Args:
            max_size_mb: Maximum total size in MB (for LRU eviction)
            max_entries: Maximum number of entries
        """
        self._entries: Dict[str, MemoryEntry] = {}
        self._max_size_mb = max_size_mb
        self._max_entries = max_entries
        self._access_order: List[str] = []  # For LRU tracking
        self._snapshots: Dict[str, MemorySnapshot] = {}

    def set(
        self, key: str, value: Any, ttl_seconds: Optional[int] = None
    ) -> MemoryEntry:
        """
        Set a value in the store.

        Args:
            key: Key to set
            value: Value to store (serializable)
            ttl_seconds: Optional time-to-live in seconds

        Returns:
            MemoryEntry that was set
        """
        # Remove expired entry if exists
        if key in self._entries and self._entries[key].is_expired:
            del self._entries[key]

        # Create/update entry
        if key in self._entries:
            entry = self._entries[key]
            entry.value = value
            entry.updated_at = datetime.now(timezone.utc)
            entry.ttl_seconds = ttl_seconds
        else:
            entry = MemoryEntry(key=key, value=value, ttl_seconds=ttl_seconds)
            self._entries[key] = entry

        # Update access order for LRU
        if key in self._access_order:
            self._access_order.remove(key)
        self._access_order.append(key)

        # Evict if needed
        self._evict_if_needed()

        return entry

    def get(self, key: str) -> Optional[Any]:
        """
        Get a value from the store.

        Args:
            key: Key to retrieve

        Returns:
            Value if found and not expired, None otherwise

        Raises:
            StateNotFound: If key not found
        """
        if key not in self._entries:
            raise StateNotFound(f"Key not found: {key}")

        entry = self._entries[key]
        if entry.is_expired:
            del self._entries[key]
            raise StateNotFound(f"Key expired: {key}")

        # Update access tracking
        entry.access_count += 1
        if key in self._access_order:
            self._access_order.remove(key)
        self._access_order.append(key)

        return entry.value

    def get_or_default(self, key: str, default: Any = None) -> Any:
        """
        Get a value, returning default if not found.

        Args:
            key: Key to retrieve
            default: Default value if not found

        Returns:
            Value or default
        """
        try:
            return self.get(key)
        except StateNotFound:
            return default

    def delete(self, key: str) -> bool:
        """
        Delete a value from the store.

        Args:
            key: Key to delete

        Returns:
            True if deleted, False if not found
        """
        if key in self._entries:
            del self._entries[key]
            if key in self._access_order:
                self._access_order.remove(key)
            return True
        return False

    def exists(self, key: str) -> bool:
        """Check if a key exists and is not expired."""
        if key not in self._entries:
            return False
        if self._entries[key].is_expired:
            del self._entries[key]
            return False
        return True

    def clear(self):
        """Clear all entries from the store."""
        self._entries.clear()
        self._access_order.clear()

    def snapshot(self, snapshot_id: str) -> MemorySnapshot:
        """
        Create a snapshot of current state.

        Args:
            snapshot_id: ID for the snapshot

        Returns:
            MemorySnapshot with current state
        """
        # Remove expired entries before snapshot
        self._cleanup_expired()

        # Create snapshot
        entries = {key: entry.to_dict() for key, entry in self._entries.items()}
        snapshot = MemorySnapshot(
            snapshot_id=snapshot_id,
            entries=entries,
            metadata={
                "entry_count": len(entries),
                "created_from_memory_node": True,
            },
        )

        # Store snapshot
        self._snapshots[snapshot_id] = snapshot
        return snapshot

    def restore(self, snapshot: MemorySnapshot):
        """
        Restore state from a snapshot.

        Args:
            snapshot: MemorySnapshot to restore from
        """
        self.clear()

        # Restore entries
        for key, entry_dict in snapshot.entries.items():
            entry = MemoryEntry.from_dict(entry_dict)
            self._entries[key] = entry
            self._access_order.append(key)

    def list_keys(self, prefix: str = "") -> List[str]:
        """
        List keys matching optional prefix.

        Args:
            prefix: Optional prefix filter

        Returns:
            List of matching keys (excluding expired)
        """
        self._cleanup_expired()
        if not prefix:
            return list(self._entries.keys())
        return [k for k in self._entries.keys() if k.startswith(prefix)]

    def get_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the store.

        Returns:
            Dictionary with stats
        """
        self._cleanup_expired()
        return {
            "total_entries": len(self._entries),
            "total_keys": len(set(self._entries.keys())),
            "max_size_mb": self._max_size_mb,
            "max_entries": self._max_entries,
            "approximate_size_mb": self._estimate_size_mb(),
            "snapshot_count": len(self._snapshots),
            "oldest_entry_age_seconds": self._get_oldest_age(),
        }

    def cleanup_expired(self) -> int:
        """
        Remove all expired entries.

        Returns:
            Number of entries removed
        """
        return self._cleanup_expired()

    # Private helper methods

    def _cleanup_expired(self) -> int:
        """Internal: Remove expired entries."""
        count = 0
        expired_keys = [k for k, v in self._entries.items() if v.is_expired]
        for key in expired_keys:
            del self._entries[key]
            if key in self._access_order:
                self._access_order.remove(key)
            count += 1
        return count

    def _estimate_size_mb(self) -> float:
        """Estimate total memory usage in MB."""
        total_bytes = sum(
            len(json.dumps(entry.to_dict()).encode("utf-8"))
            for entry in self._entries.values()
        )
        return total_bytes / (1024 * 1024)

    def _evict_if_needed(self):
        """Evict entries if size or count limits exceeded."""
        # Evict by entry count
        while len(self._entries) > self._max_entries:
            self._evict_lru()

        # Evict by size (estimate)
        while self._estimate_size_mb() > self._max_size_mb:
            self._evict_lru()

    def _evict_lru(self):
        """Evict least recently used entry."""
        if not self._access_order:
            return

        key = self._access_order.pop(0)
        if key in self._entries:
            del self._entries[key]

    def _get_oldest_age(self) -> int:
        """Get age of oldest entry in seconds."""
        if not self._entries:
            return 0
        oldest = min(self._entries.values(), key=lambda e: e.created_at)
        age = (datetime.now(timezone.utc) - oldest.created_at).total_seconds()
        return int(age)
