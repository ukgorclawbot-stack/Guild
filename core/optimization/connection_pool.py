"""
Connection Pool Manager for AAS optimization.

This module provides connection pooling and reuse for frequent API calls
as required by Requirements 1.3.
"""

import asyncio
import time
import threading
from dataclasses import dataclass
from typing import Dict, Any, Optional, List, Callable, Union
from collections import deque
from datetime import datetime, timezone
import aiohttp
import grpc

from core.optimization import diagnostic_logger, performance_monitor, config_manager
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


@dataclass
class ConnectionInfo:
    """Information about a pooled connection."""

    connection_id: str
    endpoint: str
    protocol: str  # 'http', 'grpc'
    created_at: float
    last_used: float
    use_count: int
    is_healthy: bool
    connection_object: Any


class ConnectionPool:
    """
    Manages reusable connections for optimized communication.

    Implements connection reuse as required by Requirements 1.3.
    """

    def __init__(self, pool_name: str, max_size: int = 20):
        self.pool_name = pool_name
        self.max_size = max_size

        # Connection storage
        self.connections: Dict[str, ConnectionInfo] = {}
        self.available_connections: deque = deque()
        self.in_use_connections: Dict[str, ConnectionInfo] = {}

        # Pool statistics
        self.total_created = 0
        self.total_reused = 0
        self.total_closed = 0

        # Thread safety
        self.lock = threading.RLock()

        # Health monitoring
        self.health_check_interval = 30.0  # seconds
        self.max_idle_time = 300.0  # 5 minutes
        self.health_check_task: Optional[asyncio.Task] = None

        # Configuration
        self._load_configuration()

    def _load_configuration(self):
        """Load pool configuration from config manager."""
        config = config_manager.get_configuration()

        # Update pool size from configuration
        for protocol_config in config.communication_protocols:
            if protocol_config.protocol_type in self.pool_name.lower():
                self.max_size = protocol_config.connection_pool_size
                break

    async def get_connection(
        self, endpoint: str, protocol: str = "http"
    ) -> Optional[ConnectionInfo]:
        """
        Get a connection from the pool, creating one if necessary.

        Implements connection reuse as required by Requirements 1.3.
        """
        operation_id = diagnostic_logger.log_operation_start(
            "connection_pool",
            "get_connection",
            {"endpoint": endpoint, "protocol": protocol, "pool": self.pool_name},
        )

        with self.lock:
            try:
                # Look for existing available connection
                connection_key = f"{protocol}://{endpoint}"

                # Check available connections
                for conn_id in list(self.available_connections):
                    if conn_id in self.connections:
                        conn = self.connections[conn_id]
                        if (
                            conn.endpoint == endpoint
                            and conn.protocol == protocol
                            and conn.is_healthy
                        ):
                            # Reuse existing connection
                            self.available_connections.remove(conn_id)
                            self.in_use_connections[conn_id] = conn

                            # Update usage statistics
                            conn.last_used = time.time()
                            conn.use_count += 1
                            self.total_reused += 1

                            diagnostic_logger.log_operation_end(
                                operation_id,
                                True,
                                {
                                    "connection_id": conn_id,
                                    "reused": True,
                                    "use_count": conn.use_count,
                                },
                            )

                            return conn

                # No available connection found, create new one
                if len(self.connections) >= self.max_size:
                    # Pool is full, clean up old connections
                    await self._cleanup_old_connections()

                if len(self.connections) < self.max_size:
                    new_conn = await self._create_connection(endpoint, protocol)
                    if new_conn:
                        self.connections[new_conn.connection_id] = new_conn
                        self.in_use_connections[new_conn.connection_id] = new_conn
                        self.total_created += 1

                        diagnostic_logger.log_operation_end(
                            operation_id,
                            True,
                            {
                                "connection_id": new_conn.connection_id,
                                "reused": False,
                                "total_connections": len(self.connections),
                            },
                        )

                        return new_conn

                # Pool is full and couldn't create new connection
                diagnostic_logger.log_operation_end(
                    operation_id,
                    False,
                    {
                        "reason": "pool_exhausted",
                        "max_size": self.max_size,
                        "current_size": len(self.connections),
                    },
                )

                return None

            except Exception as e:
                diagnostic_logger.log_error("connection_pool", "get_connection", e)
                diagnostic_logger.log_operation_end(operation_id, False)
                return None

    async def return_connection(self, connection: ConnectionInfo):
        """Return a connection to the pool for reuse."""
        with self.lock:
            try:
                conn_id = connection.connection_id

                if conn_id in self.in_use_connections:
                    # Move from in-use to available
                    del self.in_use_connections[conn_id]

                    # Check if connection is still healthy
                    if await self._check_connection_health(connection):
                        self.available_connections.append(conn_id)
                        connection.is_healthy = True
                    else:
                        # Connection is unhealthy, close it
                        await self._close_connection(connection)
                        if conn_id in self.connections:
                            del self.connections[conn_id]

            except Exception as e:
                diagnostic_logger.log_error("connection_pool", "return_connection", e)

    async def _create_connection(
        self, endpoint: str, protocol: str
    ) -> Optional[ConnectionInfo]:
        """Create a new connection."""
        try:
            conn_id = f"{protocol}_{endpoint}_{int(time.time() * 1000)}"

            if protocol == "http":
                # Create HTTP connection
                connector = aiohttp.TCPConnector(
                    limit=1,
                    limit_per_host=1,
                    keepalive_timeout=60.0,
                    enable_cleanup_closed=True,
                )
                session = aiohttp.ClientSession(
                    connector=connector, timeout=aiohttp.ClientTimeout(total=30.0)
                )
                connection_object = session

            elif protocol == "grpc":
                # Create gRPC connection
                channel = grpc.aio.insecure_channel(endpoint)
                connection_object = channel

            else:
                raise ValueError(f"Unsupported protocol: {protocol}")

            connection = ConnectionInfo(
                connection_id=conn_id,
                endpoint=endpoint,
                protocol=protocol,
                created_at=time.time(),
                last_used=time.time(),
                use_count=0,
                is_healthy=True,
                connection_object=connection_object,
            )

            return connection

        except Exception as e:
            diagnostic_logger.log_error("connection_pool", "create_connection", e)
            return None

    async def _check_connection_health(self, connection: ConnectionInfo) -> bool:
        """Check if a connection is healthy."""
        try:
            if connection.protocol == "http":
                # For HTTP, we'll assume it's healthy if it's not too old
                age = time.time() - connection.created_at
                return age < self.max_idle_time

            elif connection.protocol == "grpc":
                # For gRPC, check channel state
                channel = connection.connection_object
                if hasattr(channel, "get_state"):
                    state = channel.get_state()
                    return state in [
                        grpc.ChannelConnectivity.READY,
                        grpc.ChannelConnectivity.IDLE,
                    ]
                return True

            return True

        except Exception:
            return False

    async def _close_connection(self, connection: ConnectionInfo):
        """Close a connection and clean up resources."""
        try:
            if connection.protocol == "http":
                session = connection.connection_object
                if hasattr(session, "close"):
                    await session.close()

            elif connection.protocol == "grpc":
                channel = connection.connection_object
                if hasattr(channel, "close"):
                    await channel.close()

            self.total_closed += 1

        except Exception as e:
            diagnostic_logger.log_error("connection_pool", "close_connection", e)

    async def _cleanup_old_connections(self):
        """Clean up old or unhealthy connections."""
        current_time = time.time()
        connections_to_remove = []

        # Find connections to remove
        for conn_id, conn in self.connections.items():
            if conn_id not in self.in_use_connections and (
                current_time - conn.last_used > self.max_idle_time
                or not conn.is_healthy
            ):
                connections_to_remove.append(conn_id)

        # Remove old connections
        for conn_id in connections_to_remove:
            if conn_id in self.connections:
                conn = self.connections[conn_id]
                await self._close_connection(conn)
                del self.connections[conn_id]

                if conn_id in self.available_connections:
                    self.available_connections.remove(conn_id)

    async def start_health_monitoring(self):
        """Start background health monitoring."""
        if self.health_check_task is None or self.health_check_task.done():
            self.health_check_task = asyncio.create_task(self._health_monitor_loop())

    async def stop_health_monitoring(self):
        """Stop background health monitoring."""
        if self.health_check_task and not self.health_check_task.done():
            self.health_check_task.cancel()
            try:
                await self.health_check_task
            except asyncio.CancelledError:
                pass

    async def _health_monitor_loop(self):
        """Background health monitoring loop."""
        while True:
            try:
                await asyncio.sleep(self.health_check_interval)
                await self._cleanup_old_connections()

                # Update pool statistics
                performance_monitor.register_custom_collector(
                    f"pool_{self.pool_name}_size", lambda _: len(self.connections)
                )
                performance_monitor.register_custom_collector(
                    f"pool_{self.pool_name}_reuse_rate",
                    lambda _: (self.total_reused / max(self.total_created, 1)) * 100,
                )

            except asyncio.CancelledError:
                break
            except Exception as e:
                diagnostic_logger.log_error("connection_pool", "health_monitor", e)

    def get_statistics(self) -> Dict[str, Any]:
        """Get pool statistics."""
        with self.lock:
            return {
                "pool_name": self.pool_name,
                "max_size": self.max_size,
                "current_size": len(self.connections),
                "available_connections": len(self.available_connections),
                "in_use_connections": len(self.in_use_connections),
                "total_created": self.total_created,
                "total_reused": self.total_reused,
                "total_closed": self.total_closed,
                "reuse_rate": (self.total_reused / max(self.total_created, 1)) * 100,
            }

    async def close_all_connections(self):
        """Close all connections in the pool."""
        with self.lock:
            for conn in self.connections.values():
                await self._close_connection(conn)

            self.connections.clear()
            self.available_connections.clear()
            self.in_use_connections.clear()


class ConnectionPoolManager(LifecycleStateMixin):
    """
    Manages multiple connection pools for different protocols and endpoints.

    Provides centralized connection management with load balancing.
    """

    def __init__(self):
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.pools: Dict[str, ConnectionPool] = {}
        self.load_balancer_state: Dict[str, int] = {}

        # Create default pools
        self._create_default_pools()
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        total_connections = sum(len(pool.connections) for pool in self.pools.values())
        payload = (
            StatusPayloadBuilder(service_name="ConnectionPoolManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(HealthStatus.HEALTHY if self.pools else HealthStatus.DEGRADED)
            .with_metric("pool_count", len(self.pools))
            .with_metric("total_connections", total_connections)
            .with_metric("load_balancer_entries", len(self.load_balancer_state))
            .build()
        )
        payload["type"] = "ConnectionPoolManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        checks = {
            "pool_registry_accessible": isinstance(self.pools, dict),
            "all_pool_instances_valid": all(
                isinstance(pool, ConnectionPool) for pool in self.pools.values()
            ),
            "load_balancer_state_accessible": isinstance(self.load_balancer_state, dict),
        }
        is_healthy = all(checks.values())
        status = HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY
        return HealthCheckResult(
            status=status,
            is_healthy=is_healthy,
            message=f"ConnectionPoolManager pools={len(self.pools)}",
            checks=checks,
        )

    def _create_default_pools(self):
        """Create default connection pools based on configuration."""
        config = config_manager.get_configuration()

        for protocol_config in config.communication_protocols:
            pool_name = f"{protocol_config.protocol_type}_pool"
            if pool_name not in self.pools:
                self.pools[pool_name] = ConnectionPool(
                    pool_name, protocol_config.connection_pool_size
                )

    async def get_connection(
        self, endpoint: str, protocol: str = "http"
    ) -> Optional[ConnectionInfo]:
        """Get a connection from the appropriate pool."""
        pool_name = f"{protocol}_pool"

        if pool_name not in self.pools:
            # Create pool on demand
            config = config_manager.get_configuration()
            pool_size = 20  # default

            for protocol_config in config.communication_protocols:
                if protocol_config.protocol_type == protocol:
                    pool_size = protocol_config.connection_pool_size
                    break

            self.pools[pool_name] = ConnectionPool(pool_name, pool_size)
            await self.pools[pool_name].start_health_monitoring()

        return await self.pools[pool_name].get_connection(endpoint, protocol)

    async def return_connection(self, connection: ConnectionInfo):
        """Return a connection to the appropriate pool."""
        pool_name = f"{connection.protocol}_pool"

        if pool_name in self.pools:
            await self.pools[pool_name].return_connection(connection)

    def get_pool_statistics(self) -> Dict[str, Any]:
        """Get statistics for all pools."""
        stats = {}
        for pool_name, pool in self.pools.items():
            stats[pool_name] = pool.get_statistics()
        return stats

    async def start_all_monitoring(self):
        """Start health monitoring for all pools."""
        for pool in self.pools.values():
            await pool.start_health_monitoring()

    async def stop_all_monitoring(self):
        """Stop health monitoring for all pools."""
        for pool in self.pools.values():
            await pool.stop_health_monitoring()

    async def close_all_pools(self):
        """Close all connection pools."""
        for pool in self.pools.values():
            await pool.close_all_connections()
        self.pools.clear()


# Global connection pool manager
connection_pool_manager = ConnectionPoolManager()
