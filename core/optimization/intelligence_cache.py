"""
Unified Intelligence Cache for AAS Optimization.

This module provides a shared cache system with adaptive TTL, predictive caching,
and intelligent memory management for AI/ML operations across AAS components.
"""

import asyncio
import hashlib
import json
import logging
import pickle
import time
import zlib
from collections import defaultdict, OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from threading import Lock, RLock
from typing import Any, Dict, List, Optional, Set, Tuple, Union, Callable
import weakref

from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)

logger = logging.getLogger(__name__)


@dataclass
class CacheEntry:
    """Represents a single cache entry with metadata."""

    key: str
    value: Any
    created_at: float
    last_accessed: float
    access_count: int = 0
    ttl: float = 3600.0  # Default 1 hour
    compressed: bool = False
    size_bytes: int = 0
    prediction_score: float = 0.0
    tags: Set[str] = field(default_factory=set)


@dataclass
class CacheStats:
    """Cache performance statistics."""

    hits: int = 0
    misses: int = 0
    evictions: int = 0
    compressions: int = 0
    predictions: int = 0
    memory_usage: int = 0
    entry_count: int = 0

    @property
    def hit_rate(self) -> float:
        """Calculate cache hit rate."""
        total = self.hits + self.misses
        return self.hits / total if total > 0 else 0.0


class AdaptiveTTLManager(LifecycleStateMixin):
    """Manages adaptive TTL based on access patterns."""

    def __init__(self):
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.access_patterns: Dict[str, List[float]] = defaultdict(list)
        self.base_ttl = 3600.0  # 1 hour
        self.min_ttl = 300.0  # 5 minutes
        self.max_ttl = 86400.0  # 24 hours
        self._lock = Lock()
        self._transition_state(LifecycleState.RUNNING)

    def get_status(self) -> Dict[str, Any]:
        return (
            StatusPayloadBuilder("AdaptiveTTLManager")
            .with_lifecycle_state(self._lifecycle_state)
            .with_health_status(HealthStatus.HEALTHY)
            .with_metrics({
                "tracked_keys": len(self.access_patterns),
                "base_ttl": self.base_ttl,
            })
            .build()
        )

    def health_check(self) -> HealthCheckResult:
        checks = {
            "lifecycle_running": self.is_running(),
            "patterns_dict_ok": isinstance(self.access_patterns, defaultdict),
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message="AdaptiveTTLManager operational",
            checks=checks,
        )

    def record_access(self, key: str) -> None:
        """Record an access for TTL adaptation."""
        with self._lock:
            now = time.time()
            self.access_patterns[key].append(now)
            # Keep only last 100 accesses
            if len(self.access_patterns[key]) > 100:
                self.access_patterns[key] = self.access_patterns[key][-100:]

    def calculate_adaptive_ttl(self, key: str) -> float:
        """Calculate adaptive TTL based on access patterns."""
        with self._lock:
            accesses = self.access_patterns.get(key, [])
            if len(accesses) < 2:
                return self.base_ttl

            # Calculate access frequency
            now = time.time()
            recent_accesses = [a for a in accesses if now - a < 3600]  # Last hour

            if len(recent_accesses) < 2:
                return self.base_ttl

            # Calculate average interval between accesses
            intervals = []
            for i in range(1, len(recent_accesses)):
                intervals.append(recent_accesses[i] - recent_accesses[i - 1])

            if not intervals:
                return self.base_ttl

            avg_interval = sum(intervals) / len(intervals)

            # Adaptive TTL: more frequent access = longer TTL
            if avg_interval < 60:  # Very frequent (< 1 minute)
                ttl = self.max_ttl
            elif avg_interval < 300:  # Frequent (< 5 minutes)
                ttl = self.base_ttl * 2
            elif avg_interval < 1800:  # Moderate (< 30 minutes)
                ttl = self.base_ttl
            else:  # Infrequent
                ttl = self.min_ttl

            return max(self.min_ttl, min(self.max_ttl, ttl))


class PredictiveCacheManager(LifecycleStateMixin):
    """Manages predictive caching based on usage patterns."""

    def __init__(self, cache_ref: "UnifiedIntelligenceCache"):
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.cache_ref = weakref.ref(cache_ref)
        self.usage_patterns: Dict[str, List[str]] = defaultdict(list)
        self.prediction_scores: Dict[str, float] = defaultdict(float)
        self._lock = Lock()
        self._transition_state(LifecycleState.RUNNING)

    def get_status(self) -> Dict[str, Any]:
        return (
            StatusPayloadBuilder("PredictiveCacheManager")
            .with_lifecycle_state(self._lifecycle_state)
            .with_health_status(HealthStatus.HEALTHY)
            .with_metrics({
                "tracked_patterns": len(self.usage_patterns),
                "prediction_scores": len(self.prediction_scores),
            })
            .build()
        )

    def health_check(self) -> HealthCheckResult:
        checks = {
            "lifecycle_running": self.is_running(),
            "patterns_dict_ok": isinstance(self.usage_patterns, defaultdict),
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message="PredictiveCacheManager operational",
            checks=checks,
        )

    def record_usage_pattern(self, key: str, related_keys: List[str]) -> None:
        """Record usage patterns for predictive caching."""
        with self._lock:
            self.usage_patterns[key].extend(related_keys)
            # Keep only recent patterns
            if len(self.usage_patterns[key]) > 50:
                self.usage_patterns[key] = self.usage_patterns[key][-50:]

    def predict_next_keys(self, current_key: str) -> List[str]:
        """Predict which keys might be accessed next."""
        with self._lock:
            patterns = self.usage_patterns.get(current_key, [])
            if not patterns:
                return []

            # Count frequency of related keys
            key_counts = defaultdict(int)
            for key in patterns:
                key_counts[key] += 1

            # Sort by frequency and return top predictions
            sorted_keys = sorted(key_counts.items(), key=lambda x: x[1], reverse=True)
            return [key for key, count in sorted_keys[:5] if count > 1]

    async def preload_predictions(
        self, current_key: str, loader_func: Callable
    ) -> None:
        """Preload predicted cache entries."""
        cache = self.cache_ref()
        if not cache:
            return

        predicted_keys = self.predict_next_keys(current_key)
        for key in predicted_keys:
            if not cache.has_key(key):
                try:
                    # Attempt to preload with lower priority
                    value = await loader_func(key)
                    if value is not None:
                        cache.set(key, value, prediction_score=0.8)
                        cache.stats.predictions += 1
                except Exception as e:
                    logger.debug(f"Predictive preload failed for {key}: {e}")


class MemoryManager(LifecycleStateMixin):
    """Manages cache memory usage and eviction policies."""

    def __init__(self, max_memory_mb: int = 512):
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.max_memory_bytes = max_memory_mb * 1024 * 1024
        self.compression_threshold = 1024  # Compress entries > 1KB
        self._lock = Lock()
        self._transition_state(LifecycleState.RUNNING)

    def get_status(self) -> Dict[str, Any]:
        return (
            StatusPayloadBuilder("MemoryManager")
            .with_lifecycle_state(self._lifecycle_state)
            .with_health_status(HealthStatus.HEALTHY)
            .with_metrics({
                "max_memory_mb": self.max_memory_bytes // (1024 * 1024),
                "compression_threshold": self.compression_threshold,
            })
            .build()
        )

    def health_check(self) -> HealthCheckResult:
        checks = {
            "lifecycle_running": self.is_running(),
            "memory_limit_valid": self.max_memory_bytes > 0,
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message="MemoryManager operational",
            checks=checks,
        )

    def should_compress(self, data: Any) -> bool:
        """Determine if data should be compressed."""
        try:
            size = len(pickle.dumps(data))
            return size > self.compression_threshold
        except Exception:
            return False

    def compress_data(self, data: Any) -> Tuple[bytes, bool]:
        """Compress data if beneficial."""
        try:
            pickled = pickle.dumps(data)
            if len(pickled) > self.compression_threshold:
                compressed = zlib.compress(pickled, level=6)
                if len(compressed) < len(pickled) * 0.8:  # Only if 20%+ reduction
                    return compressed, True
            return pickled, False
        except Exception as e:
            logger.warning(f"Compression failed: {e}")
            return pickle.dumps(data), False

    def decompress_data(self, data: bytes, compressed: bool) -> Any:
        """Decompress data if needed."""
        try:
            if compressed:
                decompressed = zlib.decompress(data)
                return pickle.loads(decompressed)
            else:
                return pickle.loads(data)
        except Exception as e:
            logger.error(f"Decompression failed: {e}")
            raise

    def calculate_size(self, data: Any) -> int:
        """Calculate approximate size of data in bytes."""
        try:
            return len(pickle.dumps(data))
        except Exception:
            return 1024  # Default estimate


class UnifiedIntelligenceCache:
    """
    Unified cache for AI/ML operations with adaptive TTL, predictive caching,
    and intelligent memory management.
    """

    def __init__(self, max_memory_mb: int = 512, enable_compression: bool = True):
        self.max_memory_mb = max_memory_mb
        self.enable_compression = enable_compression

        # Core storage
        self._cache: OrderedDict[str, CacheEntry] = OrderedDict()
        self._lock = RLock()

        # Management components
        self.ttl_manager = AdaptiveTTLManager()
        self.predictive_manager = PredictiveCacheManager(self)
        self.memory_manager = MemoryManager(max_memory_mb)

        # Statistics
        self.stats = CacheStats()

        # Background cleanup
        self._cleanup_task: Optional[asyncio.Task] = None
        self._start_cleanup_task()

    def _start_cleanup_task(self) -> None:
        """Start background cleanup task."""
        try:
            loop = asyncio.get_event_loop()
            if not loop.is_closed():
                self._cleanup_task = loop.create_task(self._cleanup_loop())
        except RuntimeError:
            # No event loop, cleanup will be manual
            pass

    async def _cleanup_loop(self) -> None:
        """Background cleanup of expired entries."""
        while True:
            try:
                await asyncio.sleep(60)  # Cleanup every minute
                self._cleanup_expired()
                self._enforce_memory_limits()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Cache cleanup error: {e}")

    def _cleanup_expired(self) -> None:
        """Remove expired cache entries."""
        with self._lock:
            now = time.time()
            expired_keys = []

            for key, entry in self._cache.items():
                if now - entry.created_at > entry.ttl:
                    expired_keys.append(key)

            for key in expired_keys:
                del self._cache[key]
                self.stats.evictions += 1

    def _enforce_memory_limits(self) -> None:
        """Enforce memory limits through LRU eviction."""
        with self._lock:
            current_memory = sum(entry.size_bytes for entry in self._cache.values())
            self.stats.memory_usage = current_memory

            if current_memory <= self.memory_manager.max_memory_bytes:
                return

            # Evict LRU entries until under limit
            while (
                current_memory > self.memory_manager.max_memory_bytes
                and len(self._cache) > 0
            ):
                # Find LRU entry (considering prediction scores)
                lru_key = None
                lru_score = float("inf")

                for key, entry in self._cache.items():
                    # Score based on last access time and prediction score
                    score = entry.last_accessed - (entry.prediction_score * 3600)
                    if score < lru_score:
                        lru_score = score
                        lru_key = key

                if lru_key:
                    entry = self._cache[lru_key]
                    current_memory -= entry.size_bytes
                    del self._cache[lru_key]
                    self.stats.evictions += 1

    def _generate_key(self, key: Union[str, Dict, List, Tuple]) -> str:
        """Generate a consistent cache key from various input types."""
        if isinstance(key, str):
            return key

        # Convert complex objects to consistent string representation
        try:
            if isinstance(key, (dict, list, tuple)):
                serialized = json.dumps(key, sort_keys=True, default=str)
            else:
                serialized = str(key)

            # Hash long keys for consistency
            if len(serialized) > 250:
                return hashlib.sha256(serialized.encode()).hexdigest()
            return serialized
        except Exception:
            return str(hash(str(key)))

    def set(
        self,
        key: Union[str, Dict, List, Tuple],
        value: Any,
        ttl: Optional[float] = None,
        tags: Optional[Set[str]] = None,
        prediction_score: float = 0.0,
    ) -> None:
        """Set a cache entry with optional TTL and tags."""
        cache_key = self._generate_key(key)

        with self._lock:
            # Calculate adaptive TTL if not provided
            if ttl is None:
                ttl = self.ttl_manager.calculate_adaptive_ttl(cache_key)

            # Compress data if enabled and beneficial
            compressed_data, is_compressed = (
                self.memory_manager.compress_data(value)
                if self.enable_compression
                else (pickle.dumps(value), False)
            )

            if is_compressed:
                self.stats.compressions += 1

            # Calculate size
            size_bytes = len(compressed_data)

            # Create cache entry
            now = time.time()
            entry = CacheEntry(
                key=cache_key,
                value=compressed_data,
                created_at=now,
                last_accessed=now,
                ttl=ttl,
                compressed=is_compressed,
                size_bytes=size_bytes,
                prediction_score=prediction_score,
                tags=tags or set(),
            )

            # Store in cache (LRU order)
            if cache_key in self._cache:
                del self._cache[cache_key]
            self._cache[cache_key] = entry

            # Update statistics
            self.stats.entry_count = len(self._cache)

            # Enforce memory limits
            self._enforce_memory_limits()

    def get(self, key: Union[str, Dict, List, Tuple], default: Any = None) -> Any:
        """Get a cache entry, returning default if not found or expired."""
        cache_key = self._generate_key(key)

        with self._lock:
            entry = self._cache.get(cache_key)

            if entry is None:
                self.stats.misses += 1
                return default

            # Check if expired
            now = time.time()
            if now - entry.created_at > entry.ttl:
                del self._cache[cache_key]
                self.stats.misses += 1
                self.stats.evictions += 1
                return default

            # Update access statistics
            entry.last_accessed = now
            entry.access_count += 1
            self.stats.hits += 1

            # Move to end (most recently used)
            self._cache.move_to_end(cache_key)

            # Record access for TTL adaptation
            self.ttl_manager.record_access(cache_key)

            # Decompress and return value
            try:
                return self.memory_manager.decompress_data(
                    entry.value, entry.compressed
                )
            except Exception as e:
                logger.error(f"Failed to decompress cache entry {cache_key}: {e}")
                del self._cache[cache_key]
                self.stats.misses += 1
                return default

    def has_key(self, key: Union[str, Dict, List, Tuple]) -> bool:
        """Check if key exists and is not expired."""
        cache_key = self._generate_key(key)

        with self._lock:
            entry = self._cache.get(cache_key)
            if entry is None:
                return False

            # Check if expired
            now = time.time()
            if now - entry.created_at > entry.ttl:
                del self._cache[cache_key]
                self.stats.evictions += 1
                return False

            return True

    def delete(self, key: Union[str, Dict, List, Tuple]) -> bool:
        """Delete a cache entry. Returns True if entry existed."""
        cache_key = self._generate_key(key)

        with self._lock:
            if cache_key in self._cache:
                del self._cache[cache_key]
                self.stats.entry_count = len(self._cache)
                return True
            return False

    def clear_by_tags(self, tags: Set[str]) -> int:
        """Clear all entries matching any of the provided tags."""
        with self._lock:
            keys_to_delete = []

            for key, entry in self._cache.items():
                if entry.tags.intersection(tags):
                    keys_to_delete.append(key)

            for key in keys_to_delete:
                del self._cache[key]

            self.stats.entry_count = len(self._cache)
            return len(keys_to_delete)

    def clear_all(self) -> None:
        """Clear all cache entries."""
        with self._lock:
            self._cache.clear()
            self.stats = CacheStats()

    def get_stats(self) -> CacheStats:
        """Get current cache statistics."""
        with self._lock:
            self.stats.entry_count = len(self._cache)
            self.stats.memory_usage = sum(
                entry.size_bytes for entry in self._cache.values()
            )
            return self.stats

    def get_cache_info(self) -> Dict[str, Any]:
        """Get detailed cache information."""
        with self._lock:
            stats = self.get_stats()

            return {
                "stats": {
                    "hits": stats.hits,
                    "misses": stats.misses,
                    "hit_rate": stats.hit_rate,
                    "evictions": stats.evictions,
                    "compressions": stats.compressions,
                    "predictions": stats.predictions,
                    "entry_count": stats.entry_count,
                    "memory_usage_mb": stats.memory_usage / (1024 * 1024),
                    "memory_limit_mb": self.max_memory_mb,
                },
                "configuration": {
                    "max_memory_mb": self.max_memory_mb,
                    "compression_enabled": self.enable_compression,
                    "compression_threshold": self.memory_manager.compression_threshold,
                },
                "ttl_settings": {
                    "base_ttl": self.ttl_manager.base_ttl,
                    "min_ttl": self.ttl_manager.min_ttl,
                    "max_ttl": self.ttl_manager.max_ttl,
                },
            }

    async def preload_related(
        self,
        key: Union[str, Dict, List, Tuple],
        loader_func: Callable,
        related_keys: Optional[List[str]] = None,
    ) -> None:
        """Preload related cache entries based on usage patterns."""
        cache_key = self._generate_key(key)

        # Record usage pattern if related keys provided
        if related_keys:
            self.predictive_manager.record_usage_pattern(cache_key, related_keys)

        # Trigger predictive preloading
        await self.predictive_manager.preload_predictions(cache_key, loader_func)

    def __del__(self):
        """Cleanup on destruction."""
        if self._cleanup_task and not self._cleanup_task.done():
            self._cleanup_task.cancel()


# Global cache instance
intelligence_cache = UnifiedIntelligenceCache()
