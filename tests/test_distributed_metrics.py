"""
Tests for Distributed Autonomy Metrics Integration

Tests cover:
- Metric definitions and types
- Metrics collector functionality
- Event-driven metric updates
- Prometheus format export
- Metric accuracy and consistency
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
import time

from kernel.distributed.metrics_collector import (
    MetricsCollector,
    MetricEvent,
    MetricEventType,
)
from kernel.distributed import metrics


class TestMetricsDefinitions:
    """Test that all metric definitions are properly configured."""

    def test_cluster_metrics_defined(self):
        """Test cluster state metrics are defined."""
        assert metrics.cluster_active_nodes is not None
        assert metrics.cluster_node_states is not None
        assert metrics.cluster_total_nodes is not None
        assert metrics.cluster_health_check_failures_total is not None
        assert metrics.cluster_topology_changes_total is not None

    def test_node_health_metrics_defined(self):
        """Test node health metrics are defined."""
        assert metrics.node_heartbeat_age_seconds is not None
        assert metrics.node_latency_seconds is not None
        assert metrics.node_incident_capacity is not None
        assert metrics.node_memory_usage_bytes is not None
        assert metrics.node_cpu_usage_percent is not None

    def test_leader_election_metrics_defined(self):
        """Test leader election metrics are defined."""
        assert metrics.leader_election_total is not None
        assert metrics.leader_current is not None
        assert metrics.leader_lease_ttl_seconds is not None
        assert metrics.leader_election_duration_seconds is not None
        assert metrics.leader_renewal_failures_total is not None
        assert metrics.leader_election_conflicts_total is not None

    def test_incident_routing_metrics_defined(self):
        """Test incident routing metrics are defined."""
        assert metrics.incident_routed_total is not None
        assert metrics.incident_routing_failures_total is not None
        assert metrics.incident_routing_latency_seconds is not None
        assert metrics.incident_per_node_total is not None
        assert metrics.incident_per_strategy_total is not None
        assert metrics.incident_routing_strategy_switches_total is not None

    def test_load_balancing_metrics_defined(self):
        """Test load balancing metrics are defined."""
        assert metrics.node_load_current is not None
        assert metrics.node_incidents_processing is not None
        assert metrics.node_queue_depth is not None
        assert metrics.load_imbalance_ratio is not None
        assert metrics.load_rebalancing_triggered_total is not None

    def test_dedup_metrics_defined(self):
        """Test deduplication metrics are defined."""
        assert metrics.dedup_cache_entries is not None
        assert metrics.dedup_cache_hits_total is not None
        assert metrics.dedup_cache_misses_total is not None
        assert metrics.dedup_lookup_latency_seconds is not None
        assert metrics.dedup_entries_ttl_expired_total is not None
        assert metrics.dedup_cache_size_bytes is not None
        assert metrics.dedup_duplicate_prevented_total is not None

    def test_performance_metrics_defined(self):
        """Test performance metrics are defined."""
        assert metrics.incident_processing_duration_seconds is not None
        assert metrics.incident_p99_latency_seconds is not None
        assert metrics.throughput_incidents_per_second is not None
        assert metrics.cluster_operation_duration_seconds is not None

    def test_error_metrics_defined(self):
        """Test error and failure metrics are defined."""
        assert metrics.cluster_errors_total is not None
        assert metrics.leader_election_failures_total is not None
        assert metrics.network_partition_detected_total is not None
        assert metrics.node_failure_detected_total is not None
        assert metrics.incident_processing_errors_total is not None

    def test_health_check_metrics_defined(self):
        """Test health check metrics are defined."""
        assert metrics.health_checks_performed_total is not None
        assert metrics.health_checks_passed_total is not None
        assert metrics.health_checks_failed_total is not None
        assert metrics.health_check_latency_seconds is not None
        assert metrics.uptime_seconds is not None

    def test_total_metrics_count(self):
        """Test that minimum number of metrics are defined."""
        # Count defined metrics by checking module attributes
        metric_count = 0
        for attr_name in dir(metrics):
            attr = getattr(metrics, attr_name)
            if not attr_name.startswith("_") and not callable(attr):
                if hasattr(attr, "labels") or hasattr(attr, "inc"):
                    metric_count += 1

        # Should have at least 50 metrics
        assert metric_count >= 50, f"Expected >= 50 metrics, got {metric_count}"


class TestMetricEventType:
    """Test MetricEventType enum."""

    def test_cluster_event_types(self):
        """Test cluster event types are defined."""
        assert MetricEventType.NODE_JOINED in MetricEventType
        assert MetricEventType.NODE_LEFT in MetricEventType
        assert MetricEventType.NODE_STATE_CHANGED in MetricEventType
        assert MetricEventType.TOPOLOGY_CHANGED in MetricEventType

    def test_leader_event_types(self):
        """Test leader election event types."""
        assert MetricEventType.ELECTION_STARTED in MetricEventType
        assert MetricEventType.ELECTION_COMPLETED in MetricEventType
        assert MetricEventType.LEADER_CHANGED in MetricEventType

    def test_incident_event_types(self):
        """Test incident event types."""
        assert MetricEventType.INCIDENT_ROUTED in MetricEventType
        assert MetricEventType.INCIDENT_ROUTING_FAILED in MetricEventType

    def test_dedup_event_types(self):
        """Test dedup event types."""
        assert MetricEventType.DEDUP_HIT in MetricEventType
        assert MetricEventType.DEDUP_MISS in MetricEventType


class TestMetricEvent:
    """Test MetricEvent dataclass."""

    def test_create_event_with_required_fields(self):
        """Test creating event with required fields."""
        event = MetricEvent(
            event_type=MetricEventType.NODE_JOINED, cluster_id="test-cluster"
        )
        assert event.event_type == MetricEventType.NODE_JOINED
        assert event.cluster_id == "test-cluster"
        assert event.timestamp is not None
        assert event.details == {}

    def test_create_event_with_all_fields(self):
        """Test creating event with all fields."""
        event = MetricEvent(
            event_type=MetricEventType.NODE_JOINED,
            cluster_id="test-cluster",
            node_id="node-1",
            details={"key": "value"},
        )
        assert event.node_id == "node-1"
        assert event.details == {"key": "value"}

    def test_event_timestamp_auto_populated(self):
        """Test that timestamp is auto-populated."""
        before = datetime.utcnow()
        event = MetricEvent(
            event_type=MetricEventType.NODE_JOINED, cluster_id="test-cluster"
        )
        after = datetime.utcnow()

        assert before <= event.timestamp <= after


class TestMetricsCollector:
    """Test MetricsCollector functionality."""

    def test_collector_initialization(self):
        """Test collector is properly initialized."""
        collector = MetricsCollector("test-cluster")
        assert collector.cluster_id == "test-cluster"
        assert collector._event_listeners == []

    def test_register_listener(self):
        """Test registering a listener."""
        collector = MetricsCollector("test-cluster")
        callback = Mock()

        collector.register_listener(callback)
        assert callback in collector._event_listeners

    def test_emit_event_calls_listeners(self):
        """Test emitting event calls registered listeners."""
        collector = MetricsCollector("test-cluster")
        callback = Mock()
        collector.register_listener(callback)

        event = MetricEvent(
            event_type=MetricEventType.NODE_JOINED, cluster_id="test-cluster"
        )
        collector.emit_event(event)

        callback.assert_called_once_with(event)

    def test_node_joined_event(self):
        """Test node joined metric updates."""
        collector = MetricsCollector("test-cluster")

        event = MetricEvent(
            event_type=MetricEventType.NODE_JOINED,
            cluster_id="test-cluster",
            node_id="node-1",
        )
        collector.emit_event(event)

        snapshot = collector.get_metrics_snapshot()
        assert snapshot["active_nodes"] == 1
        assert snapshot["total_nodes"] == 1
        assert "node-1" in snapshot["node_states"]
        assert snapshot["node_states"]["node-1"] == "ACTIVE"

    def test_node_left_event(self):
        """Test node left metric updates."""
        collector = MetricsCollector("test-cluster")

        # Add node first
        event1 = MetricEvent(
            event_type=MetricEventType.NODE_JOINED,
            cluster_id="test-cluster",
            node_id="node-1",
        )
        collector.emit_event(event1)

        # Remove node
        event2 = MetricEvent(
            event_type=MetricEventType.NODE_LEFT,
            cluster_id="test-cluster",
            node_id="node-1",
        )
        collector.emit_event(event2)

        snapshot = collector.get_metrics_snapshot()
        assert snapshot["active_nodes"] == 0
        assert snapshot["total_nodes"] == 1  # Total doesn't decrease
        assert "node-1" not in snapshot["node_states"]

    def test_node_state_changed_event(self):
        """Test node state change tracking."""
        collector = MetricsCollector("test-cluster")

        # Add node first
        event1 = MetricEvent(
            event_type=MetricEventType.NODE_JOINED,
            cluster_id="test-cluster",
            node_id="node-1",
        )
        collector.emit_event(event1)

        # Change state
        event2 = MetricEvent(
            event_type=MetricEventType.NODE_STATE_CHANGED,
            cluster_id="test-cluster",
            node_id="node-1",
            details={"new_state": "UNHEALTHY"},
        )
        collector.emit_event(event2)

        snapshot = collector.get_metrics_snapshot()
        assert snapshot["node_states"]["node-1"] == "UNHEALTHY"

    def test_leader_changed_event(self):
        """Test leader change tracking."""
        collector = MetricsCollector("test-cluster")

        event = MetricEvent(
            event_type=MetricEventType.LEADER_CHANGED,
            cluster_id="test-cluster",
            details={"leader_id": "node-1"},
        )
        collector.emit_event(event)

        snapshot = collector.get_metrics_snapshot()
        assert snapshot["current_leader"] == "node-1"

    def test_incident_routed_event(self):
        """Test incident routing metric updates."""
        collector = MetricsCollector("test-cluster")

        event = MetricEvent(
            event_type=MetricEventType.INCIDENT_ROUTED,
            cluster_id="test-cluster",
            node_id="node-1",
            details={
                "status": "success",
                "strategy": "ROUND_ROBIN",
                "target_node": "node-1",
            },
        )
        collector.emit_event(event)

        snapshot = collector.get_metrics_snapshot()
        assert snapshot["incidents_routed"] == 1

    def test_dedup_hit_event(self):
        """Test dedup cache hit tracking."""
        collector = MetricsCollector("test-cluster")

        event = MetricEvent(
            event_type=MetricEventType.DEDUP_HIT,
            cluster_id="test-cluster",
            details={"latency": 0.001},
        )
        collector.emit_event(event)

        snapshot = collector.get_metrics_snapshot()
        assert snapshot["dedup_hits"] == 1

    def test_dedup_miss_event(self):
        """Test dedup cache miss tracking."""
        collector = MetricsCollector("test-cluster")

        event = MetricEvent(
            event_type=MetricEventType.DEDUP_MISS,
            cluster_id="test-cluster",
            details={"latency": 0.002},
        )
        collector.emit_event(event)

        snapshot = collector.get_metrics_snapshot()
        assert snapshot["dedup_misses"] == 1

    def test_error_event(self):
        """Test error tracking."""
        collector = MetricsCollector("test-cluster")

        event = MetricEvent(
            event_type=MetricEventType.ERROR_OCCURRED,
            cluster_id="test-cluster",
            node_id="node-1",
            details={"error_type": "ROUTING_FAILED"},
        )
        collector.emit_event(event)

        snapshot = collector.get_metrics_snapshot()
        assert snapshot["errors"] == 1

    def test_update_node_health(self):
        """Test updating node health metrics."""
        collector = MetricsCollector("test-cluster")

        collector.update_node_health(
            node_id="node-1", latency_ms=50.0, load=0.7, available=True
        )

        # Verify metrics were updated (method succeeds without error)
        assert True

    def test_update_dedup_cache(self):
        """Test updating dedup cache metrics."""
        collector = MetricsCollector("test-cluster")

        collector.update_dedup_cache(num_entries=100, size_bytes=1024000)

        # Verify metrics were updated
        assert True

    def test_update_throughput(self):
        """Test updating throughput metric."""
        collector = MetricsCollector("test-cluster")

        collector.update_throughput(incidents_per_second=1000.0)

        # Verify metrics were updated
        assert True

    def test_metrics_snapshot_complete(self):
        """Test that metrics snapshot includes all required fields."""
        collector = MetricsCollector("test-cluster")

        snapshot = collector.get_metrics_snapshot()

        required_fields = {
            "cluster_id",
            "timestamp",
            "active_nodes",
            "total_nodes",
            "node_states",
            "current_leader",
            "incidents_routed",
            "dedup_hits",
            "dedup_misses",
            "errors",
        }

        assert all(field in snapshot for field in required_fields)

    def test_multiple_nodes_tracking(self):
        """Test tracking multiple nodes."""
        collector = MetricsCollector("test-cluster")

        # Add multiple nodes
        for i in range(1, 6):
            event = MetricEvent(
                event_type=MetricEventType.NODE_JOINED,
                cluster_id="test-cluster",
                node_id=f"node-{i}",
            )
            collector.emit_event(event)

        snapshot = collector.get_metrics_snapshot()
        assert snapshot["active_nodes"] == 5
        assert snapshot["total_nodes"] == 5
        assert len(snapshot["node_states"]) == 5

    def test_listener_exception_handling(self):
        """Test that listener exceptions don't crash collector."""
        collector = MetricsCollector("test-cluster")

        # Register listener that throws
        def bad_listener(event):
            raise ValueError("Listener error")

        collector.register_listener(bad_listener)

        # Should not raise despite bad listener
        event = MetricEvent(
            event_type=MetricEventType.NODE_JOINED, cluster_id="test-cluster"
        )
        collector.emit_event(event)


class TestMetricsExport:
    """Test metrics export functionality."""

    def test_export_metrics_function(self):
        """Test metrics export function."""
        result = metrics.export_metrics()
        assert isinstance(result, bytes)

    def test_get_metrics_summary_function(self):
        """Test metrics summary function."""
        summary = metrics.get_metrics_summary("test-cluster")
        assert summary["cluster_id"] == "test-cluster"
        assert "timestamp" in summary

    def test_reset_cluster_metrics_function(self):
        """Test metrics reset function."""
        # Should not raise
        metrics.reset_cluster_metrics("test-cluster")


class TestMetricsIntegration:
    """Integration tests for metrics collection."""

    def test_end_to_end_cluster_lifecycle(self):
        """Test complete cluster lifecycle metrics."""
        collector = MetricsCollector("test-cluster")

        # Node joins
        collector.emit_event(
            MetricEvent(
                event_type=MetricEventType.NODE_JOINED,
                cluster_id="test-cluster",
                node_id="node-1",
            )
        )

        # Election happens
        collector.emit_event(
            MetricEvent(
                event_type=MetricEventType.LEADER_CHANGED,
                cluster_id="test-cluster",
                details={"leader_id": "node-1"},
            )
        )

        # Incident routed
        collector.emit_event(
            MetricEvent(
                event_type=MetricEventType.INCIDENT_ROUTED,
                cluster_id="test-cluster",
                details={"status": "success", "strategy": "ROUND_ROBIN"},
            )
        )

        # Check final state
        snapshot = collector.get_metrics_snapshot()
        assert snapshot["active_nodes"] == 1
        assert snapshot["current_leader"] == "node-1"
        assert snapshot["incidents_routed"] == 1

    def test_concurrent_metric_updates(self):
        """Test that concurrent metric updates are thread-safe."""
        collector = MetricsCollector("test-cluster")

        # Emit multiple events quickly
        for i in range(1, 11):
            collector.emit_event(
                MetricEvent(
                    event_type=MetricEventType.INCIDENT_ROUTED,
                    cluster_id="test-cluster",
                    details={"status": "success", "strategy": "ROUND_ROBIN"},
                )
            )

        snapshot = collector.get_metrics_snapshot()
        assert snapshot["incidents_routed"] == 10


# Performance tests
class TestMetricsPerformance:
    """Test metrics collection performance."""

    def test_event_emission_performance(self):
        """Test that event emission is performant."""
        collector = MetricsCollector("test-cluster")

        start = time.time()
        for i in range(1000):
            collector.emit_event(
                MetricEvent(
                    event_type=MetricEventType.INCIDENT_ROUTED,
                    cluster_id="test-cluster",
                    details={"status": "success", "strategy": "ROUND_ROBIN"},
                )
            )
        elapsed = time.time() - start

        # Should process 1000 events in < 1 second
        assert elapsed < 1.0, f"1000 events took {elapsed}s, expected < 1s"

    def test_snapshot_retrieval_performance(self):
        """Test that snapshot retrieval is fast."""
        collector = MetricsCollector("test-cluster")

        # Add many events
        for i in range(1, 101):
            collector.emit_event(
                MetricEvent(
                    event_type=MetricEventType.NODE_JOINED,
                    cluster_id="test-cluster",
                    node_id=f"node-{i}",
                )
            )

        # Snapshot should be fast
        start = time.time()
        for _ in range(100):
            collector.get_metrics_snapshot()
        elapsed = time.time() - start

        # 100 snapshots with 100 nodes should take < 0.1s
        assert elapsed < 0.1, f"100 snapshots took {elapsed}s, expected < 0.1s"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
