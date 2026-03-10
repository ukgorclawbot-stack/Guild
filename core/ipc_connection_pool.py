"""IPC Connection Pooling Module (AAS-263).

Manages pooled connections for efficient IPC communication with resource cleanup,
health tracking, and automatic recovery from connection failures.
"""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, List, Callable, Any
from loguru import logger
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


class PoolState(Enum):
    """Connection pool states."""

    READY = "ready"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    RECOVERING = "recovering"


@dataclass
class PooledConnection:
    """Represents a pooled connection."""

    connection_id: str
    pool_name: str
    created_at: datetime = field(default_factory=datetime.now)
    last_used: datetime = field(default_factory=datetime.now)
    usage_count: int = 0
    error_count: int = 0
    is_healthy: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)

    def mark_used(self) -> None:
        """Mark connection as used."""
        self.last_used = datetime.now()
        self.usage_count += 1

    def mark_error(self) -> None:
        """Mark connection error."""
        self.error_count += 1

    def get_idle_time(self) -> float:
        """Get idle time in seconds."""
        return (datetime.now() - self.last_used).total_seconds()


@dataclass
class PoolStats:
    """Statistics for connection pool."""

    total_connections: int
    active_connections: int
    idle_connections: int
    total_requests: int
    total_errors: int
    pool_state: PoolState
    uptime_seconds: float
    average_idle_time: float
    health_score: float


class ConnectionFactory:
    """Factory for creating connections."""

    async def create_connection(
        self, pool_name: str, connection_id: str
    ) -> PooledConnection:
        """Create a new connection."""
        return PooledConnection(connection_id=connection_id, pool_name=pool_name)

    async def validate_connection(self, conn: PooledConnection) -> bool:
        """Validate connection health."""
        return conn.is_healthy

    async def cleanup_connection(self, conn: PooledConnection) -> None:
        """Cleanup connection resources."""
        conn.is_healthy = False


class IPCConnectionPool:
    """Manages pooled IPC connections."""

    def __init__(
        self,
        pool_name: str,
        min_size: int = 2,
        max_size: int = 10,
        max_idle_time: float = 300.0,
        factory: Optional[ConnectionFactory] = None,
    ):
        """Initialize connection pool.

        Args:
            pool_name: Name of the pool
            min_size: Minimum connections to maintain
            max_size: Maximum connections allowed
            max_idle_time: Max time connection can be idle (seconds)
            factory: Connection factory instance
        """
        self.pool_name = pool_name
        self.min_size = min_size
        self.max_size = max_size
        self.max_idle_time = max_idle_time
        self.factory = factory or ConnectionFactory()

        self._connections: Dict[str, PooledConnection] = {}
        self._available_queue: asyncio.Queue = asyncio.Queue()
        self._state = PoolState.READY
        self._created_at = datetime.now()
        self._lock = asyncio.Lock()
        self._total_requests = 0
        self._total_errors = 0
        self._cleanup_task: Optional[asyncio.Task] = None
        self._state_handlers: List[Callable] = []

    async def initialize(self) -> bool:
        """Initialize pool with minimum connections."""
        try:
            for i in range(self.min_size):
                conn = await self.factory.create_connection(
                    self.pool_name, f"{self.pool_name}_conn_{i}"
                )
                self._connections[conn.connection_id] = conn
                await self._available_queue.put(conn)

            self._cleanup_task = asyncio.create_task(self._cleanup_idle_connections())
            logger.info(
                f"Connection pool '{self.pool_name}' initialized with {self.min_size} connections"
            )
            return True
        except Exception as e:
            logger.error(f"Failed to initialize pool: {e}")
            return False

    async def acquire(self, timeout: float = 30.0) -> Optional[PooledConnection]:
        """Acquire connection from pool."""
        try:
            conn = await asyncio.wait_for(self._available_queue.get(), timeout=timeout)

            # Validate connection
            if not await self.factory.validate_connection(conn):
                await self.factory.cleanup_connection(conn)
                # Try next connection
                return await self.acquire(timeout)

            conn.mark_used()
            self._total_requests += 1
            return conn
        except asyncio.TimeoutError:
            logger.warning(
                f"Connection acquisition timeout for pool '{self.pool_name}'"
            )
            self._state = PoolState.DEGRADED
            return None

    async def release(self, conn: PooledConnection) -> None:
        """Release connection back to pool."""
        if conn and conn.connection_id in self._connections:
            await self._available_queue.put(conn)

    async def close(self, conn: PooledConnection) -> None:
        """Close and remove connection from pool."""
        if conn and conn.connection_id in self._connections:
            await self.factory.cleanup_connection(conn)
            del self._connections[conn.connection_id]

    async def shutdown(self) -> None:
        """Shutdown entire pool."""
        if self._cleanup_task:
            self._cleanup_task.cancel()

        # Cleanup all connections
        for conn in list(self._connections.values()):
            await self.factory.cleanup_connection(conn)

        self._connections.clear()
        self._state = PoolState.UNHEALTHY
        logger.info(f"Connection pool '{self.pool_name}' shutdown complete")

    async def _cleanup_idle_connections(self) -> None:
        """Cleanup idle connections periodically."""
        try:
            while True:
                await asyncio.sleep(60)  # Check every 60 seconds

                async with self._lock:
                    now = datetime.now()
                    idle_conns = [
                        conn
                        for conn in self._connections.values()
                        if (now - conn.last_used).total_seconds() > self.max_idle_time
                        and len(self._connections) > self.min_size
                    ]

                    for conn in idle_conns:
                        await self.close(conn)
                        logger.debug(f"Removed idle connection {conn.connection_id}")
        except asyncio.CancelledError:
            pass

    def get_stats(self) -> PoolStats:
        """Get pool statistics."""
        active = 0
        idle = 0

        for conn in self._connections.values():
            if conn.get_idle_time() < 1.0:
                active += 1
            else:
                idle += 1

        total_idle = sum(conn.get_idle_time() for conn in self._connections.values())
        avg_idle = total_idle / len(self._connections) if self._connections else 0

        # Calculate health score
        health_score = 1.0
        if self._total_errors > 0:
            error_rate = self._total_errors / max(self._total_requests, 1)
            health_score = max(0.0, 1.0 - error_rate)

        return PoolStats(
            total_connections=len(self._connections),
            active_connections=active,
            idle_connections=idle,
            total_requests=self._total_requests,
            total_errors=self._total_errors,
            pool_state=self._state,
            uptime_seconds=(datetime.now() - self._created_at).total_seconds(),
            average_idle_time=avg_idle,
            health_score=health_score,
        )

    def available_count(self) -> int:
        """Return number of available connections in the pool."""
        return self._available_queue.qsize()

    async def health_check(self) -> bool:
        """Perform pool health check."""
        try:
            if not self._connections:
                self._state = PoolState.UNHEALTHY
                return False

            valid_connections = 0
            for conn in self._connections.values():
                if await self.factory.validate_connection(conn):
                    valid_connections += 1

            health_ratio = valid_connections / len(self._connections)

            if health_ratio >= 0.8:
                self._state = PoolState.READY
                return True
            elif health_ratio >= 0.5:
                self._state = PoolState.DEGRADED
                return True
            else:
                self._state = PoolState.UNHEALTHY
                return False
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            self._state = PoolState.UNHEALTHY
            return False

    async def expand(self, count: int = 1) -> int:
        """Expand pool with additional connections."""
        added = 0
        current_size = len(self._connections)

        for _ in range(count):
            if current_size + added >= self.max_size:
                break

            try:
                conn = await self.factory.create_connection(
                    self.pool_name, f"{self.pool_name}_conn_{current_size + added}"
                )
                self._connections[conn.connection_id] = conn
                await self._available_queue.put(conn)
                added += 1
            except Exception as e:
                logger.error(f"Failed to create connection: {e}")
                break

        logger.info(f"Pool '{self.pool_name}' expanded by {added} connections")
        return added

    def register_state_handler(self, handler: Callable) -> None:
        """Register handler for state changes."""
        self._state_handlers.append(handler)

    async def _notify_state_change(
        self, old_state: PoolState, new_state: PoolState
    ) -> None:
        """Notify handlers of state change."""
        for handler in self._state_handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler(old_state, new_state)
                else:
                    handler(old_state, new_state)
            except Exception as e:
                logger.error(f"State handler error: {e}")

    def get_connection_info(self, conn_id: str) -> Optional[Dict[str, Any]]:
        """Get information about a specific connection."""
        if conn_id in self._connections:
            conn = self._connections[conn_id]
            return {
                "connection_id": conn.connection_id,
                "created_at": conn.created_at.isoformat(),
                "last_used": conn.last_used.isoformat(),
                "usage_count": conn.usage_count,
                "error_count": conn.error_count,
                "is_healthy": conn.is_healthy,
                "idle_time": conn.get_idle_time(),
                "metadata": conn.metadata,
            }
        return None


class IPCConnectionPoolManager(LifecycleStateMixin):
    """Manage multiple IPC connection pools with simple load balancing."""

    def __init__(self) -> None:
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self._pools: Dict[str, IPCConnectionPool] = {}
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        total_available = sum(pool.available_count() for pool in self._pools.values())
        payload = (
            StatusPayloadBuilder(service_name="IPCConnectionPoolManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(
                HealthStatus.HEALTHY if len(self._pools) > 0 else HealthStatus.DEGRADED
            )
            .with_metric("pool_count", len(self._pools))
            .with_metric("available_connections", total_available)
            .build()
        )
        payload["type"] = "IPCConnectionPoolManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        checks = {
            "pool_registry_accessible": isinstance(self._pools, dict),
            "all_pools_valid": all(
                isinstance(pool, IPCConnectionPool) for pool in self._pools.values()
            ),
        }
        is_healthy = all(checks.values())
        status = HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY
        return HealthCheckResult(
            status=status,
            is_healthy=is_healthy,
            message=f"IPCConnectionPoolManager managing {len(self._pools)} pool(s)",
            checks=checks,
        )

    def register_pool(self, name: str, pool: IPCConnectionPool) -> None:
        """Register a pool by name."""
        self._pools[name] = pool

    def get_pool(self, name: str) -> Optional[IPCConnectionPool]:
        """Get a pool by name."""
        return self._pools.get(name)

    def pool_names(self) -> List[str]:
        """List registered pool names."""
        return list(self._pools.keys())

    def _select_pool(self) -> Optional[IPCConnectionPool]:
        if not self._pools:
            return None
        # Pick the pool with the most available connections.
        best_pool = max(self._pools.values(), key=lambda pool: pool.available_count())
        return best_pool

    async def acquire(
        self, pool_name: Optional[str] = None, timeout: float = 30.0
    ) -> Optional[PooledConnection]:
        """Acquire a connection from a specific pool or the best available pool."""
        pool = self._pools.get(pool_name) if pool_name else self._select_pool()
        if not pool:
            return None
        return await pool.acquire(timeout=timeout)

    async def release(self, pool_name: str, conn: PooledConnection) -> None:
        """Release a connection back to its pool."""
        pool = self._pools.get(pool_name)
        if pool:
            await pool.release(conn)

    def get_stats(self) -> Dict[str, PoolStats]:
        """Get statistics for all pools."""
        return {name: pool.get_stats() for name, pool in self._pools.items()}
