"""
Health Monitoring and Heartbeat Management

Handles:
- Periodic heartbeat sending
- Health check monitoring
- Node state transitions based on health
- Failure detection
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, Optional, Callable
import threading
import time

from .constants import NodeState, HealthStatus, NodeConfig, ClusterConfig
from .cluster import ClusterMembership, NodeInfo
from .exceptions import HealthCheckFailedError


@dataclass
class HealthCheckResult:
    """Result of a health check"""

    node_id: str
    status: HealthStatus
    checked_at: datetime = field(default_factory=datetime.utcnow)
    latency_ms: float = 0.0
    error_message: Optional[str] = None

    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            "node_id": self.node_id,
            "status": self.status.value,
            "checked_at": self.checked_at.isoformat(),
            "latency_ms": self.latency_ms,
            "error_message": self.error_message,
        }


@dataclass
class HealthMetrics:
    """Health metrics for a node"""

    node_id: str
    total_checks: int = 0
    successful_checks: int = 0
    failed_checks: int = 0
    missed_heartbeats: int = 0
    avg_latency_ms: float = 0.0
    current_status: HealthStatus = HealthStatus.HEALTHY

    @property
    def success_rate(self) -> float:
        """Calculate success rate"""
        if self.total_checks == 0:
            return 1.0
        return self.successful_checks / self.total_checks

    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            "node_id": self.node_id,
            "total_checks": self.total_checks,
            "successful_checks": self.successful_checks,
            "failed_checks": self.failed_checks,
            "missed_heartbeats": self.missed_heartbeats,
            "avg_latency_ms": self.avg_latency_ms,
            "success_rate": self.success_rate,
            "current_status": self.current_status.value,
        }


class HealthChecker:
    """Performs health checks on nodes"""

    def __init__(self, config: NodeConfig):
        self.config = config
        self._health_checks: Dict[str, HealthMetrics] = {}

    def check_health(self, node: NodeInfo) -> HealthCheckResult:
        """Perform health check on a node"""
        start_time = time.time()

        try:
            # TODO: Implement actual health check (ping, status endpoint, etc.)
            # For now, simulate a successful check
            latency_ms = (time.time() - start_time) * 1000

            result = HealthCheckResult(
                node_id=node.node_id,
                status=HealthStatus.HEALTHY,
                latency_ms=latency_ms,
            )

            # Update metrics
            self._update_metrics(node.node_id, result)

            return result
        except Exception as e:
            latency_ms = (time.time() - start_time) * 1000
            result = HealthCheckResult(
                node_id=node.node_id,
                status=HealthStatus.UNHEALTHY,
                latency_ms=latency_ms,
                error_message=str(e),
            )

            # Update metrics
            self._update_metrics(node.node_id, result)

            return result

    def get_health_metrics(self, node_id: str) -> Optional[HealthMetrics]:
        """Get health metrics for a node"""
        return self._health_checks.get(node_id)

    def get_all_health_metrics(self) -> Dict[str, HealthMetrics]:
        """Get health metrics for all nodes"""
        return dict(self._health_checks)

    def reset_metrics(self, node_id: str) -> None:
        """Reset health metrics for a node"""
        if node_id in self._health_checks:
            self._health_checks[node_id] = HealthMetrics(node_id=node_id)

    def _update_metrics(self, node_id: str, result: HealthCheckResult) -> None:
        """Update health metrics"""
        if node_id not in self._health_checks:
            self._health_checks[node_id] = HealthMetrics(node_id=node_id)

        metrics = self._health_checks[node_id]
        metrics.total_checks += 1

        if result.status == HealthStatus.HEALTHY:
            metrics.successful_checks += 1
            metrics.missed_heartbeats = 0
        else:
            metrics.failed_checks += 1
            metrics.missed_heartbeats += 1

        # Update average latency
        old_avg = metrics.avg_latency_ms
        metrics.avg_latency_ms = (
            old_avg * (metrics.total_checks - 1) + result.latency_ms
        ) / metrics.total_checks

        # Update status
        metrics.current_status = result.status


class HeartbeatMonitor:
    """Monitors and manages heartbeats for cluster nodes"""

    def __init__(self, cluster: ClusterMembership, health_checker: HealthChecker):
        self.cluster = cluster
        self.health_checker = health_checker
        self._heartbeat_counts: Dict[str, int] = {}
        self._last_heartbeat_times: Dict[str, datetime] = {}
        self._running = False
        self._monitor_thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

    def start(self) -> None:
        """Start heartbeat monitoring"""
        if self._running:
            return

        self._running = True
        self._monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._monitor_thread.start()

    def stop(self) -> None:
        """Stop heartbeat monitoring"""
        self._running = False
        if self._monitor_thread:
            self._monitor_thread.join(timeout=5.0)

    def record_heartbeat(self, node_id: str) -> None:
        """Record heartbeat from a node"""
        with self._lock:
            self.cluster.heartbeat(node_id)

            if node_id not in self._heartbeat_counts:
                self._heartbeat_counts[node_id] = 0
            self._heartbeat_counts[node_id] += 1
            self._last_heartbeat_times[node_id] = datetime.utcnow()

            # Reset missed count on successful heartbeat
            node = self.cluster.registry.get_node(node_id)
            if node.state in (NodeState.DEGRADED, NodeState.UNHEALTHY):
                self.cluster.update_node_state(node_id, NodeState.HEALTHY)

    def get_heartbeat_count(self, node_id: str) -> int:
        """Get heartbeat count for a node"""
        with self._lock:
            return self._heartbeat_counts.get(node_id, 0)

    def get_last_heartbeat_time(self, node_id: str) -> Optional[datetime]:
        """Get last heartbeat time for a node"""
        with self._lock:
            return self._last_heartbeat_times.get(node_id)

    def _monitor_loop(self) -> None:
        """Main monitoring loop"""
        config = self.cluster.config

        while self._running:
            try:
                nodes = self.cluster.registry.get_all_nodes()

                for node in nodes:
                    # Check heartbeat timeout
                    elapsed_ms = (
                        datetime.utcnow() - node.last_heartbeat
                    ).total_seconds() * 1000

                    if elapsed_ms > config.heartbeat_timeout_ms:
                        # Node is unhealthy
                        if node.state != NodeState.UNHEALTHY:
                            self.cluster.update_node_state(
                                node.node_id, NodeState.UNHEALTHY
                            )
                    elif elapsed_ms > config.heartbeat_timeout_ms * 0.5:
                        # Node is degraded
                        if node.state == NodeState.HEALTHY:
                            self.cluster.update_node_state(
                                node.node_id, NodeState.DEGRADED
                            )

                # Sleep before next check
                time.sleep(config.heartbeat_interval_ms / 1000.0)
            except Exception:
                # Continue monitoring even on error
                time.sleep(config.heartbeat_interval_ms / 1000.0)
