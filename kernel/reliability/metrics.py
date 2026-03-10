"""
Prometheus Metrics Collection for Hive Reliability Runtime

This module provides comprehensive metrics export for:
- DurableOutbox (disk persistence)
- JetStream integration
- Consumer groups
- Cluster health
- Application-level operations
"""

from typing import Optional, Dict, Any
from dataclasses import dataclass
from datetime import datetime
import logging

try:
    from prometheus_client import (
        Counter,
        Gauge,
        Histogram,
        Summary,
        CollectorRegistry,
        generate_latest,
        REGISTRY,
    )
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False
    # Stub implementations for when prometheus_client is not installed
    class Counter:
        def __init__(self, *args, **kwargs): pass
        def inc(self, amount=1): pass
        def labels(self, **kwargs): return self

    class Gauge:
        def __init__(self, *args, **kwargs): pass
        def set(self, value): pass
        def inc(self, amount=1): pass
        def dec(self, amount=1): pass
        def labels(self, **kwargs): return self

    class Histogram:
        def __init__(self, *args, **kwargs): pass
        def observe(self, value): pass
        def labels(self, **kwargs): return self

    class Summary:
        def __init__(self, *args, **kwargs): pass
        def observe(self, value): pass
        def labels(self, **kwargs): return self

    class CollectorRegistry:
        pass

    def generate_latest(*args, **kwargs):
        return b""

    REGISTRY = None


logger = logging.getLogger(__name__)


# ============================================================================
# DurableOutbox Metrics
# ============================================================================

durability_outbox_messages_written_total = Counter(
    "durability_outbox_messages_written_total",
    "Total messages written to durable outbox",
    ["status"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

durability_outbox_disk_errors_total = Counter(
    "durability_outbox_disk_errors_total",
    "Total disk errors in durable outbox",
    ["error_type"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

durability_outbox_size_bytes = Gauge(
    "durability_outbox_size_bytes",
    "Current size of durable outbox in bytes",
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

durability_outbox_message_count = Gauge(
    "durability_outbox_message_count",
    "Current number of messages in durable outbox",
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

durability_outbox_latency_seconds = Histogram(
    "durability_outbox_latency_seconds",
    "Write latency to durable outbox",
    buckets=[0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

durability_outbox_file_rotations_total = Counter(
    "durability_outbox_file_rotations_total",
    "Total number of file rotations in durable outbox",
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)


# ============================================================================
# JetStream Stream Metrics
# ============================================================================

jetstream_stream_count = Gauge(
    "jetstream_stream_count",
    "Current number of JetStream streams",
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

jetstream_consumer_count = Gauge(
    "jetstream_consumer_count",
    "Current number of JetStream consumers",
    ["stream"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

jetstream_message_count = Gauge(
    "jetstream_message_count",
    "Current number of messages in stream",
    ["stream"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

jetstream_stream_size_bytes = Gauge(
    "jetstream_stream_size_bytes",
    "Current size of stream storage in bytes",
    ["stream"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

jetstream_message_retention_seconds = Gauge(
    "jetstream_message_retention_seconds",
    "Message retention policy in seconds",
    ["stream"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

jetstream_messages_published_total = Counter(
    "jetstream_messages_published_total",
    "Total messages published to JetStream",
    ["stream", "status"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

jetstream_publish_latency_seconds = Histogram(
    "jetstream_publish_latency_seconds",
    "Publish confirmation latency",
    labelnames=["stream"],
    buckets=[0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)


# ============================================================================
# JetStream Consumer Metrics
# ============================================================================

jetstream_consumer_lag = Gauge(
    "jetstream_consumer_lag",
    "Consumer lag behind latest message",
    ["stream", "consumer"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

jetstream_consumer_messages_delivered_total = Counter(
    "jetstream_consumer_messages_delivered_total",
    "Total messages delivered by consumer",
    ["stream", "consumer"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

jetstream_consumer_messages_acked_total = Counter(
    "jetstream_consumer_messages_acked_total",
    "Total messages acknowledged by consumer",
    ["stream", "consumer"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

jetstream_consumer_messages_nacked_total = Counter(
    "jetstream_consumer_messages_nacked_total",
    "Total messages NOT acknowledged by consumer",
    ["stream", "consumer"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

jetstream_consumer_delivery_latency_seconds = Histogram(
    "jetstream_consumer_delivery_latency_seconds",
    "Message delivery latency to consumer",
    labelnames=["stream", "consumer"],
    buckets=[0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)


# ============================================================================
# Orchestration Record Metrics
# ============================================================================

orchestration_records_validated_total = Counter(
    "orchestration_records_validated_total",
    "Total orchestration records validated (schema + linkage)",
    ["record_type", "status"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

orchestration_record_schema_errors_total = Counter(
    "orchestration_record_schema_errors_total",
    "Total schema validation errors by record type",
    ["record_type"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

orchestration_record_linkage_errors_total = Counter(
    "orchestration_record_linkage_errors_total",
    "Total linkage validation errors (orphan outcomes)",
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

orchestration_record_files_gauge = Gauge(
    "orchestration_record_files_gauge",
    "Current number of record files by type",
    ["record_type"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

orchestration_record_invalid_json_total = Counter(
    "orchestration_record_invalid_json_total",
    "Total invalid JSON files by record type",
    ["record_type"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

jetstream_consumer_redeliveries_total = Counter(
    "jetstream_consumer_redeliveries_total",
    "Total message redeliveries",
    ["stream", "consumer"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)


# ============================================================================
# JetStream Cluster Metrics
# ============================================================================

jetstream_cluster_size = Gauge(
    "jetstream_cluster_size",
    "Current number of nodes in JetStream cluster",
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

jetstream_cluster_leader = Gauge(
    "jetstream_cluster_leader",
    "Whether this node is the cluster leader (1=yes, 0=no)",
    ["node"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

jetstream_node_online = Gauge(
    "jetstream_node_online",
    "Whether node is online (1=yes, 0=no)",
    ["node"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

jetstream_replication_factor = Gauge(
    "jetstream_replication_factor",
    "Stream replication factor",
    ["stream"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

jetstream_replicated_messages_total = Counter(
    "jetstream_replicated_messages_total",
    "Total replicated messages across cluster",
    ["stream", "from_node", "to_node"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

jetstream_replication_lag_seconds = Gauge(
    "jetstream_replication_lag_seconds",
    "Replication lag behind leader",
    ["stream", "follower"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

jetstream_replication_errors_total = Counter(
    "jetstream_replication_errors_total",
    "Total replication errors",
    ["stream", "error_type"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)


# ============================================================================
# Application-Level Metrics
# ============================================================================

application_messages_published_total = Counter(
    "application_messages_published_total",
    "Total messages published by application",
    ["topic", "status"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

application_messages_consumed_total = Counter(
    "application_messages_consumed_total",
    "Total messages consumed by application",
    ["topic", "status"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

application_deduplication_skipped_total = Counter(
    "application_deduplication_skipped_total",
    "Total duplicate messages skipped by deduplication",
    ["consumer_group"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

application_failover_count = Counter(
    "application_failover_count",
    "Total failover events",
    ["consumer_group", "reason"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

application_recovery_time_seconds = Summary(
    "application_recovery_time_seconds",
    "Time taken for application recovery after failure",
    ["recovery_type"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

application_end_to_end_latency_seconds = Histogram(
    "application_end_to_end_latency_seconds",
    "End-to-end message latency (publish to delivery)",
    labelnames=["topic"],
    buckets=[0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0, 5.0],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)


# ============================================================================
# Omnidirectional Discovery Metrics
# ============================================================================

work_packet_events_total = Counter(
    "work_packet_events_total",
    "Total work packet lifecycle events emitted",
    ["event_type", "source_system"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

incident_patterns_detected_total = Counter(
    "incident_patterns_detected_total",
    "Total incident patterns detected by pattern detector",
    ["pattern_type"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

incident_patterns_critical_total = Counter(
    "incident_patterns_critical_total",
    "Total critical incident patterns detected",
    ["pattern_type"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

incident_pattern_severity_score = Gauge(
    "incident_pattern_severity_score",
    "Latest observed incident pattern severity score",
    ["pattern_type"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

flywheel_cycles_completed_total = Counter(
    "flywheel_cycles_completed_total",
    "Total completed reliability flywheel cycles",
    ["recommendation_type"],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

flywheel_effectiveness_score = Gauge(
    "flywheel_effectiveness_score",
    "Latest reliability flywheel effectiveness score",
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)

routing_confidence = Histogram(
    "routing_confidence",
    "Observed routing confidence scores from policy orchestrator",
    labelnames=["routing_profile"],
    buckets=[0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0],
    registry=REGISTRY if PROMETHEUS_AVAILABLE else None,
)


# ============================================================================
# Metrics Collector Class
# ============================================================================


@dataclass
class MetricsSnapshot:
    """Snapshot of current metrics values"""
    timestamp: datetime
    outbox_message_count: int
    outbox_size_bytes: int
    stream_count: int
    consumer_count: int
    cluster_size: int
    total_messages_published: int
    total_messages_consumed: int


class MetricsCollector:
    """Collects and exports Prometheus metrics"""

    def __init__(self):
        """Initialize metrics collector"""
        self.enabled = PROMETHEUS_AVAILABLE
        if not self.enabled:
            logger.warning("Prometheus client not available - metrics disabled")

    def record_outbox_write(self, status: str, latency_seconds: float) -> None:
        """Record outbox write operation"""
        if not self.enabled:
            return
        durability_outbox_messages_written_total.labels(status=status).inc()
        durability_outbox_latency_seconds.observe(latency_seconds)

    def record_outbox_error(self, error_type: str) -> None:
        """Record outbox disk error"""
        if not self.enabled:
            return
        durability_outbox_disk_errors_total.labels(error_type=error_type).inc()

    def set_outbox_size(self, size_bytes: int, message_count: int) -> None:
        """Set current outbox size metrics"""
        if not self.enabled:
            return
        durability_outbox_size_bytes.set(size_bytes)
        durability_outbox_message_count.set(message_count)

    def record_file_rotation(self) -> None:
        """Record outbox file rotation"""
        if not self.enabled:
            return
        durability_outbox_file_rotations_total.inc()

    def set_stream_count(self, count: int) -> None:
        """Set JetStream stream count"""
        if not self.enabled:
            return
        jetstream_stream_count.set(count)

    def set_consumer_count(self, stream: str, count: int) -> None:
        """Set consumer count for stream"""
        if not self.enabled:
            return
        jetstream_consumer_count.labels(stream=stream).set(count)

    def set_message_count(self, stream: str, count: int) -> None:
        """Set message count in stream"""
        if not self.enabled:
            return
        jetstream_message_count.labels(stream=stream).set(count)

    def set_stream_size(self, stream: str, size_bytes: int) -> None:
        """Set stream storage size"""
        if not self.enabled:
            return
        jetstream_stream_size_bytes.labels(stream=stream).set(size_bytes)

    def record_publish(
        self, stream: str, status: str, latency_seconds: float
    ) -> None:
        """Record JetStream publish operation"""
        if not self.enabled:
            return
        jetstream_messages_published_total.labels(stream=stream, status=status).inc()
        jetstream_publish_latency_seconds.labels(stream=stream).observe(latency_seconds)

    def set_consumer_lag(self, stream: str, consumer: str, lag: int) -> None:
        """Set consumer lag metric"""
        if not self.enabled:
            return
        jetstream_consumer_lag.labels(stream=stream, consumer=consumer).set(lag)

    def record_consumer_delivery(
        self, stream: str, consumer: str, latency_seconds: float
    ) -> None:
        """Record consumer message delivery"""
        if not self.enabled:
            return
        jetstream_consumer_messages_delivered_total.labels(
            stream=stream, consumer=consumer
        ).inc()
        jetstream_consumer_delivery_latency_seconds.labels(
            stream=stream, consumer=consumer
        ).observe(latency_seconds)

    def record_consumer_ack(self, stream: str, consumer: str) -> None:
        """Record consumer message ACK"""
        if not self.enabled:
            return
        jetstream_consumer_messages_acked_total.labels(
            stream=stream, consumer=consumer
        ).inc()

    def record_consumer_nack(self, stream: str, consumer: str) -> None:
        """Record consumer message NACK"""
        if not self.enabled:
            return
        jetstream_consumer_messages_nacked_total.labels(
            stream=stream, consumer=consumer
        ).inc()

    def record_consumer_redelivery(self, stream: str, consumer: str) -> None:
        """Record consumer message redelivery"""
        if not self.enabled:
            return
        jetstream_consumer_redeliveries_total.labels(
            stream=stream, consumer=consumer
        ).inc()

    def set_cluster_size(self, size: int) -> None:
        """Set cluster node count"""
        if not self.enabled:
            return
        jetstream_cluster_size.set(size)

    def set_node_online(self, node: str, online: bool) -> None:
        """Set node online status"""
        if not self.enabled:
            return
        jetstream_node_online.labels(node=node).set(1 if online else 0)

    def set_is_leader(self, node: str, is_leader: bool) -> None:
        """Set whether node is cluster leader"""
        if not self.enabled:
            return
        jetstream_cluster_leader.labels(node=node).set(1 if is_leader else 0)

    def set_replication_factor(self, stream: str, factor: int) -> None:
        """Set stream replication factor"""
        if not self.enabled:
            return
        jetstream_replication_factor.labels(stream=stream).set(factor)

    def record_replication(
        self, stream: str, from_node: str, to_node: str
    ) -> None:
        """Record replication event"""
        if not self.enabled:
            return
        jetstream_replicated_messages_total.labels(
            stream=stream, from_node=from_node, to_node=to_node
        ).inc()

    def set_replication_lag(
        self, stream: str, follower: str, lag_seconds: float
    ) -> None:
        """Set replication lag"""
        if not self.enabled:
            return
        jetstream_replication_lag_seconds.labels(
            stream=stream, follower=follower
        ).set(lag_seconds)

    def record_replication_error(self, stream: str, error_type: str) -> None:
        """Record replication error"""
        if not self.enabled:
            return
        jetstream_replication_errors_total.labels(
            stream=stream, error_type=error_type
        ).inc()

    def record_app_publish(self, topic: str, status: str) -> None:
        """Record application-level publish"""
        if not self.enabled:
            return
        application_messages_published_total.labels(topic=topic, status=status).inc()

    def record_app_consume(self, topic: str, status: str) -> None:
        """Record application-level consume"""
        if not self.enabled:
            return
        application_messages_consumed_total.labels(topic=topic, status=status).inc()

    def record_deduplication_skip(self, consumer_group: str) -> None:
        """Record skipped duplicate"""
        if not self.enabled:
            return
        application_deduplication_skipped_total.labels(
            consumer_group=consumer_group
        ).inc()

    def record_failover(self, consumer_group: str, reason: str) -> None:
        """Record failover event"""
        if not self.enabled:
            return
        application_failover_count.labels(
            consumer_group=consumer_group, reason=reason
        ).inc()

    def record_recovery_time(self, recovery_type: str, time_seconds: float) -> None:
        """Record recovery time"""
        if not self.enabled:
            return
        application_recovery_time_seconds.labels(recovery_type=recovery_type).observe(
            time_seconds
        )

    def record_e2e_latency(self, topic: str, latency_seconds: float) -> None:
        """Record end-to-end latency"""
        if not self.enabled:
            return
        application_end_to_end_latency_seconds.labels(topic=topic).observe(
            latency_seconds
        )

    def record_work_packet_event(self, event_type: str, source_system: str) -> None:
        """Record work packet lifecycle event."""
        if not self.enabled:
            return
        work_packet_events_total.labels(
            event_type=str(event_type), source_system=str(source_system)
        ).inc()

    def record_incident_pattern(self, pattern_type: str, severity_score: float) -> None:
        """Record detected incident pattern and latest severity."""
        if not self.enabled:
            return
        ptype = str(pattern_type)
        sev = max(0.0, min(1.0, float(severity_score)))
        incident_patterns_detected_total.labels(pattern_type=ptype).inc()
        incident_pattern_severity_score.labels(pattern_type=ptype).set(sev)
        if sev >= 0.8:
            incident_patterns_critical_total.labels(pattern_type=ptype).inc()

    def record_flywheel_cycle(
        self, effectiveness_score: float, recommendation_type: str
    ) -> None:
        """Record completed flywheel cycle and effectiveness."""
        if not self.enabled:
            return
        flywheel_cycles_completed_total.labels(
            recommendation_type=str(recommendation_type)
        ).inc()
        flywheel_effectiveness_score.set(max(0.0, min(1.0, float(effectiveness_score))))

    def record_routing_confidence(
        self, confidence_score: float, routing_profile: str
    ) -> None:
        """Record routing confidence observation."""
        if not self.enabled:
            return
        routing_confidence.labels(routing_profile=str(routing_profile)).observe(
            max(0.0, min(1.0, float(confidence_score)))
        )

    def get_metrics_bytes(self) -> bytes:
        """Get Prometheus metrics in text format"""
        if not self.enabled:
            return b""
        try:
            return generate_latest(REGISTRY if PROMETHEUS_AVAILABLE else None)
        except Exception as e:
            logger.error(f"Failed to generate metrics: {e}")
            return b""

    def get_snapshot(self) -> Optional[MetricsSnapshot]:
        """Get snapshot of current metrics (stub for now)"""
        if not self.enabled:
            return None
        # This would be populated by actual metric values
        # For now, return None until metrics are wired into components
        return None


# Global collector instance
_collector: Optional[MetricsCollector] = None


def get_collector() -> MetricsCollector:
    """Get or create global metrics collector"""
    global _collector
    if _collector is None:
        _collector = MetricsCollector()
    return _collector
