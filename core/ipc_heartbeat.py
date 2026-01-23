"""IPC Heartbeat Protocol - Monitors IPC connection health.

Sends periodic heartbeats and detects connection failures.
Part of AAS-266 infrastructure enhancement.
"""

import asyncio
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, List, Optional, Callable, Tuple
from loguru import logger


class HeartbeatStatus(Enum):
    """Heartbeat status enumeration."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    OFFLINE = "offline"


@dataclass
class HeartbeatMetric:
    """Single heartbeat metric."""
    timestamp: datetime
    latency_ms: float
    status: HeartbeatStatus
    response_time_ms: float = 0.0
    error: Optional[str] = None


@dataclass
class ConnectionHealth:
    """Health status of a connection."""
    connection_id: str
    status: HeartbeatStatus
    last_heartbeat: Optional[datetime] = None
    heartbeat_count: int = 0
    missed_heartbeats: int = 0
    average_latency_ms: float = 0.0
    metrics: List[HeartbeatMetric] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)


class IPCHeartbeatProtocol:
    """Manages IPC heartbeat monitoring."""

    def __init__(
        self,
        interval_seconds: float = 5.0,
        timeout_seconds: float = 10.0,
        max_missed: int = 3
    ):
        """Initialize heartbeat protocol.
        
        Args:
            interval_seconds: Heartbeat interval
            timeout_seconds: Heartbeat timeout
            max_missed: Maximum missed heartbeats before unhealthy
        """
        self.interval_seconds = interval_seconds
        self.timeout_seconds = timeout_seconds
        self.max_missed = max_missed
        
        self._connections: Dict[str, ConnectionHealth] = {}
        self._heartbeat_tasks: Dict[str, asyncio.Task] = {}
        self._handlers: Dict[HeartbeatStatus, Callable] = {}
        self._metrics: List[HeartbeatMetric] = []

    def register_connection(
        self,
        connection_id: str,
        metadata: Optional[Dict] = None
    ) -> ConnectionHealth:
        """Register a connection for monitoring.
        
        Args:
            connection_id: Unique connection identifier
            metadata: Optional metadata
            
        Returns:
            Connection health object
        """
        health = ConnectionHealth(connection_id=connection_id)
        self._connections[connection_id] = health
        logger.info(f"Registered connection {connection_id}")
        return health

    def register_status_handler(
        self,
        status: HeartbeatStatus,
        handler: Callable[[str], None]
    ) -> None:
        """Register handler for status change.
        
        Args:
            status: Heartbeat status
            handler: Handler function (receives connection_id)
        """
        self._handlers[status] = handler
        logger.debug(f"Registered handler for {status.value}")

    async def start_heartbeat(
        self,
        connection_id: str,
        heartbeat_func: Callable[[], bool]
    ) -> None:
        """Start heartbeat monitoring for connection.
        
        Args:
            connection_id: Connection ID
            heartbeat_func: Function that returns True if healthy
        """
        if connection_id not in self._connections:
            logger.warning(f"Connection {connection_id} not registered")
            return
        
        health = self._connections[connection_id]
        
        try:
            while True:
                await asyncio.sleep(self.interval_seconds)
                
                # Record heartbeat
                await self._send_heartbeat(connection_id, heartbeat_func)
                
        except asyncio.CancelledError:
            logger.info(f"Heartbeat cancelled for {connection_id}")
        except Exception as e:
            logger.error(f"Heartbeat error for {connection_id}: {e}")

    async def _send_heartbeat(
        self,
        connection_id: str,
        heartbeat_func: Callable[[], bool]
    ) -> None:
        """Send single heartbeat.
        
        Args:
            connection_id: Connection ID
            heartbeat_func: Function to call for heartbeat
        """
        health = self._connections[connection_id]
        start_time = time.time()
        
        try:
            # Execute heartbeat with timeout
            result = await asyncio.wait_for(
                self._execute_heartbeat(heartbeat_func),
                timeout=self.timeout_seconds
            )
            
            response_time_ms = (time.time() - start_time) * 1000
            
            # Calculate latency (simplified: use response time)
            latency_ms = response_time_ms
            
            # Determine status
            if response_time_ms < self.timeout_seconds * 500:
                status = HeartbeatStatus.HEALTHY
                health.missed_heartbeats = 0
            else:
                status = HeartbeatStatus.DEGRADED
                health.missed_heartbeats += 1
            
            metric = HeartbeatMetric(
                timestamp=datetime.now(),
                latency_ms=latency_ms,
                status=status,
                response_time_ms=response_time_ms
            )
            
        except asyncio.TimeoutError:
            health.missed_heartbeats += 1
            status = HeartbeatStatus.UNHEALTHY if health.missed_heartbeats < self.max_missed else HeartbeatStatus.OFFLINE
            
            metric = HeartbeatMetric(
                timestamp=datetime.now(),
                latency_ms=self.timeout_seconds * 1000,
                status=status,
                error="Heartbeat timeout"
            )
            
        except Exception as e:
            health.missed_heartbeats += 1
            status = HeartbeatStatus.UNHEALTHY
            
            metric = HeartbeatMetric(
                timestamp=datetime.now(),
                latency_ms=(time.time() - start_time) * 1000,
                status=status,
                error=str(e)
            )
        
        # Update health
        health.metrics.append(metric)
        health.heartbeat_count += 1
        health.last_heartbeat = datetime.now()
        
        # Update average latency
        if health.metrics:
            health.average_latency_ms = sum(
                m.latency_ms for m in health.metrics[-20:]  # Last 20 metrics
            ) / min(20, len(health.metrics))
        
        # Update status
        old_status = health.status
        if health.missed_heartbeats >= self.max_missed:
            health.status = HeartbeatStatus.OFFLINE
        elif health.missed_heartbeats > 0:
            health.status = HeartbeatStatus.UNHEALTHY
        else:
            health.status = HeartbeatStatus.HEALTHY
        
        self._metrics.append(metric)
        
        # Call status handler if status changed
        if old_status != health.status and health.status in self._handlers:
            handler = self._handlers[health.status]
            try:
                handler(connection_id)
            except Exception as e:
                logger.error(f"Error calling status handler: {e}")

    async def _execute_heartbeat(self, heartbeat_func: Callable[[], bool]) -> bool:
        """Execute heartbeat function.
        
        Args:
            heartbeat_func: Function to execute
            
        Returns:
            Result
        """
        if asyncio.iscoroutinefunction(heartbeat_func):
            return await heartbeat_func()
        else:
            return heartbeat_func()

    def get_connection_health(self, connection_id: str) -> Optional[ConnectionHealth]:
        """Get health status of connection.
        
        Args:
            connection_id: Connection ID
            
        Returns:
            Connection health or None
        """
        return self._connections.get(connection_id)

    def get_all_health_status(self) -> Dict[str, HeartbeatStatus]:
        """Get health status of all connections.
        
        Returns:
            Map of connection ID to status
        """
        return {
            cid: health.status
            for cid, health in self._connections.items()
        }

    def get_healthy_connections(self) -> List[str]:
        """Get list of healthy connections.
        
        Returns:
            List of healthy connection IDs
        """
        return [
            cid for cid, health in self._connections.items()
            if health.status == HeartbeatStatus.HEALTHY
        ]

    def get_offline_connections(self) -> List[str]:
        """Get list of offline connections.
        
        Returns:
            List of offline connection IDs
        """
        return [
            cid for cid, health in self._connections.items()
            if health.status == HeartbeatStatus.OFFLINE
        ]

    def get_recent_metrics(
        self,
        connection_id: str,
        limit: int = 10
    ) -> List[HeartbeatMetric]:
        """Get recent heartbeat metrics.
        
        Args:
            connection_id: Connection ID
            limit: Number of metrics to return
            
        Returns:
            List of recent metrics
        """
        if connection_id not in self._connections:
            return []
        
        health = self._connections[connection_id]
        return health.metrics[-limit:]

    def get_connection_stats(self, connection_id: str) -> Optional[Dict]:
        """Get statistics for connection.
        
        Args:
            connection_id: Connection ID
            
        Returns:
            Statistics dictionary
        """
        if connection_id not in self._connections:
            return None
        
        health = self._connections[connection_id]
        
        if not health.metrics:
            return None
        
        recent_metrics = health.metrics[-20:]
        healthy_count = sum(1 for m in recent_metrics if m.status == HeartbeatStatus.HEALTHY)
        
        return {
            "connection_id": connection_id,
            "status": health.status.value,
            "total_heartbeats": health.heartbeat_count,
            "missed_heartbeats": health.missed_heartbeats,
            "average_latency_ms": health.average_latency_ms,
            "uptime_percentage": (healthy_count / len(recent_metrics) * 100) if recent_metrics else 0,
            "last_heartbeat_ago_seconds": (
                (datetime.now() - health.last_heartbeat).total_seconds()
                if health.last_heartbeat else None
            )
        }

    def get_global_stats(self) -> Dict:
        """Get global statistics.
        
        Returns:
            Global statistics dictionary
        """
        total_connections = len(self._connections)
        healthy_connections = len(self.get_healthy_connections())
        offline_connections = len(self.get_offline_connections())
        
        total_heartbeats = sum(h.heartbeat_count for h in self._connections.values())
        total_missed = sum(h.missed_heartbeats for h in self._connections.values())
        
        avg_latencies = [
            h.average_latency_ms for h in self._connections.values()
            if h.average_latency_ms > 0
        ]
        
        return {
            "total_connections": total_connections,
            "healthy_connections": healthy_connections,
            "degraded_connections": sum(
                1 for h in self._connections.values()
                if h.status == HeartbeatStatus.DEGRADED
            ),
            "offline_connections": offline_connections,
            "total_heartbeats": total_heartbeats,
            "total_missed": total_missed,
            "global_average_latency_ms": sum(avg_latencies) / len(avg_latencies) if avg_latencies else 0
        }

    def clear_metrics(self, connection_id: Optional[str] = None) -> int:
        """Clear metrics.
        
        Args:
            connection_id: Optional connection ID. If None, clears all.
            
        Returns:
            Number of metrics cleared
        """
        if connection_id:
            if connection_id in self._connections:
                count = len(self._connections[connection_id].metrics)
                self._connections[connection_id].metrics.clear()
                return count
        else:
            count = len(self._metrics)
            self._metrics.clear()
            for health in self._connections.values():
                health.metrics.clear()
            return count
        
        return 0
