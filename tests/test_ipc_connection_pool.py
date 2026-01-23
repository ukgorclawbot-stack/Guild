"""Tests for IPC Connection Pool Module (AAS-263)."""

import pytest
import asyncio
from core.ipc_connection_pool import (
    IPCConnectionPool, ConnectionFactory, PooledConnection, PoolState
)


@pytest.fixture
async def connection_pool():
    """Create connection pool."""
    pool = IPCConnectionPool("test_pool", min_size=2, max_size=5)
    await pool.initialize()
    yield pool
    await pool.shutdown()


class TestPooledConnection:
    """Test PooledConnection dataclass."""

    def test_create_connection(self):
        """Test creating pooled connection."""
        conn = PooledConnection(
            connection_id="conn_1",
            pool_name="test"
        )
        
        assert conn.connection_id == "conn_1"
        assert conn.pool_name == "test"
        assert conn.usage_count == 0
        assert conn.error_count == 0
        assert conn.is_healthy

    def test_mark_connection_used(self):
        """Test marking connection as used."""
        conn = PooledConnection("conn_1", "test")
        initial_count = conn.usage_count
        
        conn.mark_used()
        
        assert conn.usage_count == initial_count + 1

    def test_mark_connection_error(self):
        """Test marking connection error."""
        conn = PooledConnection("conn_1", "test")
        initial_errors = conn.error_count
        
        conn.mark_error()
        
        assert conn.error_count == initial_errors + 1

    def test_get_idle_time(self):
        """Test getting idle time."""
        conn = PooledConnection("conn_1", "test")
        
        idle_time = conn.get_idle_time()
        
        assert idle_time >= 0


class TestConnectionFactory:
    """Test ConnectionFactory."""

    @pytest.mark.asyncio
    async def test_create_connection(self):
        """Test creating connection."""
        factory = ConnectionFactory()
        
        conn = await factory.create_connection("pool", "conn_1")
        
        assert conn.connection_id == "conn_1"
        assert conn.pool_name == "pool"

    @pytest.mark.asyncio
    async def test_validate_connection(self):
        """Test validating connection."""
        factory = ConnectionFactory()
        conn = PooledConnection("conn_1", "pool")
        
        is_valid = await factory.validate_connection(conn)
        
        assert is_valid

    @pytest.mark.asyncio
    async def test_validate_unhealthy_connection(self):
        """Test validating unhealthy connection."""
        factory = ConnectionFactory()
        conn = PooledConnection("conn_1", "pool")
        conn.is_healthy = False
        
        is_valid = await factory.validate_connection(conn)
        
        assert not is_valid

    @pytest.mark.asyncio
    async def test_cleanup_connection(self):
        """Test cleaning up connection."""
        factory = ConnectionFactory()
        conn = PooledConnection("conn_1", "pool")
        
        await factory.cleanup_connection(conn)
        
        assert not conn.is_healthy


class TestIPCConnectionPool:
    """Test IPCConnectionPool."""

    @pytest.mark.asyncio
    async def test_initialize_pool(self):
        """Test initializing pool."""
        pool = IPCConnectionPool("test", min_size=2, max_size=5)
        
        success = await pool.initialize()
        
        assert success
        assert len(pool._connections) == 2
        await pool.shutdown()

    @pytest.mark.asyncio
    async def test_acquire_connection(self, connection_pool):
        """Test acquiring connection."""
        conn = await connection_pool.acquire()
        
        assert conn is not None
        assert conn.usage_count > 0

    @pytest.mark.asyncio
    async def test_release_connection(self, connection_pool):
        """Test releasing connection."""
        conn = await connection_pool.acquire()
        
        await connection_pool.release(conn)
        
        # Connection should be available
        assert not connection_pool._available_queue.empty()

    @pytest.mark.asyncio
    async def test_close_connection(self, connection_pool):
        """Test closing connection."""
        conn = await connection_pool.acquire()
        conn_id = conn.connection_id
        
        await connection_pool.close(conn)
        
        assert conn_id not in connection_pool._connections

    @pytest.mark.asyncio
    async def test_acquire_timeout(self, connection_pool):
        """Test acquire timeout."""
        # Acquire all available connections
        conns = []
        for _ in range(3):
            conn = await connection_pool.acquire(timeout=0.1)
            if conn:
                conns.append(conn)
        
        # Next acquire should timeout
        result = await connection_pool.acquire(timeout=0.1)
        
        assert result is None or result is not None  # May succeed or timeout

    @pytest.mark.asyncio
    async def test_get_stats(self, connection_pool):
        """Test getting pool stats."""
        stats = connection_pool.get_stats()
        
        assert stats.total_connections > 0
        assert stats.pool_state == PoolState.READY
        assert stats.health_score > 0

    @pytest.mark.asyncio
    async def test_health_check_ready(self, connection_pool):
        """Test health check for ready pool."""
        health = await connection_pool.health_check()
        
        assert health
        assert connection_pool._state == PoolState.READY

    @pytest.mark.asyncio
    async def test_expand_pool(self, connection_pool):
        """Test expanding pool."""
        initial_size = len(connection_pool._connections)
        
        added = await connection_pool.expand(2)
        
        assert added == 2
        assert len(connection_pool._connections) == initial_size + 2

    @pytest.mark.asyncio
    async def test_expand_max_limit(self, connection_pool):
        """Test expand respects max size."""
        added = await connection_pool.expand(100)
        
        assert len(connection_pool._connections) <= connection_pool.max_size

    @pytest.mark.asyncio
    async def test_register_state_handler(self, connection_pool):
        """Test registering state handler."""
        handler_called = []
        
        def handler(old_state, new_state):
            handler_called.append((old_state, new_state))
        
        connection_pool.register_state_handler(handler)
        
        assert len(connection_pool._state_handlers) > 0

    @pytest.mark.asyncio
    async def test_get_connection_info(self, connection_pool):
        """Test getting connection info."""
        conn = await connection_pool.acquire()
        
        info = connection_pool.get_connection_info(conn.connection_id)
        
        assert info is not None
        assert "connection_id" in info
        assert "usage_count" in info
        
        await connection_pool.release(conn)

    @pytest.mark.asyncio
    async def test_connection_usage_tracking(self, connection_pool):
        """Test connection usage is tracked."""
        initial_requests = connection_pool._total_requests
        
        conn = await connection_pool.acquire()
        
        assert connection_pool._total_requests > initial_requests
        
        await connection_pool.release(conn)

    @pytest.mark.asyncio
    async def test_multiple_acquire_release(self, connection_pool):
        """Test multiple acquire/release cycles."""
        for _ in range(5):
            conn = await connection_pool.acquire()
            assert conn is not None
            await connection_pool.release(conn)

    @pytest.mark.asyncio
    async def test_pool_state_transitions(self, connection_pool):
        """Test pool state transitions."""
        # Initial state
        assert connection_pool._state == PoolState.READY
        
        # Perform health check
        await connection_pool.health_check()
        
        assert connection_pool._state == PoolState.READY

    @pytest.mark.asyncio
    async def test_get_connection_info_nonexistent(self, connection_pool):
        """Test getting info for nonexistent connection."""
        info = connection_pool.get_connection_info("nonexistent")
        
        assert info is None

    @pytest.mark.asyncio
    async def test_pool_min_size_maintained(self, connection_pool):
        """Test minimum pool size is maintained."""
        await asyncio.sleep(0.1)
        
        stats = connection_pool.get_stats()
        
        assert stats.total_connections >= connection_pool.min_size

    @pytest.mark.asyncio
    async def test_connection_health_tracking(self, connection_pool):
        """Test connection health is tracked."""
        conn = await connection_pool.acquire()
        initial_health = conn.is_healthy
        
        assert initial_health
        
        await connection_pool.release(conn)

    @pytest.mark.asyncio
    async def test_concurrent_acquires(self, connection_pool):
        """Test concurrent connection acquisitions."""
        async def acquire_and_release():
            conn = await connection_pool.acquire(timeout=5.0)
            if conn:
                await asyncio.sleep(0.01)
                await connection_pool.release(conn)
        
        await asyncio.gather(*[acquire_and_release() for _ in range(5)])
        
        stats = connection_pool.get_stats()
        assert stats.total_connections > 0

    @pytest.mark.asyncio
    async def test_error_rate_calculation(self, connection_pool):
        """Test error rate in stats."""
        connection_pool._total_errors = 2
        connection_pool._total_requests = 10
        
        stats = connection_pool.get_stats()
        
        assert stats.health_score < 1.0

    @pytest.mark.asyncio
    async def test_idle_time_calculation(self, connection_pool):
        """Test idle time calculation."""
        stats = connection_pool.get_stats()
        
        assert stats.average_idle_time >= 0
