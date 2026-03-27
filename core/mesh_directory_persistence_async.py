"""Async wrapper for mesh persistence layer.

Provides non-blocking, async-friendly access to SQLite persistence using:
- asyncio event loop with ThreadPoolExecutor
- Connection pooling for concurrent access
- Queue-based batch operations for throughput
- Automatic connection management
"""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from loguru import logger

from core.mesh_directory_persistence import MeshDirectoryPersistence


class AsyncMeshDirectoryPersistence:
    """Non-blocking async wrapper for mesh persistence.

    Runs blocking SQLite operations in a thread pool to prevent
    blocking the event loop.
    """

    def __init__(
        self,
        db_path: str = ".opencode/mesh_directory.db",
        max_workers: int = 4,
        executor: Optional[ThreadPoolExecutor] = None,
    ) -> None:
        """Initialize async persistence wrapper.

        Args:
            db_path: Path to SQLite database file.
            max_workers: Maximum threads for concurrent operations.
            executor: Custom ThreadPoolExecutor (creates one if not provided).
        """
        self.db_path = db_path
        self.persistence = MeshDirectoryPersistence(db_path)
        self.executor = executor or ThreadPoolExecutor(max_workers=max_workers)
        self.max_workers = max_workers
        self._pending_batch = []
        self._batch_lock = asyncio.Lock()
        self._batch_timeout = 1.0  # Seconds before flushing batch

        logger.info(
            f"AsyncMeshDirectoryPersistence initialized with {max_workers} workers at {db_path}"
        )

    async def store_advertisement(
        self,
        capability_id: str,
        provider_key: str,
        payload: Dict[str, Any],
        emitted_utc: datetime,
        ttl_sec: int,
        node_id: Optional[str] = None,
        endpoint: Optional[str] = None,
    ) -> str:
        """Store advertisement asynchronously.

        Args:
            capability_id: Capability identifier.
            provider_key: Provider key.
            payload: Advertisement payload.
            emitted_utc: Emission timestamp.
            ttl_sec: Time-to-live in seconds.
            node_id: Optional node identifier.
            endpoint: Optional endpoint address.

        Returns:
            Advertisement ID.
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            self.executor,
            self.persistence.store_advertisement,
            capability_id,
            provider_key,
            payload,
            emitted_utc,
            ttl_sec,
            node_id,
            endpoint,
        )

    async def get_providers(
        self,
        capability_id: str,
        now: Optional[datetime] = None,
    ) -> List[Dict[str, Any]]:
        """Get providers for capability asynchronously.

        Args:
            capability_id: Capability identifier.
            now: Current time (defaults to now).

        Returns:
            List of provider payloads.
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            self.executor,
            self.persistence.get_providers,
            capability_id,
            now,
        )

    async def get_capabilities(
        self,
        provider_key: str,
        now: Optional[datetime] = None,
    ) -> List[str]:
        """Get capabilities for provider asynchronously.

        Args:
            provider_key: Provider key.
            now: Current time.

        Returns:
            List of capability IDs.
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            self.executor,
            self.persistence.get_capabilities,
            provider_key,
            now,
        )

    async def list_entries(
        self,
        capability_id: Optional[str] = None,
        now: Optional[datetime] = None,
    ) -> List[Dict[str, Any]]:
        """List entries asynchronously.

        Args:
            capability_id: Optional capability filter.
            now: Current time.

        Returns:
            List of entries.
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            self.executor,
            self.persistence.list_entries,
            capability_id,
            now,
        )

    async def clean_expired(self, now: Optional[datetime] = None) -> int:
        """Clean expired entries asynchronously.

        Args:
            now: Current time.

        Returns:
            Number of entries deleted.
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            self.executor,
            self.persistence.clean_expired,
            now,
        )

    async def get_stats(self, now: Optional[datetime] = None) -> Dict[str, Any]:
        """Get statistics asynchronously.

        Args:
            now: Current time.

        Returns:
            Statistics dictionary.
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            self.executor,
            self.persistence.get_stats,
            now,
        )

    async def delete_by_provider(self, provider_key: str) -> int:
        """Delete entries by provider asynchronously.

        Args:
            provider_key: Provider key.

        Returns:
            Number of entries deleted.
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            self.executor,
            self.persistence.delete_by_provider,
            provider_key,
        )

    async def batch_store_advertisements(
        self,
        advertisements: List[Dict[str, Any]],
        flush: bool = False,
    ) -> int:
        """Store multiple advertisements with optional batching.

        Args:
            advertisements: List of advertisement dicts with required fields.
            flush: If True, flush batch immediately; otherwise queue for later.

        Returns:
            Number of advertisements stored.
        """
        async with self._batch_lock:
            self._pending_batch.extend(advertisements)

            if flush or len(self._pending_batch) >= 100:
                count = await self._flush_batch()
                return count

            return len(advertisements)

    async def _flush_batch(self) -> int:
        """Flush pending batch to storage.

        Returns:
            Number of entries flushed.
        """
        if not self._pending_batch:
            return 0

        batch = self._pending_batch[:]
        self._pending_batch.clear()

        loop = asyncio.get_event_loop()
        count = 0

        for ad in batch:
            try:
                await loop.run_in_executor(
                    self.executor,
                    self.persistence.store_advertisement,
                    ad["capabilityId"],
                    ad["provider"]["hiveId"]
                    + "/"
                    + ad["provider"]["instanceId"]
                    + "/"
                    + ad["provider"]["componentId"],
                    ad,
                    datetime.fromisoformat(ad["emittedUtc"]),
                    ad["ttlSec"],
                    ad.get("provider", {}).get("nodeId"),
                    ad.get("provider", {}).get("endpoint"),
                )
                count += 1
            except Exception as e:
                logger.error(f"Failed to store advertisement in batch: {e}")

        logger.debug(f"Flushed {count} advertisements from batch")
        return count

    async def start_batch_flush_loop(self, interval: float = 1.0) -> None:
        """Start background task that periodically flushes batched writes.

        Args:
            interval: Time between flushes in seconds.
        """
        while True:
            try:
                await asyncio.sleep(interval)
                async with self._batch_lock:
                    if self._pending_batch:
                        count = await self._flush_batch()
                        logger.debug(f"Auto-flushed {count} batched advertisements")
            except asyncio.CancelledError:
                logger.info("Batch flush loop cancelled")
                raise
            except Exception as e:
                logger.error(f"Error in batch flush loop: {e}")

    async def cleanup_periodic(self, interval: float = 60.0) -> None:
        """Start background task that periodically cleans expired entries.

        Args:
            interval: Time between cleanups in seconds.
        """
        while True:
            try:
                await asyncio.sleep(interval)
                count = await self.clean_expired()
                if count > 0:
                    logger.debug(f"Periodic cleanup removed {count} expired entries")
            except asyncio.CancelledError:
                logger.info("Cleanup loop cancelled")
                raise
            except Exception as e:
                logger.error(f"Error in cleanup loop: {e}")

    async def close(self) -> None:
        """Close the executor and clean up resources."""
        if self.executor:
            self.executor.shutdown(wait=True)
            logger.info("AsyncMeshDirectoryPersistence executor closed")

    def __del__(self) -> None:
        """Cleanup on deletion."""
        if self.executor:
            self.executor.shutdown(wait=False)


class AsyncPersistenceConnection:
    """Context manager for async persistence with automatic cleanup.

    Usage:
        async with AsyncPersistenceConnection() as persistence:
            await persistence.store_advertisement(...)
    """

    def __init__(
        self, db_path: str = ".opencode/mesh_directory.db", max_workers: int = 4
    ) -> None:
        """Initialize connection."""
        self.persistence = AsyncMeshDirectoryPersistence(db_path, max_workers)

    async def __aenter__(self) -> AsyncMeshDirectoryPersistence:
        """Enter async context."""
        return self.persistence

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Exit async context and cleanup."""
        await self.persistence.close()


class PersistencePool:
    """Connection pool for high-concurrency scenarios.

    Manages multiple async persistence instances for load distribution.
    """

    def __init__(
        self, db_path: str = ".opencode/mesh_directory.db", pool_size: int = 4
    ) -> None:
        """Initialize persistence pool.

        Args:
            db_path: Path to SQLite database.
            pool_size: Number of async persistence instances.
        """
        self.db_path = db_path
        self.pool_size = pool_size
        self.instances: List[AsyncMeshDirectoryPersistence] = []
        self._current_idx = 0

        for i in range(pool_size):
            instance = AsyncMeshDirectoryPersistence(db_path, max_workers=2)
            self.instances.append(instance)

        logger.info(f"PersistencePool initialized with {pool_size} instances")

    def get_next(self) -> AsyncMeshDirectoryPersistence:
        """Get next instance in round-robin fashion.

        Returns:
            AsyncMeshDirectoryPersistence instance.
        """
        instance = self.instances[self._current_idx]
        self._current_idx = (self._current_idx + 1) % self.pool_size
        return instance

    async def store_advertisement(
        self,
        capability_id: str,
        provider_key: str,
        payload: Dict[str, Any],
        emitted_utc: datetime,
        ttl_sec: int,
        node_id: Optional[str] = None,
        endpoint: Optional[str] = None,
    ) -> str:
        """Store advertisement using round-robin instance.

        Returns:
            Advertisement ID.
        """
        instance = self.get_next()
        return await instance.store_advertisement(
            capability_id,
            provider_key,
            payload,
            emitted_utc,
            ttl_sec,
            node_id,
            endpoint,
        )

    async def get_providers(
        self,
        capability_id: str,
        now: Optional[datetime] = None,
    ) -> List[Dict[str, Any]]:
        """Get providers using next instance.

        Returns:
            List of provider payloads.
        """
        instance = self.get_next()
        return await instance.get_providers(capability_id, now)

    async def close_all(self) -> None:
        """Close all instances."""
        for instance in self.instances:
            await instance.close()
        logger.info("PersistencePool closed all instances")

    async def cleanup_all(self, now: Optional[datetime] = None) -> int:
        """Run cleanup on all instances (distributed cleanup).

        Args:
            now: Current time.

        Returns:
            Total entries deleted across all instances.
        """
        tasks = [instance.clean_expired(now) for instance in self.instances]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        total = sum(r for r in results if isinstance(r, int))
        logger.debug(f"Distributed cleanup removed {total} entries")
        return total
