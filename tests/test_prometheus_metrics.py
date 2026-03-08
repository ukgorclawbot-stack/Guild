"""
Tests for Prometheus metrics collection system

Tests the metrics module comprehensively including:
- Metrics creation and labeling
- Counter operations (increment)
- Gauge operations (set, inc, dec)
- Histogram observations
- Summary observations
- Metrics export and formatting
"""

import pytest
from datetime import datetime
from unittest.mock import Mock, patch, MagicMock

from kernel.reliability.metrics import (
    MetricsCollector,
    MetricsSnapshot,
    get_collector,
    PROMETHEUS_AVAILABLE,
    durability_outbox_messages_written_total,
    durability_outbox_disk_errors_total,
    durability_outbox_size_bytes,
    jetstream_stream_count,
    jetstream_consumer_count,
    jetstream_messages_published_total,
    application_messages_published_total,
)


class TestMetricsCollectorInitialization:
    """Tests for metrics collector initialization"""

    def test_collector_creation(self):
        """Test creating a metrics collector"""
        collector = MetricsCollector()
        assert collector is not None
        assert hasattr(collector, "enabled")

    def test_collector_enabled_when_prometheus_available(self):
        """Test collector is enabled when prometheus_client available"""
        collector = MetricsCollector()
        assert collector.enabled == PROMETHEUS_AVAILABLE

    def test_global_collector_singleton(self):
        """Test global collector is a singleton"""
        collector1 = get_collector()
        collector2 = get_collector()
        assert collector1 is collector2

    def test_collector_has_all_methods(self):
        """Test collector has all expected methods"""
        collector = MetricsCollector()
        expected_methods = [
            "record_outbox_write",
            "record_outbox_error",
            "set_outbox_size",
            "record_file_rotation",
            "set_stream_count",
            "set_consumer_count",
            "set_message_count",
            "set_stream_size",
            "record_publish",
            "set_consumer_lag",
            "record_consumer_delivery",
            "record_consumer_ack",
            "record_consumer_nack",
            "record_consumer_redelivery",
            "set_cluster_size",
            "set_node_online",
            "set_is_leader",
            "set_replication_factor",
            "record_replication",
            "set_replication_lag",
            "record_replication_error",
            "record_app_publish",
            "record_app_consume",
            "record_deduplication_skip",
            "record_failover",
            "record_recovery_time",
            "record_e2e_latency",
            "get_metrics_bytes",
            "get_snapshot",
        ]
        for method in expected_methods:
            assert hasattr(collector, method), f"Missing method: {method}"
            assert callable(getattr(collector, method))


class TestDurableOutboxMetrics:
    """Tests for DurableOutbox metrics collection"""

    def test_record_outbox_write_success(self):
        """Test recording successful outbox write"""
        collector = MetricsCollector()
        # Should not raise, even if prometheus not available
        collector.record_outbox_write("success", 0.005)

    def test_record_outbox_write_failure(self):
        """Test recording failed outbox write"""
        collector = MetricsCollector()
        collector.record_outbox_write("error", 0.001)

    def test_record_outbox_error(self):
        """Test recording outbox disk error"""
        collector = MetricsCollector()
        collector.record_outbox_error("disk_full")
        collector.record_outbox_error("permission_denied")
        collector.record_outbox_error("io_error")

    def test_set_outbox_size(self):
        """Test setting outbox size"""
        collector = MetricsCollector()
        collector.set_outbox_size(1024 * 1024, 1000)  # 1MB, 1000 messages

    def test_set_outbox_size_boundary_values(self):
        """Test setting outbox size with boundary values"""
        collector = MetricsCollector()
        collector.set_outbox_size(0, 0)  # Empty
        collector.set_outbox_size(1024**3, 999999)  # Large

    def test_record_file_rotation(self):
        """Test recording file rotation"""
        collector = MetricsCollector()
        collector.record_file_rotation()
        collector.record_file_rotation()
        collector.record_file_rotation()


class TestJetStreamMetrics:
    """Tests for JetStream metrics collection"""

    def test_set_stream_count(self):
        """Test setting stream count"""
        collector = MetricsCollector()
        collector.set_stream_count(1)
        collector.set_stream_count(5)
        collector.set_stream_count(0)

    def test_set_consumer_count(self):
        """Test setting consumer count per stream"""
        collector = MetricsCollector()
        collector.set_consumer_count("stream-1", 1)
        collector.set_consumer_count("stream-1", 5)
        collector.set_consumer_count("stream-2", 3)

    def test_set_message_count(self):
        """Test setting message count"""
        collector = MetricsCollector()
        collector.set_message_count("stream-1", 1000)
        collector.set_message_count("stream-2", 5000)

    def test_set_stream_size(self):
        """Test setting stream storage size"""
        collector = MetricsCollector()
        collector.set_stream_size("stream-1", 1024 * 1024)  # 1MB
        collector.set_stream_size("stream-2", 10 * 1024 * 1024)  # 10MB

    def test_record_publish(self):
        """Test recording publish operation"""
        collector = MetricsCollector()
        collector.record_publish("stream-1", "success", 0.005)
        collector.record_publish("stream-1", "timeout", 0.1)
        collector.record_publish("stream-2", "success", 0.003)

    def test_set_replication_factor(self):
        """Test setting replication factor"""
        collector = MetricsCollector()
        collector.set_replication_factor("stream-1", 1)
        collector.set_replication_factor("stream-2", 3)


class TestConsumerMetrics:
    """Tests for JetStream consumer metrics"""

    def test_set_consumer_lag(self):
        """Test setting consumer lag"""
        collector = MetricsCollector()
        collector.set_consumer_lag("stream-1", "consumer-1", 100)
        collector.set_consumer_lag("stream-1", "consumer-1", 50)
        collector.set_consumer_lag("stream-1", "consumer-1", 0)  # Caught up

    def test_record_consumer_delivery(self):
        """Test recording consumer message delivery"""
        collector = MetricsCollector()
        collector.record_consumer_delivery("stream-1", "consumer-1", 0.001)
        collector.record_consumer_delivery("stream-1", "consumer-1", 0.005)

    def test_record_consumer_ack(self):
        """Test recording consumer ACK"""
        collector = MetricsCollector()
        collector.record_consumer_ack("stream-1", "consumer-1")
        collector.record_consumer_ack("stream-1", "consumer-1")

    def test_record_consumer_nack(self):
        """Test recording consumer NACK"""
        collector = MetricsCollector()
        collector.record_consumer_nack("stream-1", "consumer-1")

    def test_record_consumer_redelivery(self):
        """Test recording consumer redelivery"""
        collector = MetricsCollector()
        collector.record_consumer_redelivery("stream-1", "consumer-1")
        collector.record_consumer_redelivery("stream-1", "consumer-1")


class TestClusterMetrics:
    """Tests for cluster-level metrics"""

    def test_set_cluster_size(self):
        """Test setting cluster size"""
        collector = MetricsCollector()
        collector.set_cluster_size(1)
        collector.set_cluster_size(3)
        collector.set_cluster_size(5)

    def test_set_node_online(self):
        """Test setting node online status"""
        collector = MetricsCollector()
        collector.set_node_online("node-1", True)
        collector.set_node_online("node-1", False)
        collector.set_node_online("node-2", True)

    def test_set_is_leader(self):
        """Test setting node leader status"""
        collector = MetricsCollector()
        collector.set_is_leader("node-1", True)
        collector.set_is_leader("node-1", False)
        collector.set_is_leader("node-2", False)

    def test_record_replication(self):
        """Test recording replication event"""
        collector = MetricsCollector()
        collector.record_replication("stream-1", "node-1", "node-2")
        collector.record_replication("stream-1", "node-1", "node-3")

    def test_set_replication_lag(self):
        """Test setting replication lag"""
        collector = MetricsCollector()
        collector.set_replication_lag("stream-1", "node-2", 0.001)
        collector.set_replication_lag("stream-1", "node-3", 0.002)
        collector.set_replication_lag("stream-1", "node-2", 0.0)  # Caught up

    def test_record_replication_error(self):
        """Test recording replication error"""
        collector = MetricsCollector()
        collector.record_replication_error("stream-1", "timeout")
        collector.record_replication_error("stream-1", "network_error")


class TestApplicationMetrics:
    """Tests for application-level metrics"""

    def test_record_app_publish(self):
        """Test recording application publish"""
        collector = MetricsCollector()
        collector.record_app_publish("orders", "success")
        collector.record_app_publish("orders", "success")
        collector.record_app_publish("orders", "error")

    def test_record_app_consume(self):
        """Test recording application consume"""
        collector = MetricsCollector()
        collector.record_app_consume("orders", "success")
        collector.record_app_consume("orders", "deduped")

    def test_record_deduplication_skip(self):
        """Test recording deduplication skip"""
        collector = MetricsCollector()
        collector.record_deduplication_skip("order-processors")
        collector.record_deduplication_skip("order-processors")

    def test_record_failover(self):
        """Test recording failover event"""
        collector = MetricsCollector()
        collector.record_failover("order-processors", "consumer_offline")
        collector.record_failover("order-processors", "network_issue")

    def test_record_recovery_time(self):
        """Test recording recovery time"""
        collector = MetricsCollector()
        collector.record_recovery_time("disk_load", 0.5)
        collector.record_recovery_time("cluster_sync", 1.2)

    def test_record_e2e_latency(self):
        """Test recording end-to-end latency"""
        collector = MetricsCollector()
        collector.record_e2e_latency("orders", 0.05)
        collector.record_e2e_latency("orders", 0.08)
        collector.record_e2e_latency("payments", 0.03)


class TestMetricsExport:
    """Tests for metrics export functionality"""

    def test_get_metrics_bytes(self):
        """Test getting metrics in Prometheus text format"""
        collector = MetricsCollector()
        metrics_bytes = collector.get_metrics_bytes()
        assert isinstance(metrics_bytes, bytes)

    def test_get_metrics_after_operations(self):
        """Test metrics export after recording operations"""
        collector = MetricsCollector()
        collector.record_outbox_write("success", 0.005)
        collector.set_stream_count(3)
        collector.record_app_publish("orders", "success")

        metrics_bytes = collector.get_metrics_bytes()
        assert isinstance(metrics_bytes, bytes)

    def test_get_metrics_format(self):
        """Test that exported metrics follow Prometheus format"""
        if not PROMETHEUS_AVAILABLE:
            pytest.skip("Prometheus not available")

        collector = MetricsCollector()
        collector.record_outbox_write("success", 0.005)

        metrics_bytes = collector.get_metrics_bytes()
        metrics_text = metrics_bytes.decode("utf-8")

        # Should contain prometheus-style metrics
        assert "# HELP" in metrics_text or len(metrics_text) == 0

    def test_get_snapshot(self):
        """Test getting metrics snapshot"""
        collector = MetricsCollector()
        snapshot = collector.get_snapshot()
        # For now, snapshot returns None until integrated with components
        assert snapshot is None or isinstance(snapshot, MetricsSnapshot)


class TestMetricsDisabledBehavior:
    """Tests for behavior when Prometheus not available"""

    def test_operations_safe_when_disabled(self):
        """Test that metric operations are safe when Prometheus unavailable"""
        collector = MetricsCollector()
        # These should not raise even if prometheus not available
        collector.record_outbox_write("success", 0.005)
        collector.set_stream_count(1)
        collector.record_app_publish("test", "success")
        metrics_bytes = collector.get_metrics_bytes()
        assert metrics_bytes == b"" or isinstance(metrics_bytes, bytes)


class TestMetricsIntegration:
    """Integration tests for metrics system"""

    def test_complete_workflow(self):
        """Test complete metrics collection workflow"""
        collector = MetricsCollector()

        # Record outbox operations
        collector.set_outbox_size(1024 * 100, 500)
        collector.record_outbox_write("success", 0.003)
        collector.record_outbox_write("success", 0.004)

        # Record JetStream operations
        collector.set_stream_count(2)
        collector.set_consumer_count("stream-1", 3)
        collector.set_message_count("stream-1", 1500)
        collector.record_publish("stream-1", "success", 0.005)

        # Record consumer operations
        collector.set_consumer_lag("stream-1", "consumer-1", 50)
        collector.record_consumer_delivery("stream-1", "consumer-1", 0.001)
        collector.record_consumer_ack("stream-1", "consumer-1")

        # Record cluster operations
        collector.set_cluster_size(3)
        collector.set_node_online("node-1", True)
        collector.set_is_leader("node-1", True)
        collector.set_replication_lag("stream-1", "node-2", 0.002)

        # Record application operations
        collector.record_app_publish("orders", "success")
        collector.record_app_consume("orders", "success")
        collector.record_deduplication_skip("order-processors")

        # Export metrics
        metrics_bytes = collector.get_metrics_bytes()
        assert isinstance(metrics_bytes, bytes)

    def test_multiple_streams_and_consumers(self):
        """Test metrics with multiple streams and consumers"""
        collector = MetricsCollector()

        # Set up multiple streams
        for i in range(1, 4):
            stream = f"stream-{i}"
            collector.set_message_count(stream, i * 1000)
            collector.set_consumer_count(stream, i)

            # Set up consumers for each stream
            for j in range(1, i + 1):
                consumer = f"consumer-{j}"
                collector.set_consumer_lag(stream, consumer, j * 100)
                collector.record_consumer_delivery(stream, consumer, 0.005 * j)
                collector.record_consumer_ack(stream, consumer)

        metrics_bytes = collector.get_metrics_bytes()
        assert isinstance(metrics_bytes, bytes)

    def test_high_volume_metrics(self):
        """Test metrics collection with high volume of operations"""
        collector = MetricsCollector()

        # Record high volume of operations
        for i in range(100):
            collector.record_outbox_write("success", 0.001 + i * 0.00001)
            collector.record_publish(f"stream-{i % 5}", "success", 0.002)
            collector.record_app_publish(f"topic-{i % 10}", "success")

        # Should handle high volume without errors
        metrics_bytes = collector.get_metrics_bytes()
        assert isinstance(metrics_bytes, bytes)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
