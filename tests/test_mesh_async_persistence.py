"""Tests for async persistence layer.

Coverage:
- AsyncMeshDirectoryPersistence: Non-blocking operations
- AsyncPersistenceConnection: Context manager
- PersistencePool: Connection pooling
- Batch operations and background tasks
"""

import asyncio
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from core.mesh_directory_persistence_async import (
    AsyncMeshDirectoryPersistence,
    AsyncPersistenceConnection,
    PersistencePool,
)


class TestAsyncMeshDirectoryPersistence:
    """Test async persistence wrapper."""

    @pytest.mark.asyncio
    async def test_async_store_and_retrieve(self):
        """Test async store and retrieve operations."""
        with tempfile.TemporaryDirectory() as tmpdir:
            persistence = AsyncMeshDirectoryPersistence(str(Path(tmpdir) / "test.db"))

            try:
                now = datetime.now(timezone.utc)
                capability_id = "test-capability"
                provider_key = "hive1/instance1/component1"

                payload = {
                    "capabilityId": capability_id,
                    "provider": {"hiveId": "hive1"},
                    "transports": ["nats"],
                    "emittedUtc": now.isoformat(),
                    "ttlSec": 300,
                }

                # Store async
                ad_id = await persistence.store_advertisement(
                    capability_id=capability_id,
                    provider_key=provider_key,
                    payload=payload,
                    emitted_utc=now,
                    ttl_sec=300,
                )

                assert ad_id is not None

                # Retrieve async
                providers = await persistence.get_providers(capability_id, now)
                assert len(providers) == 1
            finally:
                await persistence.close()

    @pytest.mark.asyncio
    async def test_async_get_capabilities(self):
        """Test async get_capabilities."""
        with tempfile.TemporaryDirectory() as tmpdir:
            persistence = AsyncMeshDirectoryPersistence(str(Path(tmpdir) / "test.db"))

            try:
                now = datetime.now(timezone.utc)
                provider_key = "hive1/instance1/component1"

                # Store multiple capabilities
                for cap_id in ["cap1", "cap2", "cap3"]:
                    await persistence.store_advertisement(
                        capability_id=cap_id,
                        provider_key=provider_key,
                        payload={"capabilityId": cap_id},
                        emitted_utc=now,
                        ttl_sec=300,
                    )

                # Retrieve capabilities
                capabilities = await persistence.get_capabilities(provider_key, now)
                assert len(capabilities) == 3
                assert "cap1" in capabilities
            finally:
                await persistence.close()

    @pytest.mark.asyncio
    async def test_async_clean_expired(self):
        """Test async cleanup of expired entries."""
        with tempfile.TemporaryDirectory() as tmpdir:
            persistence = AsyncMeshDirectoryPersistence(str(Path(tmpdir) / "test.db"))

            try:
                now = datetime.now(timezone.utc)
                past = now - timedelta(seconds=100)

                # Store expired entry
                await persistence.store_advertisement(
                    capability_id="expired",
                    provider_key="hive1/instance1/component1",
                    payload={"capabilityId": "expired"},
                    emitted_utc=past,
                    ttl_sec=50,  # Expired
                )

                # Store valid entry
                await persistence.store_advertisement(
                    capability_id="valid",
                    provider_key="hive1/instance1/component1",
                    payload={"capabilityId": "valid"},
                    emitted_utc=now,
                    ttl_sec=300,
                )

                # Clean
                deleted = await persistence.clean_expired(now)
                assert deleted == 1
            finally:
                await persistence.close()

    @pytest.mark.asyncio
    async def test_async_get_stats(self):
        """Test async get_stats."""
        with tempfile.TemporaryDirectory() as tmpdir:
            persistence = AsyncMeshDirectoryPersistence(str(Path(tmpdir) / "test.db"))

            try:
                now = datetime.now(timezone.utc)

                # Store entries
                for i in range(5):
                    await persistence.store_advertisement(
                        capability_id=f"cap{i}",
                        provider_key=f"hive{i}/instance{i}/component{i}",
                        payload={"capabilityId": f"cap{i}"},
                        emitted_utc=now,
                        ttl_sec=300,
                    )

                stats = await persistence.get_stats(now)
                assert stats["valid_entries"] == 5
                assert stats["unique_capabilities"] == 5
                assert stats["unique_providers"] == 5
            finally:
                await persistence.close()

    @pytest.mark.asyncio
    async def test_async_concurrent_operations(self):
        """Test concurrent async operations."""
        with tempfile.TemporaryDirectory() as tmpdir:
            persistence = AsyncMeshDirectoryPersistence(
                str(Path(tmpdir) / "test.db"), max_workers=4
            )

            try:
                now = datetime.now(timezone.utc)

                # Store 10 advertisements concurrently
                tasks = []
                for i in range(10):
                    task = persistence.store_advertisement(
                        capability_id=f"cap{i}",
                        provider_key=f"hive{i}/instance{i}/component{i}",
                        payload={"capabilityId": f"cap{i}"},
                        emitted_utc=now,
                        ttl_sec=300,
                    )
                    tasks.append(task)

                results = await asyncio.gather(*tasks)
                assert len(results) == 10
                assert all(r is not None for r in results)
            finally:
                await persistence.close()

    @pytest.mark.asyncio
    async def test_batch_store_advertisements(self):
        """Test batch storage operations."""
        with tempfile.TemporaryDirectory() as tmpdir:
            persistence = AsyncMeshDirectoryPersistence(str(Path(tmpdir) / "test.db"))

            try:
                now = datetime.now(timezone.utc)

                advertisements = [
                    {
                        "capabilityId": f"cap{i}",
                        "provider": {
                            "hiveId": f"hive{i}",
                            "instanceId": f"instance{i}",
                            "componentId": f"component{i}",
                        },
                        "emittedUtc": now.isoformat(),
                        "ttlSec": 300,
                    }
                    for i in range(10)
                ]

                # Batch store with flush
                count = await persistence.batch_store_advertisements(
                    advertisements, flush=True
                )

                assert count == 10

                # Verify stored
                stats = await persistence.get_stats(now)
                assert stats["valid_entries"] == 10
            finally:
                await persistence.close()


class TestAsyncPersistenceConnection:
    """Test context manager for async persistence."""

    @pytest.mark.asyncio
    async def test_context_manager(self):
        """Test context manager usage."""
        with tempfile.TemporaryDirectory() as tmpdir:
            async with AsyncPersistenceConnection(
                str(Path(tmpdir) / "test.db")
            ) as persistence:
                now = datetime.now(timezone.utc)

                ad_id = await persistence.store_advertisement(
                    capability_id="test",
                    provider_key="hive1/instance1/component1",
                    payload={"capabilityId": "test"},
                    emitted_utc=now,
                    ttl_sec=300,
                )

                assert ad_id is not None

    @pytest.mark.asyncio
    async def test_context_manager_cleanup(self):
        """Test that context manager cleans up executor."""
        with tempfile.TemporaryDirectory() as tmpdir:
            async with AsyncPersistenceConnection(
                str(Path(tmpdir) / "test.db")
            ) as persistence:
                executor = persistence.executor
                assert not executor._shutdown

            # After context, executor should be shutdown
            assert executor._shutdown


class TestPersistencePool:
    """Test connection pooling."""

    @pytest.mark.asyncio
    async def test_pool_creation(self):
        """Test pool initialization."""
        with tempfile.TemporaryDirectory() as tmpdir:
            pool = PersistencePool(str(Path(tmpdir) / "test.db"), pool_size=3)

            try:
                assert len(pool.instances) == 3
            finally:
                await pool.close_all()

    @pytest.mark.asyncio
    async def test_pool_round_robin(self):
        """Test round-robin instance selection."""
        with tempfile.TemporaryDirectory() as tmpdir:
            pool = PersistencePool(str(Path(tmpdir) / "test.db"), pool_size=3)

            try:
                # Get instances in round-robin order
                inst1 = pool.get_next()
                inst2 = pool.get_next()
                inst3 = pool.get_next()
                inst4 = pool.get_next()  # Should wrap around

                assert inst1 is pool.instances[0]
                assert inst2 is pool.instances[1]
                assert inst3 is pool.instances[2]
                assert inst4 is pool.instances[0]  # Wrapped
            finally:
                await pool.close_all()

    @pytest.mark.asyncio
    async def test_pool_concurrent_storage(self):
        """Test concurrent storage through pool."""
        with tempfile.TemporaryDirectory() as tmpdir:
            pool = PersistencePool(str(Path(tmpdir) / "test.db"), pool_size=2)

            try:
                now = datetime.now(timezone.utc)

                # Store concurrently through pool
                tasks = []
                for i in range(10):
                    task = pool.store_advertisement(
                        capability_id=f"cap{i}",
                        provider_key=f"hive{i}/instance{i}/component{i}",
                        payload={"capabilityId": f"cap{i}"},
                        emitted_utc=now,
                        ttl_sec=300,
                    )
                    tasks.append(task)

                results = await asyncio.gather(*tasks)
                assert len(results) == 10
            finally:
                await pool.close_all()

    @pytest.mark.asyncio
    async def test_pool_distributed_cleanup(self):
        """Test distributed cleanup across pool."""
        with tempfile.TemporaryDirectory() as tmpdir:
            pool = PersistencePool(str(Path(tmpdir) / "test.db"), pool_size=2)

            try:
                now = datetime.now(timezone.utc)
                past = now - timedelta(seconds=100)

                # Store expired entries
                for i in range(4):
                    await pool.store_advertisement(
                        capability_id=f"expired{i}",
                        provider_key=f"hive{i}/instance{i}/component{i}",
                        payload={"capabilityId": f"expired{i}"},
                        emitted_utc=past,
                        ttl_sec=50,  # Expired
                    )

                # Distributed cleanup
                total_deleted = await pool.cleanup_all(now)
                assert total_deleted == 4
            finally:
                await pool.close_all()


class TestBackgroundTasks:
    """Test background flush and cleanup loops."""

    @pytest.mark.asyncio
    async def test_batch_flush_loop(self):
        """Test background batch flush."""
        with tempfile.TemporaryDirectory() as tmpdir:
            persistence = AsyncMeshDirectoryPersistence(str(Path(tmpdir) / "test.db"))

            try:
                now = datetime.now(timezone.utc)

                # Start flush loop
                flush_task = asyncio.create_task(
                    persistence.start_batch_flush_loop(interval=0.1)
                )

                # Queue batch
                advertisements = [
                    {
                        "capabilityId": f"cap{i}",
                        "provider": {
                            "hiveId": f"hive{i}",
                            "instanceId": f"instance{i}",
                            "componentId": f"component{i}",
                        },
                        "emittedUtc": now.isoformat(),
                        "ttlSec": 300,
                    }
                    for i in range(5)
                ]

                await persistence.batch_store_advertisements(
                    advertisements, flush=False
                )

                # Wait for auto-flush
                await asyncio.sleep(0.2)

                # Cancel task
                flush_task.cancel()
                try:
                    await flush_task
                except asyncio.CancelledError:
                    pass

                # Verify flushed
                stats = await persistence.get_stats(now)
                assert stats["valid_entries"] >= 5
            finally:
                await persistence.close()

    @pytest.mark.asyncio
    async def test_cleanup_loop(self):
        """Test background cleanup loop."""
        with tempfile.TemporaryDirectory() as tmpdir:
            persistence = AsyncMeshDirectoryPersistence(str(Path(tmpdir) / "test.db"))

            try:
                now = datetime.now(timezone.utc)
                past = now - timedelta(seconds=100)

                # Store expired entries
                for i in range(3):
                    await persistence.store_advertisement(
                        capability_id=f"expired{i}",
                        provider_key=f"hive{i}/instance{i}/component{i}",
                        payload={"capabilityId": f"expired{i}"},
                        emitted_utc=past,
                        ttl_sec=50,
                    )

                # Start cleanup loop
                cleanup_task = asyncio.create_task(
                    persistence.cleanup_periodic(interval=0.1)
                )

                # Wait for cleanup
                await asyncio.sleep(0.2)

                # Cancel task
                cleanup_task.cancel()
                try:
                    await cleanup_task
                except asyncio.CancelledError:
                    pass

                # Verify cleaned
                stats = await persistence.get_stats(now)
                assert stats["expired_entries"] == 0
            finally:
                await persistence.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
