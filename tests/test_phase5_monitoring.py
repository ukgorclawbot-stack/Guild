"""
Comprehensive tests for Monitoring & Observability (Phase 5.9).

Test Coverage:
- Metrics collection (counters, gauges, histograms)
- Distributed tracing with span correlation
- Performance measurement
- Health checks
- Alerting system
- Dashboard data aggregation
- Concurrent operations
"""

import pytest
import time
from datetime import datetime, timedelta
from threading import Thread

from uaf.monitoring import (
    MetricsCollector, TraceCollector, HealthChecker, AlertManager,
    ObservabilityManager, Metric, Span, HealthCheckResult, Alert,
    MetricType, HealthStatus, AlertSeverity
)
from uaf.audit_logging import AuditLogger


class TestMetricsCollector:
    """Test metrics collection."""
    
    def test_record_metric(self):
        """Record metric."""
        collector = MetricsCollector()
        
        collector.record_metric("cpu_usage", 75.5, MetricType.GAUGE)
        
        metrics = collector.get_metrics("cpu_usage")
        assert len(metrics) == 1
        assert metrics[0].value == 75.5
        assert metrics[0].metric_type == MetricType.GAUGE
    
    def test_record_multiple_metrics(self):
        """Record multiple metrics."""
        collector = MetricsCollector()
        
        collector.record_metric("cpu_usage", 75.5)
        collector.record_metric("memory_usage", 1024.0)
        collector.record_metric("disk_usage", 512.0)
        
        all_metrics = collector.get_metrics()
        assert len(all_metrics) >= 3
    
    def test_increment_counter(self):
        """Increment counter."""
        collector = MetricsCollector()
        
        collector.increment_counter("requests")
        collector.increment_counter("requests")
        collector.increment_counter("requests", 5)
        
        count = collector.get_counter("requests")
        assert count == 7
    
    def test_set_gauge(self):
        """Set gauge value."""
        collector = MetricsCollector()
        
        collector.set_gauge("temperature", 72.5)
        value = collector.get_gauge("temperature")
        assert value == 72.5
        
        collector.set_gauge("temperature", 75.0)
        value = collector.get_gauge("temperature")
        assert value == 75.0
    
    def test_metric_with_labels(self):
        """Metrics with labels."""
        collector = MetricsCollector()
        
        collector.record_metric(
            "http_requests",
            100,
            MetricType.COUNTER,
            labels={"method": "GET", "status": "200"}
        )
        
        metrics = collector.get_metrics("http_requests")
        assert metrics[0].labels["method"] == "GET"
    
    def test_metric_to_dict(self):
        """Convert metric to dictionary."""
        metric = Metric(
            name="test_metric",
            metric_type=MetricType.GAUGE,
            value=42.0,
            labels={"env": "prod"}
        )
        
        data = metric.to_dict()
        assert data["name"] == "test_metric"
        assert data["type"] == "gauge"
        assert data["value"] == 42.0
    
    def test_get_stats(self):
        """Get collector statistics."""
        collector = MetricsCollector()
        
        collector.record_metric("metric1", 10)
        collector.record_metric("metric2", 20)
        collector.increment_counter("counter1")
        collector.set_gauge("gauge1", 50)
        
        stats = collector.get_stats()
        assert stats["metric_count"] >= 2
        assert stats["counter_count"] >= 1
        assert stats["gauge_count"] >= 1


class TestTraceCollector:
    """Test distributed tracing."""
    
    def test_start_span(self):
        """Start tracing span."""
        collector = TraceCollector()
        
        span = collector.start_span("database_query", "db_service")
        
        assert span.trace_id is not None
        assert span.span_id is not None
        assert span.operation == "database_query"
        assert span.service == "db_service"
    
    def test_finish_span(self):
        """Finish span."""
        collector = TraceCollector()
        
        span = collector.start_span("operation", "service")
        time.sleep(0.01)
        duration = collector.finish_span(span.span_id)
        
        assert duration > 0
        assert span.status == "success"
    
    def test_span_with_parent(self):
        """Span with parent relationship."""
        collector = TraceCollector()
        
        parent = collector.start_span("parent", "service")
        child = collector.start_span(
            "child",
            "service",
            trace_id=parent.trace_id,
            parent_span_id=parent.span_id
        )
        
        assert child.trace_id == parent.trace_id
        assert child.parent_span_id == parent.span_id
    
    def test_span_tags(self):
        """Add tags to span."""
        span = Span(
            trace_id="trace1",
            span_id="span1",
            parent_span_id=None,
            operation="test",
            service="service"
        )
        
        span.add_tag("user_id", "user123")
        span.add_tag("status", "success")
        
        assert span.tags["user_id"] == "user123"
        assert span.tags["status"] == "success"
    
    def test_span_logs(self):
        """Add logs to span."""
        span = Span(
            trace_id="trace1",
            span_id="span1",
            parent_span_id=None,
            operation="test",
            service="service"
        )
        
        span.add_log("Starting operation")
        span.add_log("Processing", step=1)
        
        assert len(span.logs) == 2
    
    def test_get_trace(self):
        """Get all spans for trace."""
        collector = TraceCollector()
        
        trace_id = f"trace_{uuid4().hex[:12]}"
        span1 = collector.start_span("op1", "svc", trace_id=trace_id)
        span2 = collector.start_span("op2", "svc", trace_id=trace_id)
        
        collector.finish_span(span1.span_id)
        collector.finish_span(span2.span_id)
        
        trace = collector.get_trace(trace_id)
        assert len(trace) >= 2
    
    def test_get_stats(self):
        """Get trace statistics."""
        collector = TraceCollector()
        
        span1 = collector.start_span("op1", "svc1")
        span2 = collector.start_span("op2", "svc2")
        
        collector.finish_span(span1.span_id)
        
        stats = collector.get_stats()
        assert stats["total_spans"] >= 1
        assert stats["active_spans"] >= 1


class TestHealthChecker:
    """Test health checks."""
    
    def test_register_check(self):
        """Register health check."""
        checker = HealthChecker()
        
        def check_database():
            return HealthCheckResult(
                component="database",
                status=HealthStatus.HEALTHY
            )
        
        checker.register_check("database", check_database)
        
        # Check is registered
        results = checker.run_checks()
        assert "database" in results
    
    def test_health_check_healthy(self):
        """Healthy component check."""
        checker = HealthChecker()
        
        def check():
            return HealthCheckResult(
                component="api",
                status=HealthStatus.HEALTHY,
                message="All systems operational"
            )
        
        checker.register_check("api", check)
        results = checker.run_checks()
        
        assert results["api"].status == HealthStatus.HEALTHY
    
    def test_health_check_unhealthy(self):
        """Unhealthy component check."""
        checker = HealthChecker()
        
        def check():
            return HealthCheckResult(
                component="cache",
                status=HealthStatus.UNHEALTHY,
                message="Cache connection failed"
            )
        
        checker.register_check("cache", check)
        results = checker.run_checks()
        
        assert results["cache"].status == HealthStatus.UNHEALTHY
    
    def test_overall_status(self):
        """Get overall system health."""
        checker = HealthChecker()
        
        def check1():
            return HealthCheckResult("comp1", HealthStatus.HEALTHY)
        
        def check2():
            return HealthCheckResult("comp2", HealthStatus.DEGRADED)
        
        checker.register_check("comp1", check1)
        checker.register_check("comp2", check2)
        
        checker.run_checks()
        overall = checker.get_overall_status()
        
        assert overall == HealthStatus.DEGRADED
    
    def test_health_report(self):
        """Get health report."""
        checker = HealthChecker()
        
        def check():
            return HealthCheckResult(
                component="db",
                status=HealthStatus.HEALTHY,
                metrics={"response_time_ms": 5}
            )
        
        checker.register_check("db", check)
        checker.run_checks()
        
        report = checker.get_health_report()
        assert "overall_status" in report
        assert "components" in report


class TestAlertManager:
    """Test alert management."""
    
    def test_set_threshold(self):
        """Set alert threshold."""
        manager = AlertManager()
        
        manager.set_threshold(
            "cpu_usage",
            80.0,
            AlertSeverity.CRITICAL
        )
        
        alert = manager.check_threshold("cpu_usage", 85.0)
        assert alert is not None
        assert alert.current_value == 85.0
    
    def test_threshold_not_exceeded(self):
        """No alert when below threshold."""
        manager = AlertManager()
        
        manager.set_threshold("memory", 90.0, AlertSeverity.WARNING)
        
        alert = manager.check_threshold("memory", 75.0)
        assert alert is None
    
    def test_threshold_exceeded(self):
        """Alert when threshold exceeded."""
        manager = AlertManager()
        
        manager.set_threshold("disk", 95.0, AlertSeverity.CRITICAL)
        
        alert = manager.check_threshold("disk", 98.0)
        assert alert is not None
        assert alert.severity == AlertSeverity.CRITICAL
    
    def test_acknowledge_alert(self):
        """Acknowledge alert."""
        manager = AlertManager()
        
        manager.set_threshold("cpu", 80.0, AlertSeverity.WARNING)
        alert = manager.check_threshold("cpu", 85.0)
        
        result = manager.acknowledge_alert(alert.alert_id, "admin")
        assert result
        assert alert.acknowledged
    
    def test_get_active_alerts(self):
        """Get unacknowledged alerts."""
        manager = AlertManager()
        
        manager.set_threshold("metric1", 100, AlertSeverity.WARNING)
        alert1 = manager.check_threshold("metric1", 150)
        
        manager.set_threshold("metric2", 100, AlertSeverity.WARNING)
        alert2 = manager.check_threshold("metric2", 150)
        
        manager.acknowledge_alert(alert1.alert_id, "admin")
        
        active = manager.get_active_alerts()
        assert len(active) >= 1
    
    def test_alert_stats(self):
        """Get alert statistics."""
        manager = AlertManager()
        
        manager.set_threshold("m1", 50, AlertSeverity.WARNING)
        manager.set_threshold("m2", 50, AlertSeverity.CRITICAL)
        
        alert1 = manager.check_threshold("m1", 60)
        alert2 = manager.check_threshold("m2", 60)
        
        manager.acknowledge_alert(alert1.alert_id, "user")
        
        stats = manager.get_alert_stats()
        assert stats["total_alerts"] >= 2
        assert stats["acknowledged_alerts"] >= 1


class TestObservabilityManager:
    """Test central observability coordination."""
    
    def test_create_manager(self):
        """Create observability manager."""
        manager = ObservabilityManager()
        
        assert manager.metrics is not None
        assert manager.traces is not None
        assert manager.health is not None
        assert manager.alerts is not None
    
    def test_system_status(self):
        """Get system status."""
        manager = ObservabilityManager()
        
        manager.metrics.record_metric("test", 42)
        
        status = manager.get_system_status()
        assert "timestamp" in status
        assert "health" in status
        assert "metrics" in status
        assert "alerts" in status
    
    def test_trace_operation_decorator(self):
        """Trace operation decorator."""
        manager = ObservabilityManager()
        
        @manager.trace_operation("test_op", "test_service")
        def test_function():
            return "result"
        
        result = test_function()
        assert result == "result"
        
        stats = manager.traces.get_stats()
        assert stats["total_spans"] >= 1
    
    def test_measure_performance_decorator(self):
        """Performance measurement decorator."""
        manager = ObservabilityManager()
        
        @manager.measure_performance("slow_operation")
        def slow_op():
            time.sleep(0.01)
            return "done"
        
        result = slow_op()
        assert result == "done"
        
        stats = manager.metrics.get_stats()
        assert "slow_operation_duration_ms" in str(stats)
    
    def test_dashboard_data(self):
        """Get dashboard data."""
        manager = ObservabilityManager()
        
        manager.metrics.record_metric("cpu", 50)
        manager.alerts.set_threshold("cpu", 80, AlertSeverity.WARNING)
        
        dashboard = manager.get_dashboard_data()
        assert "timestamp" in dashboard
        assert "overall_health" in dashboard
        assert "metrics_summary" in dashboard


class TestIntegration:
    """Integration tests."""
    
    def test_complete_monitoring_flow(self):
        """Complete monitoring workflow."""
        manager = ObservabilityManager()
        
        # Record metrics
        manager.metrics.record_metric("requests_per_second", 100)
        manager.metrics.increment_counter("total_requests", 1000)
        manager.metrics.set_gauge("active_connections", 50)
        
        # Set up health check
        def check_api():
            return HealthCheckResult(
                component="api",
                status=HealthStatus.HEALTHY,
                metrics={"latency_ms": 15}
            )
        
        manager.health.register_check("api", check_api)
        manager.health.run_checks()
        
        # Set up alerts
        manager.alerts.set_threshold(
            "requests_per_second",
            200,
            AlertSeverity.WARNING
        )
        
        # Get system view
        status = manager.get_system_status()
        assert status is not None
        assert "health" in status
        assert "metrics" in status
    
    def test_trace_with_metrics(self):
        """Trace operations with metrics."""
        manager = ObservabilityManager()
        
        @manager.measure_performance("db_query")
        @manager.trace_operation("query", "database")
        def database_query():
            time.sleep(0.01)
            return {"result": "data"}
        
        result = database_query()
        assert result["result"] == "data"
        
        metrics_stats = manager.metrics.get_stats()
        trace_stats = manager.traces.get_stats()
        
        assert trace_stats["total_spans"] >= 1
        assert "db_query_calls" in str(metrics_stats)


class TestConcurrency:
    """Test concurrent monitoring."""
    
    def test_concurrent_metrics(self):
        """Record metrics concurrently."""
        collector = MetricsCollector()
        
        def record_metrics(thread_id):
            for i in range(10):
                collector.record_metric(
                    f"metric_{thread_id}",
                    i * 10
                )
        
        threads = []
        for i in range(5):
            t = Thread(target=record_metrics, args=(i,))
            threads.append(t)
            t.start()
        
        for t in threads:
            t.join()
        
        stats = collector.get_stats()
        assert stats["metric_count"] >= 5
    
    def test_concurrent_spans(self):
        """Create spans concurrently."""
        collector = TraceCollector()
        
        def create_spans(thread_id):
            for i in range(5):
                span = collector.start_span(f"op_{i}", f"svc_{thread_id}")
                collector.finish_span(span.span_id)
        
        threads = []
        for i in range(3):
            t = Thread(target=create_spans, args=(i,))
            threads.append(t)
            t.start()
        
        for t in threads:
            t.join()
        
        stats = collector.get_stats()
        assert stats["total_spans"] >= 15


class TestPhase59Metrics:
    """Phase 5.9 overall metrics."""
    
    def test_phase_59_summary(self):
        """Verify Phase 5.9 implementation."""
        manager = ObservabilityManager()
        
        # Verify all components exist and work
        manager.metrics.record_metric("test", 1)
        span = manager.traces.start_span("test", "service")
        manager.health.register_check(
            "test",
            lambda: HealthCheckResult("test", HealthStatus.HEALTHY)
        )
        manager.alerts.set_threshold("test", 10, AlertSeverity.WARNING)
        
        status = manager.get_system_status()
        assert "health" in status
        assert "metrics" in status
        assert "traces" in status
        assert "alerts" in status


# Import for concurrent tests
from uuid import uuid4
