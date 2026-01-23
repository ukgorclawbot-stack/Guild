"""Tests for IPC Heartbeat Protocol (AAS-266)."""

import pytest
import asyncio
from datetime import datetime
from core.ipc_heartbeat import (
    IPCHeartbeatProtocol, HeartbeatStatus, ConnectionHealth
)


class TestIPCHeartbeatProtocol:
    """Test IPCHeartbeatProtocol functionality."""

    @pytest.fixture
    def heartbeat_protocol(self):
        """Create heartbeat protocol instance."""
        return IPCHeartbeatProtocol(
            interval_seconds=0.1,
            timeout_seconds=1.0,
            max_missed=3
        )

    def test_register_connection(self, heartbeat_protocol):
        """Test registering a connection."""
        health = heartbeat_protocol.register_connection("conn1")
        
        assert health.connection_id == "conn1"
        assert health.status == HeartbeatStatus.HEALTHY
        assert health.heartbeat_count == 0

    def test_register_multiple_connections(self, heartbeat_protocol):
        """Test registering multiple connections."""
        heartbeat_protocol.register_connection("conn1")
        heartbeat_protocol.register_connection("conn2")
        heartbeat_protocol.register_connection("conn3")
        
        assert len(heartbeat_protocol._connections) == 3

    def test_get_connection_health(self, heartbeat_protocol):
        """Test getting connection health."""
        heartbeat_protocol.register_connection("conn1")
        health = heartbeat_protocol.get_connection_health("conn1")
        
        assert health is not None
        assert health.connection_id == "conn1"

    def test_get_all_health_status(self, heartbeat_protocol):
        """Test getting all health statuses."""
        heartbeat_protocol.register_connection("conn1")
        heartbeat_protocol.register_connection("conn2")
        
        statuses = heartbeat_protocol.get_all_health_status()
        
        assert "conn1" in statuses
        assert "conn2" in statuses

    def test_get_healthy_connections(self, heartbeat_protocol):
        """Test getting healthy connections."""
        heartbeat_protocol.register_connection("conn1")
        heartbeat_protocol.register_connection("conn2")
        
        healthy = heartbeat_protocol.get_healthy_connections()
        
        assert "conn1" in healthy or "conn2" in healthy

    def test_get_offline_connections(self, heartbeat_protocol):
        """Test getting offline connections."""
        heartbeat_protocol.register_connection("conn1")
        
        offline = heartbeat_protocol.get_offline_connections()
        
        assert len(offline) == 0 or "conn1" not in offline

    @pytest.mark.asyncio
    async def test_start_heartbeat_healthy(self, heartbeat_protocol):
        """Test heartbeat with healthy connection."""
        heartbeat_protocol.register_connection("conn1")
        
        async def healthy_heartbeat():
            return True
        
        # Start heartbeat task
        task = asyncio.create_task(
            heartbeat_protocol.start_heartbeat("conn1", healthy_heartbeat)
        )
        
        # Let it run for a bit
        await asyncio.sleep(0.3)
        
        # Check health
        health = heartbeat_protocol.get_connection_health("conn1")
        assert health.status == HeartbeatStatus.HEALTHY
        
        # Cleanup
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    @pytest.mark.asyncio
    async def test_start_heartbeat_timeout(self, heartbeat_protocol):
        """Test heartbeat with timeout."""
        heartbeat_protocol.register_connection("conn1")
        
        async def timeout_heartbeat():
            await asyncio.sleep(10)
            return True
        
        # Start heartbeat task
        task = asyncio.create_task(
            heartbeat_protocol.start_heartbeat("conn1", timeout_heartbeat)
        )
        
        # Let it run
        await asyncio.sleep(2.0)
        
        # Check health
        health = heartbeat_protocol.get_connection_health("conn1")
        assert health.missed_heartbeats > 0
        
        # Cleanup
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    def test_register_status_handler(self, heartbeat_protocol):
        """Test registering status handler."""
        called = []
        
        def handler(connection_id):
            called.append(connection_id)
        
        heartbeat_protocol.register_status_handler(HeartbeatStatus.OFFLINE, handler)
        
        assert HeartbeatStatus.OFFLINE in heartbeat_protocol._handlers

    def test_get_recent_metrics(self, heartbeat_protocol):
        """Test getting recent metrics."""
        heartbeat_protocol.register_connection("conn1")
        health = heartbeat_protocol.get_connection_health("conn1")
        
        metrics = heartbeat_protocol.get_recent_metrics("conn1", limit=10)
        
        assert isinstance(metrics, list)

    def test_get_connection_stats(self, heartbeat_protocol):
        """Test getting connection statistics."""
        heartbeat_protocol.register_connection("conn1")
        
        stats = heartbeat_protocol.get_connection_stats("conn1")
        
        assert stats is None or isinstance(stats, dict)

    def test_get_global_stats(self, heartbeat_protocol):
        """Test getting global statistics."""
        heartbeat_protocol.register_connection("conn1")
        heartbeat_protocol.register_connection("conn2")
        
        stats = heartbeat_protocol.get_global_stats()
        
        assert stats["total_connections"] == 2

    def test_global_stats_connection_counts(self, heartbeat_protocol):
        """Test global stats connection counts."""
        heartbeat_protocol.register_connection("conn1")
        heartbeat_protocol.register_connection("conn2")
        heartbeat_protocol.register_connection("conn3")
        
        stats = heartbeat_protocol.get_global_stats()
        
        assert stats["total_connections"] == 3
        assert stats["healthy_connections"] >= 0
        assert stats["offline_connections"] >= 0

    def test_clear_metrics_all(self, heartbeat_protocol):
        """Test clearing all metrics."""
        heartbeat_protocol.register_connection("conn1")
        
        cleared = heartbeat_protocol.clear_metrics()
        
        assert isinstance(cleared, int)

    def test_clear_metrics_specific_connection(self, heartbeat_protocol):
        """Test clearing metrics for specific connection."""
        heartbeat_protocol.register_connection("conn1")
        
        cleared = heartbeat_protocol.clear_metrics("conn1")
        
        assert isinstance(cleared, int)

    def test_heartbeat_interval_configuration(self):
        """Test heartbeat interval configuration."""
        protocol = IPCHeartbeatProtocol(
            interval_seconds=2.0,
            timeout_seconds=5.0,
            max_missed=2
        )
        
        assert protocol.interval_seconds == 2.0
        assert protocol.timeout_seconds == 5.0
        assert protocol.max_missed == 2

    def test_connection_metadata_at_creation(self, heartbeat_protocol):
        """Test connection metadata at creation."""
        health = heartbeat_protocol.register_connection("conn1", metadata={"type": "ipc"})
        
        assert health.created_at is not None

    def test_connection_health_properties(self, heartbeat_protocol):
        """Test connection health properties."""
        health = heartbeat_protocol.register_connection("conn1")
        
        assert health.connection_id == "conn1"
        assert health.heartbeat_count == 0
        assert health.missed_heartbeats == 0
        assert health.average_latency_ms == 0.0

    def test_get_metrics_nonexistent_connection(self, heartbeat_protocol):
        """Test getting metrics for nonexistent connection."""
        metrics = heartbeat_protocol.get_recent_metrics("nonexistent")
        
        assert metrics == []

    def test_get_stats_nonexistent_connection(self, heartbeat_protocol):
        """Test getting stats for nonexistent connection."""
        stats = heartbeat_protocol.get_connection_stats("nonexistent")
        
        assert stats is None

    def test_heartbeat_status_transitions(self, heartbeat_protocol):
        """Test heartbeat status transitions."""
        heartbeat_protocol.register_connection("conn1")
        health = heartbeat_protocol.get_connection_health("conn1")
        
        # Initial status should be healthy
        assert health.status == HeartbeatStatus.HEALTHY

    def test_multiple_connections_independent_health(self, heartbeat_protocol):
        """Test that multiple connections have independent health."""
        heartbeat_protocol.register_connection("conn1")
        heartbeat_protocol.register_connection("conn2")
        
        health1 = heartbeat_protocol.get_connection_health("conn1")
        health2 = heartbeat_protocol.get_connection_health("conn2")
        
        assert health1.connection_id != health2.connection_id

    def test_global_stats_totals(self, heartbeat_protocol):
        """Test global stats totals."""
        heartbeat_protocol.register_connection("conn1")
        heartbeat_protocol.register_connection("conn2")
        heartbeat_protocol.register_connection("conn3")
        
        stats = heartbeat_protocol.get_global_stats()
        
        assert "total_connections" in stats
        assert "healthy_connections" in stats
        assert "degraded_connections" in stats
        assert "offline_connections" in stats
        assert "total_heartbeats" in stats
        assert "total_missed" in stats

    def test_global_stats_average_latency(self, heartbeat_protocol):
        """Test global stats includes average latency."""
        heartbeat_protocol.register_connection("conn1")
        
        stats = heartbeat_protocol.get_global_stats()
        
        assert "global_average_latency_ms" in stats

    def test_connection_health_last_heartbeat(self, heartbeat_protocol):
        """Test connection health last_heartbeat field."""
        health = heartbeat_protocol.register_connection("conn1")
        
        assert health.last_heartbeat is None

    def test_connection_health_after_register(self, heartbeat_protocol):
        """Test connection health properties after registration."""
        health = heartbeat_protocol.register_connection("conn1")
        
        assert health.status == HeartbeatStatus.HEALTHY
        assert health.heartbeat_count == 0
        assert health.missed_heartbeats == 0
        assert health.metrics == []
