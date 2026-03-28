"""
Observability Integration for Distributed Autonomy

Provides structured logging, trace context management, and metrics
for Grafana dashboards to monitor distributed autonomy clusters.

Features:
- JSON-structured logging for Phase 5 events
- W3C Trace Context propagation for incident tracing
- Dashboard metrics aggregation
- Performance metrics collection
"""

import json
import time
import uuid
from dataclasses import dataclass, asdict, field
from datetime import datetime, UTC
from enum import Enum
from typing import Optional, Dict, Any, List
from logging import getLogger

logger = getLogger(__name__)


class EventType(Enum):
    """Types of distributed autonomy events to log"""

    CLUSTER_CREATED = "cluster_created"
    CLUSTER_DESTROYED = "cluster_destroyed"
    NODE_ADDED = "node_added"
    NODE_REMOVED = "node_removed"
    NODE_HEALTH_CHANGED = "node_health_changed"
    LEADER_ELECTED = "leader_elected"
    LEADER_LOST = "leader_lost"
    INCIDENT_RECEIVED = "incident_received"
    INCIDENT_ROUTED = "incident_routed"
    INCIDENT_FAILED = "incident_failed"
    DEDUP_HIT = "dedup_hit"
    DEDUP_MISS = "dedup_miss"
    POLICY_CHANGED = "policy_changed"
    HEALTH_CHECK_EXECUTED = "health_check_executed"
    LEADER_ELECTION_STARTED = "leader_election_started"
    LEADER_ELECTION_COMPLETED = "leader_election_completed"


@dataclass
class TraceContext:
    """W3C Trace Context for distributed tracing

    Follows W3C Trace Context specification for propagating
    tracing context across services.
    """

    trace_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    parent_id: Optional[str] = None
    span_id: str = field(default_factory=lambda: uuid.uuid4().hex[:16])
    trace_flags: str = "01"  # sampled
    trace_state: Optional[str] = None

    def to_header(self) -> str:
        """Convert to W3C traceparent header format"""
        return f"00-{self.trace_id}-{self.span_id}-{self.trace_flags}"

    @classmethod
    def from_header(cls, header: str) -> "TraceContext":
        """Parse W3C traceparent header"""
        parts = header.split("-")
        if len(parts) >= 4:
            return cls(
                trace_id=parts[1],
                span_id=parts[2],
                trace_flags=parts[3],
            )
        return cls()

    def child_span(self) -> "TraceContext":
        """Create child trace context"""
        return TraceContext(
            trace_id=self.trace_id,
            parent_id=self.span_id,
            span_id=uuid.uuid4().hex[:16],
            trace_flags=self.trace_flags,
        )


@dataclass
class StructuredLogEntry:
    """Structured log entry for Phase 5 events"""

    timestamp: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    event_type: str = ""
    cluster_id: Optional[str] = None
    node_id: Optional[str] = None
    incident_id: Optional[str] = None
    message: str = ""
    severity: str = "info"  # debug, info, warning, error, critical
    trace_context: Optional[TraceContext] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_json(self) -> str:
        """Convert to JSON log line"""
        data = {
            "timestamp": self.timestamp,
            "event_type": self.event_type,
            "message": self.message,
            "severity": self.severity,
            "cluster_id": self.cluster_id,
            "node_id": self.node_id,
            "incident_id": self.incident_id,
            "trace": (
                {
                    "trace_id": self.trace_context.trace_id,
                    "parent_id": self.trace_context.parent_id,
                    "span_id": self.trace_context.span_id,
                }
                if self.trace_context
                else None
            ),
            **self.metadata,
        }
        # Remove None values
        data = {k: v for k, v in data.items() if v is not None}
        return json.dumps(data)


class DistributedAutonomyLogger:
    """Logger for distributed autonomy events

    Provides structured JSON logging for all Phase 5 events with
    trace context propagation.
    """

    def __init__(self, cluster_id: Optional[str] = None):
        self.cluster_id = cluster_id
        self.base_trace_context = TraceContext()

    def log_event(
        self,
        event_type: EventType,
        message: str,
        node_id: Optional[str] = None,
        incident_id: Optional[str] = None,
        severity: str = "info",
        trace_context: Optional[TraceContext] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> StructuredLogEntry:
        """Log a structured event"""
        entry = StructuredLogEntry(
            event_type=event_type.value,
            cluster_id=self.cluster_id,
            node_id=node_id,
            incident_id=incident_id,
            message=message,
            severity=severity,
            trace_context=trace_context or self.base_trace_context,
            metadata=metadata or {},
        )
        # Output JSON log
        logger.info(entry.to_json())
        return entry

    def log_cluster_created(
        self, cluster_id: str, node_count: int
    ) -> StructuredLogEntry:
        """Log cluster creation"""
        return self.log_event(
            EventType.CLUSTER_CREATED,
            f"Cluster {cluster_id} created with {node_count} nodes",
            metadata={"node_count": node_count},
        )

    def log_node_added(self, node_id: str, state: str) -> StructuredLogEntry:
        """Log node addition"""
        return self.log_event(
            EventType.NODE_ADDED,
            f"Node {node_id} added with state {state}",
            node_id=node_id,
            metadata={"state": state},
        )

    def log_leader_elected(
        self, leader_id: str, term: int, trace_context: Optional[TraceContext] = None
    ) -> StructuredLogEntry:
        """Log leader election"""
        return self.log_event(
            EventType.LEADER_ELECTED,
            f"Node {leader_id} elected as leader in term {term}",
            node_id=leader_id,
            trace_context=trace_context,
            metadata={"term": term},
        )

    def log_incident_routed(
        self,
        incident_id: str,
        node_id: str,
        routing_latency_ms: float,
        strategy: str,
        trace_context: Optional[TraceContext] = None,
    ) -> StructuredLogEntry:
        """Log incident routing"""
        return self.log_event(
            EventType.INCIDENT_ROUTED,
            f"Incident {incident_id} routed to {node_id} via {strategy}",
            node_id=node_id,
            incident_id=incident_id,
            trace_context=trace_context,
            metadata={
                "strategy": strategy,
                "routing_latency_ms": routing_latency_ms,
            },
        )

    def log_health_check(
        self,
        node_id: str,
        healthy: bool,
        latency_ms: float,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> StructuredLogEntry:
        """Log health check result"""
        return self.log_event(
            EventType.HEALTH_CHECK_EXECUTED,
            f"Health check on {node_id}: {'healthy' if healthy else 'unhealthy'}",
            node_id=node_id,
            metadata={
                "healthy": healthy,
                "latency_ms": latency_ms,
                **(metadata or {}),
            },
        )


class TraceContextManager:
    """Manages W3C trace context across incident routing

    Ensures trace context is propagated through the distributed
    system for end-to-end tracing of incidents.
    """

    def __init__(self):
        self.contexts: Dict[str, TraceContext] = {}
        self.max_contexts = 1000

    def create_trace_context(self, incident_id: str) -> TraceContext:
        """Create new trace context for incident"""
        context = TraceContext()
        self.contexts[incident_id] = context
        # Cleanup old contexts if needed
        if len(self.contexts) > self.max_contexts:
            oldest = min(self.contexts.keys())
            del self.contexts[oldest]
        return context

    def get_trace_context(self, incident_id: str) -> Optional[TraceContext]:
        """Get trace context for incident"""
        return self.contexts.get(incident_id)

    def get_child_context(self, incident_id: str) -> Optional[TraceContext]:
        """Get child span context for incident"""
        parent = self.contexts.get(incident_id)
        if parent:
            return parent.child_span()
        return None

    def clear_context(self, incident_id: str) -> None:
        """Clear trace context after incident completion"""
        self.contexts.pop(incident_id, None)

    def propagate_header(self, incident_id: str, header: str) -> None:
        """Propagate trace context from W3C header"""
        context = TraceContext.from_header(header)
        self.contexts[incident_id] = context


@dataclass
class DashboardMetric:
    """Metric for Grafana dashboard display"""

    name: str
    value: float
    unit: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    tags: Dict[str, str] = field(default_factory=dict)


class DashboardMetrics:
    """Aggregates metrics for Grafana dashboards

    Collects and formats metrics for display in Grafana dashboards,
    including cluster overview, incident distribution, and performance.
    """

    def __init__(self):
        self.cluster_metrics: Dict[str, DashboardMetric] = {}
        self.incident_metrics: Dict[str, DashboardMetric] = {}
        self.performance_metrics: Dict[str, DashboardMetric] = {}

    def record_cluster_metric(
        self,
        name: str,
        value: float,
        unit: str = "",
        cluster_id: Optional[str] = None,
    ) -> None:
        """Record cluster metric"""
        tags = {"cluster": cluster_id} if cluster_id else {}
        metric = DashboardMetric(name=name, value=value, unit=unit, tags=tags)
        self.cluster_metrics[f"{name}_{cluster_id}"] = metric

    def record_incident_metric(
        self,
        name: str,
        value: float,
        unit: str = "",
        strategy: Optional[str] = None,
    ) -> None:
        """Record incident distribution metric"""
        tags = {"strategy": strategy} if strategy else {}
        metric = DashboardMetric(name=name, value=value, unit=unit, tags=tags)
        self.incident_metrics[f"{name}_{strategy}"] = metric

    def record_performance_metric(
        self, name: str, value: float, unit: str = ""
    ) -> None:
        """Record performance metric"""
        metric = DashboardMetric(name=name, value=value, unit=unit)
        self.performance_metrics[name] = metric

    def get_cluster_overview(self, cluster_id: str) -> Dict[str, Any]:
        """Get cluster overview metrics for dashboard"""
        return {
            "cluster_id": cluster_id,
            "metrics": {
                name: asdict(metric)
                for name, metric in self.cluster_metrics.items()
                if cluster_id in name
            },
        }

    def get_incident_distribution_overview(self) -> Dict[str, Any]:
        """Get incident distribution metrics for dashboard"""
        return {
            "metrics": {
                name: asdict(metric) for name, metric in self.incident_metrics.items()
            }
        }

    def get_performance_overview(self) -> Dict[str, Any]:
        """Get performance metrics for dashboard"""
        return {
            "metrics": {
                name: asdict(metric)
                for name, metric in self.performance_metrics.items()
            }
        }

    def export_for_dashboard(self) -> Dict[str, Any]:
        """Export all metrics for dashboard consumption"""
        return {
            "cluster": {name: asdict(m) for name, m in self.cluster_metrics.items()},
            "incident": {name: asdict(m) for name, m in self.incident_metrics.items()},
            "performance": {
                name: asdict(m) for name, m in self.performance_metrics.items()
            },
            "timestamp": datetime.now(UTC).isoformat(),
        }
