"""
Cache Invalidation - Manage cache lifecycle and invalidation.
"""

from typing import Any, Dict, List, Optional, Callable, Set
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import re


class InvalidationStrategy(Enum):
    """Cache invalidation strategy."""

    TTL = "ttl"
    LRU = "lru"
    LFU = "lfu"
    MANUAL = "manual"
    DEPENDENCY = "dependency"


@dataclass
class CacheEntry:
    """Single cache entry."""

    key: str
    value: Any
    created_at: datetime = field(default_factory=datetime.now)
    accessed_at: datetime = field(default_factory=datetime.now)
    accessed_seq: int = 0
    ttl_seconds: int = 3600
    access_count: int = 0
    dependencies: Set[str] = field(default_factory=set)

    def is_expired(self) -> bool:
        """Check if entry is expired."""
        if self.ttl_seconds <= 0:
            return False
        age = (datetime.now() - self.created_at).total_seconds()
        return age > self.ttl_seconds


class CacheInvalidator:
    """Manage cache invalidation."""

    def __init__(
        self,
        strategy: InvalidationStrategy = InvalidationStrategy.TTL,
        max_size: int = 1000,
    ):
        """Initialize cache invalidator."""
        self.strategy = strategy
        self.max_size = max_size
        self._cache: Dict[str, CacheEntry] = {}
        self._dependency_graph: Dict[str, Set[str]] = {}
        self._invalidation_listeners: Dict[str, List[Callable]] = {}
        self._access_counter = 0

    def _touch(self, entry: CacheEntry, count_access: bool = False) -> None:
        entry.accessed_at = datetime.now()
        self._access_counter += 1
        entry.accessed_seq = self._access_counter
        if count_access:
            entry.access_count += 1

    def set(
        self,
        key: str,
        value: Any,
        ttl_seconds: int = 3600,
        dependencies: Optional[List[str]] = None,
    ) -> None:
        """Set cache entry."""
        entry = CacheEntry(key=key, value=value, ttl_seconds=ttl_seconds)
        self._touch(entry)
        if dependencies:
            entry.dependencies = set(dependencies)
            for dep in dependencies:
                if dep not in self._dependency_graph:
                    self._dependency_graph[dep] = set()
                self._dependency_graph[dep].add(key)

        self._cache[key] = entry

        # Enforce max size
        if len(self._cache) > self.max_size:
            self._evict()

    def get(self, key: str) -> Optional[Any]:
        """Get cache entry."""
        if key in self._cache:
            entry = self._cache[key]
            if entry.is_expired():
                self._invalidate(key)
                return None

            self._touch(entry, count_access=True)
            return entry.value
        return None

    def invalidate(self, key: str) -> bool:
        """Invalidate specific cache entry."""
        if key in self._cache:
            self._invalidate(key)
            return True
        return False

    def invalidate_pattern(self, pattern: str) -> int:
        """Invalidate entries matching pattern."""
        regex = re.compile(pattern)
        keys_to_remove = [k for k in self._cache if regex.match(k)]
        for key in keys_to_remove:
            self._invalidate(key)
        return len(keys_to_remove)

    def invalidate_by_tag(self, tag: str) -> int:
        """Invalidate entries with specific tag."""
        keys_to_remove = [k for k in self._cache if tag in k]
        for key in keys_to_remove:
            self._invalidate(key)
        return len(keys_to_remove)

    def invalidate_dependencies(self, key: str) -> int:
        """Invalidate all dependencies of key."""
        if key not in self._dependency_graph:
            return 0

        count = 0
        dependents = self._dependency_graph[key].copy()
        for dependent in dependents:
            if dependent in self._cache:
                self._invalidate(dependent)
                count += 1
        return count

    def clear(self) -> None:
        """Clear entire cache."""
        self._cache.clear()
        self._dependency_graph.clear()

    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        total_accesses = sum(e.access_count for e in self._cache.values())
        avg_ttl = (
            sum(e.ttl_seconds for e in self._cache.values()) / len(self._cache)
            if self._cache
            else 0
        )

        return {
            "size": len(self._cache),
            "max_size": self.max_size,
            "strategy": self.strategy.value,
            "total_accesses": total_accesses,
            "avg_ttl": avg_ttl,
            "avg_access_count": total_accesses / len(self._cache) if self._cache else 0,
        }

    def subscribe_to_invalidation(self, key: str, callback: Callable) -> None:
        """Subscribe to invalidation events."""
        if key not in self._invalidation_listeners:
            self._invalidation_listeners[key] = []
        self._invalidation_listeners[key].append(callback)

    def unsubscribe_from_invalidation(self, key: str, callback: Callable) -> bool:
        """Unsubscribe from invalidation events."""
        if (
            key in self._invalidation_listeners
            and callback in self._invalidation_listeners[key]
        ):
            self._invalidation_listeners[key].remove(callback)
            return True
        return False

    def list_keys(self) -> List[str]:
        """List all cache keys."""
        return list(self._cache.keys())

    def _evict(self) -> None:
        """Evict entries based on strategy."""
        if self.strategy == InvalidationStrategy.LRU:
            self._evict_lru()
        elif self.strategy == InvalidationStrategy.LFU:
            self._evict_lfu()
        elif self.strategy == InvalidationStrategy.TTL:
            self._evict_expired()

    def _evict_lru(self) -> None:
        """Evict least recently used."""
        lru_key = min(self._cache.keys(), key=lambda k: self._cache[k].accessed_seq)
        self._invalidate(lru_key)

    def _evict_lfu(self) -> None:
        """Evict least frequently used."""
        lfu_key = min(self._cache.keys(), key=lambda k: self._cache[k].access_count)
        self._invalidate(lfu_key)

    def _evict_expired(self) -> None:
        """Evict expired entries."""
        expired = [k for k in self._cache if self._cache[k].is_expired()]
        for key in expired:
            self._invalidate(key)

    def _notify_listeners(self, key: str) -> None:
        """Notify listeners of invalidation."""
        if key in self._invalidation_listeners:
            for callback in self._invalidation_listeners[key]:
                try:
                    callback(key)
                except Exception:
                    pass

    def _invalidate(self, key: str) -> None:
        """Internal invalidate method."""
        if key in self._cache:
            del self._cache[key]
            self._notify_listeners(key)
