"""
Tests for Distributed Autonomy Observability Integration (Track 4)

Tests structured logging, trace context management, and Grafana dashboard metrics.

Test Coverage:
- Structured logging JSON format
- W3C Trace Context generation and propagation
- Trace context hierarchy and child spans
- Dashboard metrics collection and aggregation
- Dashboard JSON export format
- Integration with Phase 5 events
"""

import pytest
import json
from datetime import datetime, UTC
from typing import Dict, Any

from kernel.distributed.observability import (
    EventType,
    TraceContext,
    StructuredLogEntry,
    DistributedAutonomyLogger,
    TraceContextManager,
    DashboardMetric,
    DashboardMetrics,
)
from kernel.distributed.grafana_dashboards import (
    create_cluster_overview_dashboard,
    create_incident_distribution_dashboard,
    create_performance_dashboard,
    export_dashboards_json,
)


class TestEventType:
    """Test EventType enum"""

    def test_event_types_defined(self) -> None:
        """Test all event types are defined"""
        assert EventType.CLUSTER_CREATED.value == "cluster_created"
        assert EventType.LEADER_ELECTED.value == "leader_elected"
        assert EventType.INCIDENT_ROUTED.value == "incident_routed"
        assert EventType.HEALTH_CHECK_EXECUTED.value == "health_check_executed"
        assert len(EventType) == 16

    def test_event_type_values_unique(self) -> None:
        """Test event type values are unique"""
        values = [e.value for e in EventType]
        assert len(values) == len(set(values))


class TestTraceContext:
    """Test W3C Trace Context"""

    def test_create_trace_context(self) -> None:
        """Test creating trace context"""
        ctx = TraceContext()
        assert len(ctx.trace_id) == 32  # UUID hex without dashes
        assert len(ctx.span_id) == 16
        assert ctx.trace_flags == "01"
        assert ctx.parent_id is None

    def test_trace_context_to_header(self) -> None:
        """Test converting trace context to W3C header"""
        ctx = TraceContext(
            trace_id="0af7651916cd43dd8448eb211c80319c",
            span_id="b9c7c989f97918e1",
            trace_flags="01",
        )
        header = ctx.to_header()
        assert header == "00-0af7651916cd43dd8448eb211c80319c-b9c7c989f97918e1-01"
        assert header.startswith("00-")

    def test_trace_context_from_header(self) -> None:
        """Test parsing W3C traceparent header"""
        header = "00-0af7651916cd43dd8448eb211c80319c-b9c7c989f97918e1-01"
        ctx = TraceContext.from_header(header)
        assert ctx.trace_id == "0af7651916cd43dd8448eb211c80319c"
        assert ctx.span_id == "b9c7c989f97918e1"
        assert ctx.trace_flags == "01"

    def test_trace_context_roundtrip(self) -> None:
        """Test trace context header roundtrip"""
        original = TraceContext()
        header = original.to_header()
        restored = TraceContext.from_header(header)
        assert restored.trace_id == original.trace_id
        assert restored.trace_flags == original.trace_flags

    def test_child_span(self) -> None:
        """Test creating child span"""
        parent = TraceContext()
        child = parent.child_span()
        assert child.trace_id == parent.trace_id
        assert child.parent_id == parent.span_id
        assert child.span_id != parent.span_id
        assert len(child.span_id) == 16

    def test_child_span_hierarchy(self) -> None:
        """Test multi-level child spans"""
        root = TraceContext()
        child1 = root.child_span()
        child2 = child1.child_span()
        assert child1.parent_id == root.span_id
        assert child2.parent_id == child1.span_id
        assert child2.trace_id == root.trace_id


class TestStructuredLogEntry:
    """Test StructuredLogEntry"""

    def test_create_log_entry(self) -> None:
        """Test creating log entry"""
        entry = StructuredLogEntry(
            event_type="test_event",
            cluster_id="cluster-1",
            message="Test message",
        )
        assert entry.event_type == "test_event"
        assert entry.cluster_id == "cluster-1"
        assert entry.severity == "info"

    def test_log_entry_to_json(self) -> None:
        """Test converting log entry to JSON"""
        entry = StructuredLogEntry(
            event_type="test_event",
            cluster_id="cluster-1",
            message="Test",
        )
        json_str = entry.to_json()
        data = json.loads(json_str)
        assert data["event_type"] == "test_event"
        assert data["cluster_id"] == "cluster-1"
        assert data["severity"] == "info"

    def test_log_entry_with_trace_context(self) -> None:
        """Test log entry with trace context"""
        trace_ctx = TraceContext()
        entry = StructuredLogEntry(
            event_type="test_event",
            message="Test",
            trace_context=trace_ctx,
        )
        json_str = entry.to_json()
        data = json.loads(json_str)
        assert data["trace"]["trace_id"] == trace_ctx.trace_id
        assert data["trace"]["span_id"] == trace_ctx.span_id

    def test_log_entry_with_metadata(self) -> None:
        """Test log entry with custom metadata"""
        entry = StructuredLogEntry(
            event_type="test_event",
            message="Test",
            metadata={"custom_field": "custom_value", "count": 42},
        )
        json_str = entry.to_json()
        data = json.loads(json_str)
        assert data["custom_field"] == "custom_value"
        assert data["count"] == 42


class TestDistributedAutonomyLogger:
    """Test DistributedAutonomyLogger"""

    def test_create_logger(self) -> None:
        """Test creating logger"""
        logger = DistributedAutonomyLogger("cluster-1")
        assert logger.cluster_id == "cluster-1"

    def test_log_cluster_created(self) -> None:
        """Test logging cluster creation"""
        logger = DistributedAutonomyLogger("cluster-1")
        entry = logger.log_cluster_created("cluster-1", 3)
        assert entry.event_type == EventType.CLUSTER_CREATED.value
        assert entry.cluster_id == "cluster-1"
        assert "3 nodes" in entry.message

    def test_log_node_added(self) -> None:
        """Test logging node addition"""
        logger = DistributedAutonomyLogger("cluster-1")
        entry = logger.log_node_added("node-1", "healthy")
        assert entry.event_type == EventType.NODE_ADDED.value
        assert entry.node_id == "node-1"

    def test_log_leader_elected(self) -> None:
        """Test logging leader election"""
        logger = DistributedAutonomyLogger("cluster-1")
        trace_ctx = TraceContext()
        entry = logger.log_leader_elected("node-1", 5, trace_ctx)
        assert entry.event_type == EventType.LEADER_ELECTED.value
        assert entry.node_id == "node-1"
        assert entry.trace_context == trace_ctx

    def test_log_incident_routed(self) -> None:
        """Test logging incident routing"""
        logger = DistributedAutonomyLogger("cluster-1")
        trace_ctx = TraceContext()
        entry = logger.log_incident_routed(
            "incident-123", "node-1", 45.5, "round_robin", trace_ctx
        )
        assert entry.event_type == EventType.INCIDENT_ROUTED.value
        assert entry.incident_id == "incident-123"
        assert entry.metadata["strategy"] == "round_robin"
        assert entry.metadata["routing_latency_ms"] == 45.5

    def test_log_health_check(self) -> None:
        """Test logging health check"""
        logger = DistributedAutonomyLogger("cluster-1")
        entry = logger.log_health_check("node-1", True, 12.3)
        assert entry.event_type == EventType.HEALTH_CHECK_EXECUTED.value
        assert entry.metadata["healthy"] is True
        assert entry.metadata["latency_ms"] == 12.3

    def test_logger_event_sequence(self) -> None:
        """Test sequence of logging events"""
        logger = DistributedAutonomyLogger("cluster-1")
        entry1 = logger.log_cluster_created("cluster-1", 3)
        entry2 = logger.log_node_added("node-1", "healthy")
        assert entry1.event_type == EventType.CLUSTER_CREATED.value
        assert entry2.event_type == EventType.NODE_ADDED.value


class TestTraceContextManager:
    """Test TraceContextManager"""

    def test_create_trace_context(self) -> None:
        """Test creating trace context"""
        manager = TraceContextManager()
        ctx = manager.create_trace_context("incident-1")
        assert ctx is not None
        assert len(ctx.trace_id) == 32

    def test_get_trace_context(self) -> None:
        """Test retrieving trace context"""
        manager = TraceContextManager()
        created = manager.create_trace_context("incident-1")
        retrieved = manager.get_trace_context("incident-1")
        assert retrieved == created

    def test_get_child_context(self) -> None:
        """Test creating child context"""
        manager = TraceContextManager()
        manager.create_trace_context("incident-1")
        child = manager.get_child_context("incident-1")
        assert child is not None
        assert child.parent_id == manager.get_trace_context("incident-1").span_id

    def test_clear_context(self) -> None:
        """Test clearing trace context"""
        manager = TraceContextManager()
        manager.create_trace_context("incident-1")
        manager.clear_context("incident-1")
        assert manager.get_trace_context("incident-1") is None

    def test_propagate_header(self) -> None:
        """Test propagating trace context from header"""
        manager = TraceContextManager()
        header = "00-0af7651916cd43dd8448eb211c80319c-b9c7c989f97918e1-01"
        manager.propagate_header("incident-1", header)
        ctx = manager.get_trace_context("incident-1")
        assert ctx.trace_id == "0af7651916cd43dd8448eb211c80319c"

    def test_context_cleanup(self) -> None:
        """Test that old contexts are cleaned up"""
        manager = TraceContextManager()
        manager.max_contexts = 3
        manager.create_trace_context("incident-1")
        manager.create_trace_context("incident-2")
        manager.create_trace_context("incident-3")
        manager.create_trace_context("incident-4")
        # Should have cleaned up oldest
        assert len(manager.contexts) <= manager.max_contexts


class TestDashboardMetric:
    """Test DashboardMetric"""

    def test_create_dashboard_metric(self) -> None:
        """Test creating dashboard metric"""
        metric = DashboardMetric(name="active_nodes", value=3.0)
        assert metric.name == "active_nodes"
        assert metric.value == 3.0

    def test_dashboard_metric_with_tags(self) -> None:
        """Test dashboard metric with tags"""
        metric = DashboardMetric(
            name="incidents_routed",
            value=100.0,
            unit="count",
            tags={"strategy": "round_robin"},
        )
        assert metric.tags["strategy"] == "round_robin"


class TestDashboardMetrics:
    """Test DashboardMetrics aggregator"""

    def test_record_cluster_metric(self) -> None:
        """Test recording cluster metric"""
        metrics = DashboardMetrics()
        metrics.record_cluster_metric(
            "active_nodes", 3.0, unit="count", cluster_id="c1"
        )
        overview = metrics.get_cluster_overview("c1")
        assert overview["cluster_id"] == "c1"
        assert len(overview["metrics"]) > 0

    def test_record_incident_metric(self) -> None:
        """Test recording incident metric"""
        metrics = DashboardMetrics()
        metrics.record_incident_metric("routed_count", 100.0, strategy="round_robin")
        overview = metrics.get_incident_distribution_overview()
        assert len(overview["metrics"]) > 0

    def test_record_performance_metric(self) -> None:
        """Test recording performance metric"""
        metrics = DashboardMetrics()
        metrics.record_performance_metric("throughput", 1000.0, unit="incidents/sec")
        overview = metrics.get_performance_overview()
        assert len(overview["metrics"]) > 0

    def test_export_for_dashboard(self) -> None:
        """Test exporting all metrics for dashboard"""
        metrics = DashboardMetrics()
        metrics.record_cluster_metric("active_nodes", 3.0, cluster_id="c1")
        metrics.record_incident_metric("routed_count", 100.0)
        metrics.record_performance_metric("throughput", 1000.0)
        export = metrics.export_for_dashboard()
        assert "cluster" in export
        assert "incident" in export
        assert "performance" in export
        assert "timestamp" in export

    def test_multiple_cluster_metrics(self) -> None:
        """Test metrics for multiple clusters"""
        metrics = DashboardMetrics()
        metrics.record_cluster_metric("active_nodes", 3.0, cluster_id="c1")
        metrics.record_cluster_metric("active_nodes", 5.0, cluster_id="c2")
        export = metrics.export_for_dashboard()
        assert len(export["cluster"]) >= 2


class TestClusterOverviewDashboard:
    """Test cluster overview dashboard"""

    def test_create_cluster_overview_dashboard(self) -> None:
        """Test creating cluster overview dashboard"""
        dashboard = create_cluster_overview_dashboard()
        assert "dashboard" in dashboard
        assert dashboard["dashboard"]["title"]
        assert len(dashboard["dashboard"]["panels"]) > 0

    def test_dashboard_structure(self) -> None:
        """Test dashboard has correct structure"""
        dashboard = create_cluster_overview_dashboard()
        db = dashboard["dashboard"]
        assert "title" in db
        assert "description" in db
        assert "panels" in db
        assert "refresh" in db
        assert "templating" in db

    def test_dashboard_panels(self) -> None:
        """Test dashboard panels"""
        dashboard = create_cluster_overview_dashboard()
        db = dashboard["dashboard"]
        panels = db["panels"]
        assert len(panels) >= 6
        # Check panel types
        panel_types = {p["type"] for p in panels}
        assert "stat" in panel_types
        assert "timeseries" in panel_types

    def test_dashboard_queries(self) -> None:
        """Test dashboard queries are Prometheus-compatible"""
        dashboard = create_cluster_overview_dashboard()
        db = dashboard["dashboard"]
        for panel in db["panels"]:
            if "targets" in panel:
                for target in panel["targets"]:
                    assert "expr" in target


class TestIncidentDistributionDashboard:
    """Test incident distribution dashboard"""

    def test_create_incident_distribution_dashboard(self) -> None:
        """Test creating incident distribution dashboard"""
        dashboard = create_incident_distribution_dashboard()
        assert "dashboard" in dashboard
        assert "Incident Distribution" in dashboard["dashboard"]["title"]

    def test_incident_dashboard_panels(self) -> None:
        """Test incident dashboard has incident-specific panels"""
        dashboard = create_incident_distribution_dashboard()
        db = dashboard["dashboard"]
        panel_titles = {p.get("title") for p in db["panels"]}
        assert any("Incidents" in t for t in panel_titles if t)
        assert any("Routing" in t for t in panel_titles if t)


class TestPerformanceDashboard:
    """Test performance dashboard"""

    def test_create_performance_dashboard(self) -> None:
        """Test creating performance dashboard"""
        dashboard = create_performance_dashboard()
        assert "dashboard" in dashboard
        assert "Performance" in dashboard["dashboard"]["title"]

    def test_performance_dashboard_panels(self) -> None:
        """Test performance dashboard has performance-specific panels"""
        dashboard = create_performance_dashboard()
        db = dashboard["dashboard"]
        panel_titles = {p.get("title") for p in db["panels"]}
        assert any("Throughput" in t for t in panel_titles if t)
        assert any("Dedup" in t for t in panel_titles if t)
        assert any("Latency" in t for t in panel_titles if t)


class TestExportDashboards:
    """Test dashboard export"""

    def test_export_dashboards_json(self) -> None:
        """Test exporting all dashboards"""
        export = export_dashboards_json()
        assert "cluster_overview" in export
        assert "incident_distribution" in export
        assert "performance" in export

    def test_dashboards_are_valid_json(self) -> None:
        """Test all dashboards can be serialized to JSON"""
        export = export_dashboards_json()
        for name, dashboard in export.items():
            json_str = json.dumps(dashboard)
            assert json_str
            parsed = json.loads(json_str)
            assert parsed == dashboard

    def test_dashboards_have_all_required_fields(self) -> None:
        """Test dashboards have required fields"""
        export = export_dashboards_json()
        for name, dashboard in export.items():
            assert "dashboard" in dashboard
            db = dashboard["dashboard"]
            assert "title" in db
            assert "panels" in db
            assert "refresh" in db


class TestIntegrationObservability:
    """Integration tests for observability"""

    def test_logger_with_trace_context(self) -> None:
        """Test logger with trace context manager"""
        logger = DistributedAutonomyLogger("cluster-1")
        manager = TraceContextManager()

        ctx = manager.create_trace_context("incident-1")
        entry = logger.log_incident_routed(
            "incident-1", "node-1", 50.0, "round_robin", ctx
        )

        assert entry.trace_context.trace_id == ctx.trace_id
        child_ctx = manager.get_child_context("incident-1")
        assert child_ctx.parent_id == ctx.span_id

    def test_metrics_with_logged_events(self) -> None:
        """Test dashboard metrics with logged events"""
        logger = DistributedAutonomyLogger("cluster-1")
        metrics = DashboardMetrics()

        logger.log_cluster_created("cluster-1", 3)
        metrics.record_cluster_metric("active_nodes", 3.0, cluster_id="cluster-1")

        export = metrics.export_for_dashboard()
        assert export is not None
        assert "cluster" in export
