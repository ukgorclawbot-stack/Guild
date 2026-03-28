"""
Metrics Collector for Distributed Autonomy System

This module provides metrics collection hooks that integrate with Phase 5
distributed autonomy components:

- ClusterMembership state changes
- LeaderElection events
- IncidentDistributor routing events
- ClusterDeduplicator cache operations
- HealthChecker status updates
"""

from typing import Optional, Dict, Any, Callable, List
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
import logging
import time
from threading import Lock

from . import metrics

logger = logging.getLogger(__name__)


class MetricEventType(Enum):
    """Types of events that trigger metric updates."""

    # Cluster events
    NODE_JOINED = "node_joined"
    NODE_LEFT = "node_left"
    NODE_STATE_CHANGED = "node_state_changed"
    TOPOLOGY_CHANGED = "topology_changed"

    # Leader election events
    ELECTION_STARTED = "election_started"
    ELECTION_COMPLETED = "election_completed"
    ELECTION_FAILED = "election_failed"
    LEADER_CHANGED = "leader_changed"
    LEASE_RENEWED = "lease_renewed"
    LEASE_RENEWAL_FAILED = "lease_renewal_failed"

    # Incident routing events
    INCIDENT_ROUTED = "incident_routed"
    INCIDENT_ROUTING_FAILED = "incident_routing_failed"
    STRATEGY_CHANGED = "strategy_changed"

    # Dedup events
    DEDUP_HIT = "dedup_hit"
    DEDUP_MISS = "dedup_miss"
    DEDUP_ENTRY_EXPIRED = "dedup_entry_expired"

    # Health events
    HEALTH_CHECK_PERFORMED = "health_check_performed"
    HEALTH_CHECK_PASSED = "health_check_passed"
    HEALTH_CHECK_FAILED = "health_check_failed"

    # Error events
    ERROR_OCCURRED = "error_occurred"
    NETWORK_PARTITION = "network_partition"


@dataclass
class MetricEvent:
    """Event that triggers metric updates."""

    event_type: MetricEventType
    cluster_id: str
    node_id: Optional[str] = None
    timestamp: datetime = None
    details: Dict[str, Any] = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.utcnow()
        if self.details is None:
            self.details = {}


class MetricsCollector:
    """
    Collects metrics from distributed autonomy components.

    Integrates with Phase 5 to export:
    - Cluster topology metrics
    - Node health metrics
    - Leadership metrics
    - Incident routing metrics
    - Deduplication metrics
    """

    def __init__(self, cluster_id: str):
        """
        Initialize metrics collector.

        Args:
            cluster_id: Cluster identifier for metric labels
        """
        self.cluster_id = cluster_id
        self._lock = Lock()
        self._metrics_state = {
            "cluster_id": cluster_id,
            "active_nodes": 0,
            "total_nodes": 0,
            "node_states": {},
            "current_leader": None,
            "incidents_routed": 0,
            "dedup_hits": 0,
            "dedup_misses": 0,
            "errors": 0,
        }
        self._event_listeners: List[Callable[[MetricEvent], None]] = []
        self._operation_start_times: Dict[str, float] = {}

    def register_listener(self, callback: Callable[[MetricEvent], None]) -> None:
        """
        Register a callback for metric events.

        Args:
            callback: Function to call on metric events
        """
        with self._lock:
            self._event_listeners.append(callback)

    def emit_event(self, event: MetricEvent) -> None:
        """
        Emit a metric event and update metrics.

        Args:
            event: MetricEvent to process
        """
        # Update internal state
        self._update_metrics_from_event(event)

        # Call registered listeners
        with self._lock:
            for listener in self._event_listeners:
                try:
                    listener(event)
                except Exception as e:
                    logger.error(f"Error in metric listener: {e}")

    def _update_metrics_from_event(self, event: MetricEvent) -> None:
        """Update internal metrics based on event."""

        if event.event_type == MetricEventType.NODE_JOINED:
            self._on_node_joined(event)
        elif event.event_type == MetricEventType.NODE_LEFT:
            self._on_node_left(event)
        elif event.event_type == MetricEventType.NODE_STATE_CHANGED:
            self._on_node_state_changed(event)
        elif event.event_type == MetricEventType.LEADER_CHANGED:
            self._on_leader_changed(event)
        elif event.event_type == MetricEventType.INCIDENT_ROUTED:
            self._on_incident_routed(event)
        elif event.event_type == MetricEventType.DEDUP_HIT:
            self._on_dedup_hit(event)
        elif event.event_type == MetricEventType.DEDUP_MISS:
            self._on_dedup_miss(event)
        elif event.event_type == MetricEventType.HEALTH_CHECK_PERFORMED:
            self._on_health_check_performed(event)
        elif event.event_type == MetricEventType.ERROR_OCCURRED:
            self._on_error_occurred(event)

    def _on_node_joined(self, event: MetricEvent) -> None:
        """Handle node join event."""
        with self._lock:
            node_id = event.node_id
            if node_id:
                self._metrics_state["node_states"][node_id] = "ACTIVE"
                self._metrics_state["active_nodes"] += 1
                self._metrics_state["total_nodes"] += 1

        # Update Prometheus metrics
        metrics.cluster_active_nodes.labels(cluster_id=self.cluster_id).set(
            self._metrics_state["active_nodes"]
        )
        metrics.cluster_total_nodes.labels(cluster_id=self.cluster_id).set(
            self._metrics_state["total_nodes"]
        )
        metrics.cluster_topology_changes_total.labels(
            cluster_id=self.cluster_id, change_type="join"
        ).inc()

    def _on_node_left(self, event: MetricEvent) -> None:
        """Handle node leave event."""
        with self._lock:
            node_id = event.node_id
            if node_id and node_id in self._metrics_state["node_states"]:
                del self._metrics_state["node_states"][node_id]
                self._metrics_state["active_nodes"] -= 1

        # Update Prometheus metrics
        metrics.cluster_active_nodes.labels(cluster_id=self.cluster_id).set(
            max(0, self._metrics_state["active_nodes"])
        )
        metrics.cluster_topology_changes_total.labels(
            cluster_id=self.cluster_id, change_type="leave"
        ).inc()

    def _on_node_state_changed(self, event: MetricEvent) -> None:
        """Handle node state change event."""
        node_id = event.node_id
        new_state = event.details.get("new_state", "UNKNOWN")

        with self._lock:
            if node_id:
                old_state = self._metrics_state["node_states"].get(node_id)
                self._metrics_state["node_states"][node_id] = new_state

        # Update Prometheus metrics
        if old_state:
            metrics.cluster_node_states.labels(
                cluster_id=self.cluster_id, state=old_state
            ).dec()

        metrics.cluster_node_states.labels(
            cluster_id=self.cluster_id, state=new_state
        ).inc()

    def _on_leader_changed(self, event: MetricEvent) -> None:
        """Handle leader change event."""
        leader_id = event.details.get("leader_id")

        with self._lock:
            self._metrics_state["current_leader"] = leader_id

        metrics.leader_election_total.labels(cluster_id=self.cluster_id).inc()

        # Reset current leader gauges for all nodes
        metrics.leader_current.labels(
            cluster_id=self.cluster_id, node_id=leader_id or "unknown"
        ).set(1 if leader_id else 0)

    def _on_incident_routed(self, event: MetricEvent) -> None:
        """Handle incident routed event."""
        status = event.details.get("status", "success")
        strategy = event.details.get("strategy", "unknown")
        node_id = event.details.get("target_node")

        with self._lock:
            self._metrics_state["incidents_routed"] += 1

        metrics.incident_routed_total.labels(
            cluster_id=self.cluster_id, strategy=strategy, status=status
        ).inc()

        if node_id:
            metrics.incident_per_node_total.labels(
                cluster_id=self.cluster_id, node_id=node_id
            ).inc()

        metrics.incident_per_strategy_total.labels(
            cluster_id=self.cluster_id, strategy=strategy
        ).inc()

        # Record latency if available
        if "latency" in event.details:
            metrics.incident_routing_latency_seconds.labels(
                cluster_id=self.cluster_id, strategy=strategy
            ).observe(event.details["latency"])

    def _on_dedup_hit(self, event: MetricEvent) -> None:
        """Handle dedup cache hit event."""
        with self._lock:
            self._metrics_state["dedup_hits"] += 1

        metrics.dedup_cache_hits_total.labels(cluster_id=self.cluster_id).inc()

        if "latency" in event.details:
            metrics.dedup_lookup_latency_seconds.labels(
                cluster_id=self.cluster_id
            ).observe(event.details["latency"])

    def _on_dedup_miss(self, event: MetricEvent) -> None:
        """Handle dedup cache miss event."""
        with self._lock:
            self._metrics_state["dedup_misses"] += 1

        metrics.dedup_cache_misses_total.labels(cluster_id=self.cluster_id).inc()

        if "latency" in event.details:
            metrics.dedup_lookup_latency_seconds.labels(
                cluster_id=self.cluster_id
            ).observe(event.details["latency"])

    def _on_health_check_performed(self, event: MetricEvent) -> None:
        """Handle health check performed event."""
        metrics.health_checks_performed_total.labels(cluster_id=self.cluster_id).inc()

        if "latency" in event.details:
            metrics.health_check_latency_seconds.labels(
                cluster_id=self.cluster_id
            ).observe(event.details["latency"])

    def _on_error_occurred(self, event: MetricEvent) -> None:
        """Handle error occurred event."""
        error_type = event.details.get("error_type", "unknown")
        node_id = event.node_id or "cluster"

        with self._lock:
            self._metrics_state["errors"] += 1

        metrics.cluster_errors_total.labels(
            cluster_id=self.cluster_id, error_type=error_type
        ).inc()

    def update_node_health(
        self, node_id: str, latency_ms: float, load: float, available: bool
    ) -> None:
        """
        Update node health metrics.

        Args:
            node_id: Node identifier
            latency_ms: Network latency in milliseconds
            load: Node load (0.0 to 1.0)
            available: Whether node is available
        """
        metrics.node_latency_seconds.labels(
            cluster_id=self.cluster_id, node_id=node_id
        ).set(latency_ms / 1000.0)

        metrics.node_load_current.labels(
            cluster_id=self.cluster_id, node_id=node_id
        ).set(load)

    def update_dedup_cache(self, num_entries: int, size_bytes: int) -> None:
        """
        Update dedup cache metrics.

        Args:
            num_entries: Number of entries in cache
            size_bytes: Total size of cache in bytes
        """
        metrics.dedup_cache_entries.labels(cluster_id=self.cluster_id).set(num_entries)

        metrics.dedup_cache_size_bytes.labels(cluster_id=self.cluster_id).set(
            size_bytes
        )

    def update_throughput(self, incidents_per_second: float) -> None:
        """
        Update throughput metric.

        Args:
            incidents_per_second: Current throughput
        """
        metrics.throughput_incidents_per_second.labels(cluster_id=self.cluster_id).set(
            incidents_per_second
        )

    def get_metrics_snapshot(self) -> Dict[str, Any]:
        """
        Get a snapshot of current metrics.

        Returns:
            Dictionary with current metric values
        """
        with self._lock:
            return {
                "cluster_id": self.cluster_id,
                "timestamp": datetime.utcnow().isoformat(),
                "active_nodes": self._metrics_state["active_nodes"],
                "total_nodes": self._metrics_state["total_nodes"],
                "node_states": self._metrics_state["node_states"].copy(),
                "current_leader": self._metrics_state["current_leader"],
                "incidents_routed": self._metrics_state["incidents_routed"],
                "dedup_hits": self._metrics_state["dedup_hits"],
                "dedup_misses": self._metrics_state["dedup_misses"],
                "errors": self._metrics_state["errors"],
            }
