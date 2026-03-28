#!/usr/bin/env python3
"""Tests for custom metrics registry."""

import pytest
from datetime import datetime, timezone
import time
from core.metrics.custom_registry import (
    CustomMetricsRegistry,
    CustomMetricSchema,
    CustomMetricEntry,
    MetricType,
    get_custom_metrics_registry,
)


class TestMetricSchema:
    """Test CustomMetricSchema validation."""

    def test_valid_gauge_schema(self):
        """Test valid gauge schema."""
        schema = CustomMetricSchema(
            metric_name="request_latency",
            metric_type=MetricType.GAUGE,
            value=42.5,
            labels={"service": "api", "endpoint": "/health"},
        )
        is_valid, error = schema.validate()
        assert is_valid, error

    def test_valid_counter_schema(self):
        """Test valid counter schema."""
        schema = CustomMetricSchema(
            metric_name="total_requests",
            metric_type=MetricType.COUNTER,
            value=100,
        )
        is_valid, error = schema.validate()
        assert is_valid, error

    def test_valid_histogram_schema(self):
        """Test valid histogram schema."""
        schema = CustomMetricSchema(
            metric_name="response_time_ms",
            metric_type=MetricType.HISTOGRAM,
            value=235.0,
            unit="ms",
            help_text="Response time in milliseconds",
        )
        is_valid, error = schema.validate()
        assert is_valid, error

    def test_invalid_metric_name_empty(self):
        """Test empty metric name."""
        schema = CustomMetricSchema(
            metric_name="",
            metric_type=MetricType.GAUGE,
            value=1.0,
        )
        is_valid, error = schema.validate()
        assert not is_valid
        assert "metric_name must be non-empty" in error

    def test_invalid_metric_name_invalid_chars(self):
        """Test metric name with invalid characters."""
        schema = CustomMetricSchema(
            metric_name="metric-name",
            metric_type=MetricType.GAUGE,
            value=1.0,
        )
        is_valid, error = schema.validate()
        assert not is_valid
        assert "alphanumeric and underscore" in error

    def test_invalid_metric_name_starts_with_digit(self):
        """Test metric name starting with digit."""
        schema = CustomMetricSchema(
            metric_name="123metric",
            metric_type=MetricType.GAUGE,
            value=1.0,
        )
        is_valid, error = schema.validate()
        assert not is_valid
        assert "cannot start with digit" in error

    def test_invalid_value_not_numeric(self):
        """Test non-numeric value."""
        schema = CustomMetricSchema(
            metric_name="metric",
            metric_type=MetricType.GAUGE,
            value="not_a_number",  # type: ignore
        )
        is_valid, error = schema.validate()
        assert not is_valid
        assert "value must be numeric" in error

    def test_invalid_labels_not_dict(self):
        """Test labels not a dictionary."""
        schema = CustomMetricSchema(
            metric_name="metric",
            metric_type=MetricType.GAUGE,
            value=1.0,
            labels=["not", "a", "dict"],  # type: ignore
        )
        is_valid, error = schema.validate()
        assert not is_valid
        assert "labels must be dictionary" in error

    def test_invalid_too_many_labels(self):
        """Test too many labels (>10)."""
        labels = {f"label_{i}": f"value_{i}" for i in range(12)}
        schema = CustomMetricSchema(
            metric_name="metric",
            metric_type=MetricType.GAUGE,
            value=1.0,
            labels=labels,
        )
        is_valid, error = schema.validate()
        assert not is_valid
        assert "maximum 10 labels" in error

    def test_schema_to_dict(self):
        """Test schema conversion to dict."""
        schema = CustomMetricSchema(
            metric_name="test_metric",
            metric_type=MetricType.GAUGE,
            value=42.0,
            labels={"env": "prod"},
            unit="seconds",
        )
        result = schema.to_dict()
        assert result["metric_name"] == "test_metric"
        assert result["metric_type"] == MetricType.GAUGE
        assert result["value"] == 42.0
        assert result["labels"] == {"env": "prod"}
        assert result["unit"] == "seconds"


class TestCustomMetricEntry:
    """Test CustomMetricEntry TTL and expiration."""

    def test_entry_not_expired(self):
        """Test entry hasn't expired."""
        schema = CustomMetricSchema(
            metric_name="test",
            metric_type=MetricType.GAUGE,
            value=1.0,
        )
        entry = CustomMetricEntry(
            schema=schema,
            created_at=datetime.now(timezone.utc).timestamp(),
            ttl_seconds=3600,
        )
        assert not entry.is_expired()

    def test_entry_expired(self):
        """Test entry has expired."""
        schema = CustomMetricSchema(
            metric_name="test",
            metric_type=MetricType.GAUGE,
            value=1.0,
        )
        now = datetime.now(timezone.utc).timestamp()
        entry = CustomMetricEntry(
            schema=schema,
            created_at=now - 7200,  # 2 hours ago
            ttl_seconds=3600,  # 1 hour TTL
        )
        assert entry.is_expired()

    def test_time_to_live(self):
        """Test TTL calculation."""
        schema = CustomMetricSchema(
            metric_name="test",
            metric_type=MetricType.GAUGE,
            value=1.0,
        )
        now = datetime.now(timezone.utc).timestamp()
        entry = CustomMetricEntry(
            schema=schema,
            created_at=now - 600,  # 10 minutes ago
            ttl_seconds=3600,  # 1 hour TTL
        )
        ttl = entry.time_to_live()
        assert 2990 < ttl < 3010  # ~50 minutes remaining (with timing tolerance)


class TestCustomMetricsRegistry:
    """Test CustomMetricsRegistry functionality."""

    @pytest.fixture
    def registry(self):
        """Create a fresh registry for each test."""
        return CustomMetricsRegistry()

    def test_submit_valid_gauge(self, registry):
        """Test submitting a valid gauge metric."""
        success, error = registry.submit_metric(
            metric_name="request_latency_ms",
            metric_type=MetricType.GAUGE,
            value=42.5,
            labels={"service": "api"},
            help_text="Request latency in milliseconds",
        )
        assert success, error
        assert "request_latency_ms" in registry.metrics

    def test_submit_counter_string_type(self, registry):
        """Test submitting counter with string type."""
        success, error = registry.submit_metric(
            metric_name="total_requests",
            metric_type="counter",
            value=100,
        )
        assert success, error
        assert "total_requests" in registry.metrics

    def test_submit_histogram(self, registry):
        """Test submitting histogram metric."""
        success, error = registry.submit_metric(
            metric_name="response_time_seconds",
            metric_type=MetricType.HISTOGRAM,
            value=2.35,
            unit="seconds",
        )
        assert success, error
        assert "response_time_seconds" in registry.metrics

    def test_submit_with_custom_ttl(self, registry):
        """Test submitting with custom TTL."""
        success, error = registry.submit_metric(
            metric_name="temp_metric",
            metric_type=MetricType.GAUGE,
            value=1.0,
            ttl_seconds=60,  # 1 minute TTL
        )
        assert success, error
        entry = registry.metrics["temp_metric"]
        assert entry.ttl_seconds == 60

    def test_submit_invalid_metric_type(self, registry):
        """Test submitting with invalid metric type."""
        success, error = registry.submit_metric(
            metric_name="metric",
            metric_type="invalid_type",  # type: ignore
            value=1.0,
        )
        assert not success
        assert "Invalid metric_type" in error

    def test_submit_invalid_schema(self, registry):
        """Test submitting invalid schema."""
        success, error = registry.submit_metric(
            metric_name="123metric",  # Invalid: starts with digit
            metric_type=MetricType.GAUGE,
            value=1.0,
        )
        assert not success
        assert "cannot start with digit" in error

    def test_submit_multiple_metrics(self, registry):
        """Test submitting multiple metrics."""
        for i in range(5):
            success, error = registry.submit_metric(
                metric_name=f"metric_{i}",
                metric_type=MetricType.GAUGE,
                value=float(i),
            )
            assert success, error

        assert len(registry.metrics) == 5

    def test_submit_at_capacity(self, registry):
        """Test submitting when at max capacity."""
        # Fill registry to capacity
        for i in range(CustomMetricsRegistry.MAX_METRICS):
            registry.submit_metric(
                metric_name=f"metric_{i}",
                metric_type=MetricType.GAUGE,
                value=float(i),
            )

        # Try to add one more
        success, error = registry.submit_metric(
            metric_name="overflow_metric",
            metric_type=MetricType.GAUGE,
            value=1.0,
        )
        assert not success
        assert "Registry full" in error

    def test_get_metric_exists(self, registry):
        """Test getting an existing metric."""
        registry.submit_metric(
            metric_name="test_metric",
            metric_type=MetricType.GAUGE,
            value=42.0,
        )

        entry = registry.get_metric("test_metric")
        assert entry is not None
        assert entry.schema.value == 42.0

    def test_get_metric_not_exists(self, registry):
        """Test getting non-existent metric."""
        entry = registry.get_metric("nonexistent")
        assert entry is None

    def test_get_metric_expired(self, registry):
        """Test getting expired metric."""
        now = datetime.now(timezone.utc).timestamp()

        # Add a metric that's already expired
        schema = CustomMetricSchema(
            metric_name="expired_metric",
            metric_type=MetricType.GAUGE,
            value=1.0,
        )
        entry = CustomMetricEntry(
            schema=schema,
            created_at=now - 7200,  # 2 hours ago
            ttl_seconds=3600,  # 1 hour TTL
        )
        registry.metrics["expired_metric"] = entry

        # Getting it should clean it up
        result = registry.get_metric("expired_metric")
        assert result is None
        assert "expired_metric" not in registry.metrics

    def test_list_metrics(self, registry):
        """Test listing all metrics."""
        registry.submit_metric(
            metric_name="metric_1",
            metric_type=MetricType.GAUGE,
            value=1.0,
            help_text="First metric",
        )
        registry.submit_metric(
            metric_name="metric_2",
            metric_type=MetricType.COUNTER,
            value=100,
            unit="count",
        )

        metrics = registry.list_metrics()
        assert len(metrics) == 2

        names = [m["metric_name"] for m in metrics]
        assert "metric_1" in names
        assert "metric_2" in names

        # Check metadata
        metric_1 = next(m for m in metrics if m["metric_name"] == "metric_1")
        assert metric_1["metric_type"] == "gauge"
        assert metric_1["value"] == 1.0
        assert metric_1["help_text"] == "First metric"

    def test_list_metrics_excludes_expired(self, registry):
        """Test that expired metrics are excluded from list."""
        now = datetime.now(timezone.utc).timestamp()

        # Add active metric
        registry.submit_metric(
            metric_name="active_metric",
            metric_type=MetricType.GAUGE,
            value=1.0,
        )

        # Add expired metric
        schema = CustomMetricSchema(
            metric_name="expired_metric",
            metric_type=MetricType.GAUGE,
            value=2.0,
        )
        entry = CustomMetricEntry(
            schema=schema,
            created_at=now - 7200,
            ttl_seconds=3600,
        )
        registry.metrics["expired_metric"] = entry

        metrics = registry.list_metrics()
        assert len(metrics) == 1
        assert metrics[0]["metric_name"] == "active_metric"

    def test_delete_metric_exists(self, registry):
        """Test deleting an existing metric."""
        registry.submit_metric(
            metric_name="to_delete",
            metric_type=MetricType.GAUGE,
            value=1.0,
        )

        result = registry.delete_metric("to_delete")
        assert result is True
        assert "to_delete" not in registry.metrics

    def test_delete_metric_not_exists(self, registry):
        """Test deleting non-existent metric."""
        result = registry.delete_metric("nonexistent")
        assert result is False

    def test_cleanup(self, registry):
        """Test cleanup of expired metrics."""
        now = datetime.now(timezone.utc).timestamp()

        # Add mix of active and expired metrics
        registry.submit_metric(
            metric_name="active_1",
            metric_type=MetricType.GAUGE,
            value=1.0,
        )
        registry.submit_metric(
            metric_name="active_2",
            metric_type=MetricType.GAUGE,
            value=2.0,
        )

        for i in range(3):
            schema = CustomMetricSchema(
                metric_name=f"expired_{i}",
                metric_type=MetricType.GAUGE,
                value=float(i),
            )
            entry = CustomMetricEntry(
                schema=schema,
                created_at=now - 7200,
                ttl_seconds=3600,
            )
            registry.metrics[f"expired_{i}"] = entry

        removed = registry.cleanup()
        assert removed == 3
        assert len(registry.metrics) == 2
        assert "active_1" in registry.metrics
        assert "active_2" in registry.metrics

    def test_cleanup_periodic(self, registry):
        """Test automatic periodic cleanup."""
        now = datetime.now(timezone.utc).timestamp()
        registry.last_cleanup = now

        # Add expired metric
        schema = CustomMetricSchema(
            metric_name="expired",
            metric_type=MetricType.GAUGE,
            value=1.0,
        )
        entry = CustomMetricEntry(
            schema=schema,
            created_at=now - 7200,
            ttl_seconds=3600,
        )
        registry.metrics["expired"] = entry

        # Manually advance time
        registry.last_cleanup = now - CustomMetricsRegistry.CLEANUP_INTERVAL_SECONDS - 1

        # Call _cleanup_if_needed
        registry._cleanup_if_needed()

        # Expired metric should be removed
        assert "expired" not in registry.metrics

    def test_get_stats(self, registry):
        """Test getting registry statistics."""
        registry.submit_metric(
            metric_name="gauge_metric",
            metric_type=MetricType.GAUGE,
            value=1.0,
        )
        registry.submit_metric(
            metric_name="counter_metric",
            metric_type=MetricType.COUNTER,
            value=100,
        )
        registry.submit_metric(
            metric_name="histogram_metric",
            metric_type=MetricType.HISTOGRAM,
            value=5.0,
        )

        stats = registry.get_stats()
        assert stats["total_metrics"] == 3
        assert stats["max_capacity"] == CustomMetricsRegistry.MAX_METRICS
        assert stats["metrics_by_type"]["gauge"] == 1
        assert stats["metrics_by_type"]["counter"] == 1
        assert stats["metrics_by_type"]["histogram"] == 1
        assert stats["metrics_available"] is True
        assert "last_cleanup" in stats

    def test_get_stats_empty_registry(self, registry):
        """Test statistics for empty registry."""
        stats = registry.get_stats()
        assert stats["total_metrics"] == 0
        assert stats["capacity_used_percent"] == 0.0
        assert stats["metrics_by_type"] == {}


class TestGlobalSingleton:
    """Test global registry singleton."""

    def test_get_global_registry(self):
        """Test getting global singleton instance."""
        registry1 = get_custom_metrics_registry()
        registry2 = get_custom_metrics_registry()

        assert registry1 is registry2

    def test_singleton_persistent_across_calls(self):
        """Test that data persists across singleton calls."""
        registry1 = get_custom_metrics_registry()
        registry1.submit_metric(
            metric_name="persistent_metric",
            metric_type=MetricType.GAUGE,
            value=42.0,
        )

        registry2 = get_custom_metrics_registry()
        entry = registry2.get_metric("persistent_metric")

        assert entry is not None
        assert entry.schema.value == 42.0


class TestIntegration:
    """Integration tests with realistic workflows."""

    def test_business_metrics_workflow(self):
        """Test realistic business metrics submission workflow."""
        registry = CustomMetricsRegistry()

        # Team A submits API performance metrics
        registry.submit_metric(
            metric_name="api_conversion_rate",
            metric_type=MetricType.GAUGE,
            value=0.85,
            labels={"region": "us-east", "product": "premium"},
            unit="percent",
            help_text="Signup conversion rate",
        )

        # Team B submits database metrics
        registry.submit_metric(
            metric_name="db_query_latency_p99",
            metric_type=MetricType.HISTOGRAM,
            value=125.5,
            labels={"table": "users"},
            unit="ms",
            help_text="99th percentile query latency",
        )

        # Team C submits event processing metrics
        registry.submit_metric(
            metric_name="event_processing_backlog",
            metric_type=MetricType.GAUGE,
            value=5432,
            labels={"event_type": "user_action"},
            unit="count",
            help_text="Unprocessed event count",
        )

        # List all metrics
        metrics = registry.list_metrics()
        assert len(metrics) == 3

        # Get registry stats
        stats = registry.get_stats()
        assert stats["total_metrics"] == 3
        assert stats["capacity_used_percent"] > 0.0

    def test_anomaly_detection_foundation(self):
        """Test metrics setup for anomaly detection."""
        registry = CustomMetricsRegistry()

        # Submit metrics that would feed anomaly detection
        metrics_data = [
            ("request_latency_p50", MetricType.GAUGE, 45.0),
            ("request_latency_p95", MetricType.GAUGE, 150.0),
            ("request_latency_p99", MetricType.GAUGE, 250.0),
            ("error_rate_percent", MetricType.GAUGE, 0.5),
            ("cpu_usage_percent", MetricType.GAUGE, 65.0),
            ("memory_usage_bytes", MetricType.GAUGE, 2147483648),  # 2GB
        ]

        for metric_name, metric_type, value in metrics_data:
            success, error = registry.submit_metric(
                metric_name=metric_name,
                metric_type=metric_type,
                value=value,
                labels={"service": "api"},
            )
            assert success, error

        # Verify all metrics are accessible
        for metric_name, _, _ in metrics_data:
            entry = registry.get_metric(metric_name)
            assert entry is not None
