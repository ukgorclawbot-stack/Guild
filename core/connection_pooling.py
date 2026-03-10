"""
Database connection pooling for efficient resource management.
Supports multiple database backends with async support.
"""

from enum import Enum
from typing import Optional, Dict, Any, List, Callable
from dataclasses import dataclass
import asyncio
from datetime import datetime
import logging
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)

logger = logging.getLogger(__name__)


class DatabaseType(Enum):
    """Supported database types."""

    POSTGRESQL = "postgresql"
    MYSQL = "mysql"
    SQLITE = "sqlite"
    MONGODB = "mongodb"
    REDIS = "redis"


@dataclass
class PoolConfig:
    """Database pool configuration."""

    min_size: int = 5
    max_size: int = 20
    timeout: float = 30.0
    echo_sql: bool = False
    idle_timeout: float = 300.0  # 5 minutes
    max_overflow: int = 10  # Extra connections beyond max_size
    pool_recycle: int = 3600  # Recycle connections after 1 hour


@dataclass
class PoolStatistics:
    """Statistics for connection pool."""

    total_connections: int = 0
    active_connections: int = 0
    idle_connections: int = 0
    waiting_requests: int = 0
    total_acquired: int = 0
    total_released: int = 0
    pool_size: int = 0
    overflow_size: int = 0


class PooledConnection:
    """Wrapper for pooled database connection."""

    def __init__(self, connection: Any, pool: "ConnectionPool"):
        self.connection = connection
        self.pool = pool
        self.created_at = datetime.now()
        self.last_used = datetime.now()
        self.in_use = False

    async def close(self):
        """Close underlying connection."""
        if hasattr(self.connection, "close"):
            if asyncio.iscoroutinefunction(self.connection.close):
                await self.connection.close()
            else:
                self.connection.close()

    def is_expired(self, max_age: int) -> bool:
        """Check if connection is expired."""
        age = (datetime.now() - self.created_at).total_seconds()
        return age > max_age

    def is_idle_too_long(self, idle_timeout: int) -> bool:
        """Check if connection has been idle too long."""
        idle_time = (datetime.now() - self.last_used).total_seconds()
        return idle_time > idle_timeout


class ConnectionPool:
    """Manages database connection pooling."""

    def __init__(self, config: PoolConfig, create_connection: Callable):
        self.config = config
        self.create_connection = create_connection
        self.connections: List[PooledConnection] = []
        self.waiting_queue: asyncio.Queue = asyncio.Queue()
        self.statistics = PoolStatistics()
        self._closed = False

    async def initialize(self):
        """Initialize pool with minimum connections."""
        for _ in range(self.config.min_size):
            try:
                conn = await self.create_connection()
                pooled = PooledConnection(conn, self)
                self.connections.append(pooled)
                self.statistics.total_connections += 1
            except Exception as e:
                logger.error(f"Failed to initialize pool connection: {e}")

    async def acquire(self) -> Any:
        """Acquire connection from pool."""
        if self._closed:
            raise RuntimeError("Pool is closed")

        # Try to get idle connection
        for conn in self.connections:
            if not conn.in_use:
                conn.in_use = True
                conn.last_used = datetime.now()
                self.statistics.active_connections += 1
                self.statistics.total_acquired += 1
                return conn.connection

        # Create new connection if under max size
        if len(self.connections) < self.config.max_size:
            try:
                conn = await self.create_connection()
                pooled = PooledConnection(conn, self)
                pooled.in_use = True
                self.connections.append(pooled)
                self.statistics.total_connections += 1
                self.statistics.active_connections += 1
                self.statistics.total_acquired += 1
                return conn
            except Exception as e:
                logger.error(f"Failed to create pool connection: {e}")

        # Wait for connection to become available
        self.statistics.waiting_requests += 1
        try:
            conn = await asyncio.wait_for(
                self.waiting_queue.get(), timeout=self.config.timeout
            )
            self.statistics.waiting_requests -= 1
            return conn
        except asyncio.TimeoutError:
            self.statistics.waiting_requests -= 1
            raise TimeoutError(
                f"Connection pool exhausted after {self.config.timeout}s"
            )

    async def release(self, connection: Any):
        """Release connection back to pool."""
        if self._closed:
            return

        # Find pooled connection
        for pooled in self.connections:
            if pooled.connection is connection:
                pooled.in_use = False
                pooled.last_used = datetime.now()
                self.statistics.active_connections -= 1
                self.statistics.total_released += 1

                # Notify waiting request
                if not self.waiting_queue.empty():
                    await self.waiting_queue.put(connection)
                break

    async def cleanup_idle(self):
        """Remove idle and expired connections."""
        to_remove = []

        for pooled in self.connections:
            if not pooled.in_use:
                if pooled.is_expired(self.config.pool_recycle):
                    to_remove.append(pooled)
                elif pooled.is_idle_too_long(int(self.config.idle_timeout)):
                    to_remove.append(pooled)

        for pooled in to_remove:
            await pooled.close()
            self.connections.remove(pooled)
            self.statistics.total_connections -= 1

    async def close(self):
        """Close all connections in pool."""
        self._closed = True
        for pooled in self.connections:
            await pooled.close()
        self.connections.clear()
        self.statistics = PoolStatistics()

    def get_statistics(self) -> PoolStatistics:
        """Get pool statistics."""
        self.statistics.pool_size = len([c for c in self.connections if not c.in_use])
        self.statistics.idle_connections = self.statistics.pool_size
        return self.statistics


class DatabaseConnectionManager(LifecycleStateMixin):
    """Manages multiple database connection pools."""

    def __init__(self):
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.pools: Dict[str, ConnectionPool] = {}
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        total_active = sum(pool.get_statistics().active_connections for pool in self.pools.values())
        total_waiting = sum(pool.get_statistics().waiting_requests for pool in self.pools.values())
        health_status = HealthStatus.DEGRADED if total_waiting > 0 else HealthStatus.HEALTHY
        payload = (
            StatusPayloadBuilder(service_name="DatabaseConnectionManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_metric("pool_count", len(self.pools))
            .with_metric("active_connections", total_active)
            .with_metric("waiting_requests", total_waiting)
            .build()
        )
        payload["type"] = "DatabaseConnectionManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        checks = {
            "pool_registry_accessible": isinstance(self.pools, dict),
            "all_pools_valid": all(isinstance(pool, ConnectionPool) for pool in self.pools.values()),
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message=f"DatabaseConnectionManager managing {len(self.pools)} pool(s)",
            checks=checks,
        )

    def register_pool(self, name: str, pool: ConnectionPool):
        """Register a connection pool."""
        self.pools[name] = pool

    async def get_connection(self, pool_name: str = "default") -> Any:
        """Get connection from named pool."""
        if pool_name not in self.pools:
            raise ValueError(f"Pool '{pool_name}' not registered")
        return await self.pools[pool_name].acquire()

    async def release_connection(self, connection: Any, pool_name: str = "default"):
        """Release connection back to pool."""
        if pool_name in self.pools:
            await self.pools[pool_name].release(connection)

    async def close_all(self):
        """Close all pools."""
        for pool in self.pools.values():
            await pool.close()

    def get_pool_stats(self, pool_name: str) -> Optional[PoolStatistics]:
        """Get statistics for a pool."""
        if pool_name in self.pools:
            return self.pools[pool_name].get_statistics()
        return None
