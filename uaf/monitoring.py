"""
Monitoring and Observability for Unified Automation Framework.

Provides comprehensive system observability:
- Metrics collection and aggregation
- Distributed tracing with span correlation
- Performance monitoring and profiling
- Health checks and status endpoints
- Alerting system with thresholds
- Real-time dashboards data

Components:
- MetricsCollector: Central metrics aggregation
- Span/Trace: Distributed tracing
- HealthChecker: System health assessment
- AlertManager: Threshold-based alerting
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Any, Callable
from datetime import datetime, timedelta, UTC
import threading
import time
from functools import wraps
from uuid import uuid4
import json

from uaf.audit_logging import AuditLogger, AuditEventType


class MetricType(Enum):
    """Metric types."""
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    TIMER = "timer"


class HealthStatus(Enum):
    """Health status levels."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    CRITICAL = "critical"


class AlertSeverity(Enum):
    """Alert severity levels."""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"
    FATAL = "fatal"


@dataclass
class Metric:
    """Single metric data point."""
    name: str
    metric_type: MetricType
    value: float
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))
    labels: Dict[str, str] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "name": self.name,
            "type": self.metric_type.value,
            "value": self.value,
            "timestamp": self.timestamp.isoformat(),
            "labels": self.labels,
        }


@dataclass
class Span:
    """Distributed trace span."""
    trace_id: str
    span_id: str
    parent_span_id: Optional[str]
    operation: str
    service: str
    start_time: datetime = field(default_factory=lambda: datetime.now(UTC))
    end_time: Optional[datetime] = None
    duration_ms: float = 0.0
    status: str = "pending"  # pending, success, error
    tags: Dict[str, Any] = field(default_factory=dict)
    logs: List[Dict[str, Any]] = field(default_factory=list)
    
    def finish(self, status: str = "success") -> float:
        """Finish span and return duration."""
        self.end_time = datetime.now(UTC)
        self.status = status
        self.duration_ms = (
            (self.end_time - self.start_time).total_seconds() * 1000
        )
        return self.duration_ms
    
    def add_tag(self, key: str, value: Any) -> None:
        """Add span tag."""
        self.tags[key] = value
    
    def add_log(self, message: str, **fields) -> None:
        """Add log to span."""
        self.logs.append({
            "timestamp": datetime.now(UTC).isoformat(),
            "message": message,
            **fields
        })
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "trace_id": self.trace_id,
            "span_id": self.span_id,
            "parent_span_id": self.parent_span_id,
            "operation": self.operation,
            "service": self.service,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_ms": self.duration_ms,
            "status": self.status,
            "tags": self.tags,
        }


@dataclass
class HealthCheckResult:
    """Result of health check."""
    component: str
    status: HealthStatus
    timestamp: datetime = field(default_factory=datetime.utcnow)
    message: str = ""
    metrics: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "component": self.component,
            "status": self.status.value,
            "timestamp": self.timestamp.isoformat(),
            "message": self.message,
            "metrics": self.metrics,
        }


@dataclass
class Alert:
    """Alert triggered by threshold."""
    alert_id: str
    metric_name: str
    severity: AlertSeverity
    threshold: float
    current_value: float
    timestamp: datetime = field(default_factory=datetime.utcnow)
    message: str = ""
    acknowledged: bool = False
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[datetime] = None
    
    def acknowledge(self, user_id: str) -> None:
        """Acknowledge alert."""
        self.acknowledged = True
        self.acknowledged_by = user_id
        self.acknowledged_at = datetime.now(UTC)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "alert_id": self.alert_id,
            "metric_name": self.metric_name,
            "severity": self.severity.value,
            "threshold": self.threshold,
            "current_value": self.current_value,
            "timestamp": self.timestamp.isoformat(),
            "message": self.message,
            "acknowledged": self.acknowledged,
        }


class MetricsCollector:
    """Collects and aggregates metrics."""
    
    def __init__(self):
        """Initialize metrics collector."""
        self._metrics: Dict[str, List[Metric]] = {}
        self._lock = threading.RLock()
        self._counters: Dict[str, float] = {}
        self._gauges: Dict[str, float] = {}
    
    def record_metric(
        self,
        name: str,
        value: float,
        metric_type: MetricType = MetricType.GAUGE,
        labels: Optional[Dict[str, str]] = None
    ) -> None:
        """Record metric."""
        metric = Metric(
            name=name,
            metric_type=metric_type,
            value=value,
            labels=labels or {}
        )
        
        with self._lock:
            if name not in self._metrics:
                self._metrics[name] = []
            self._metrics[name].append(metric)
            
            # Keep last 1000 samples
            if len(self._metrics[name]) > 1000:
                self._metrics[name] = self._metrics[name][-1000:]
    
    def increment_counter(self, name: str, amount: float = 1.0) -> None:
        """Increment counter."""
        with self._lock:
            if name not in self._counters:
                self._counters[name] = 0.0
            self._counters[name] += amount
    
    def set_gauge(self, name: str, value: float) -> None:
        """Set gauge value."""
        with self._lock:
            self._gauges[name] = value
    
    def get_counter(self, name: str) -> float:
        """Get counter value."""
        with self._lock:
            return self._counters.get(name, 0.0)
    
    def get_gauge(self, name: str) -> float:
        """Get gauge value."""
        with self._lock:
            return self._gauges.get(name, 0.0)
    
    def get_metrics(self, name: Optional[str] = None) -> List[Metric]:
        """Get metrics."""
        with self._lock:
            if name:
                return self._metrics.get(name, []).copy()
            all_metrics = []
            for metrics_list in self._metrics.values():
                all_metrics.extend(metrics_list)
            return all_metrics
    
    def get_stats(self) -> Dict[str, Any]:
        """Get metrics statistics."""
        with self._lock:
            metric_count = len(self._metrics)
            total_samples = sum(len(m) for m in self._metrics.values())
            counter_count = len(self._counters)
            gauge_count = len(self._gauges)
            
            # Extract histogram metrics (last value per metric)
            histograms = {}
            for name, metrics in self._metrics.items():
                if metrics:
                    histograms[name] = metrics[-1].value
            
            return {
                "metric_count": metric_count,
                "total_samples": total_samples,
                "counter_count": counter_count,
                "gauge_count": gauge_count,
                "counters": self._counters.copy(),
                "gauges": self._gauges.copy(),
                "histograms": histograms,
            }


class TraceCollector:
    """Collects distributed traces."""
    
    def __init__(self):
        """Initialize trace collector."""
        self._traces: Dict[str, List[Span]] = {}
        self._active_spans: Dict[str, Span] = {}
        self._lock = threading.RLock()
    
    def start_span(
        self,
        operation: str,
        service: str,
        trace_id: Optional[str] = None,
        parent_span_id: Optional[str] = None
    ) -> Span:
        """Start new span."""
        trace_id = trace_id or f"trace_{uuid4().hex[:12]}"
        span_id = f"span_{uuid4().hex[:12]}"
        
        span = Span(
            trace_id=trace_id,
            span_id=span_id,
            parent_span_id=parent_span_id,
            operation=operation,
            service=service
        )
        
        with self._lock:
            if trace_id not in self._traces:
                self._traces[trace_id] = []
            self._active_spans[span_id] = span
        
        return span
    
    def finish_span(self, span_id: str, status: str = "success") -> float:
        """Finish span."""
        with self._lock:
            span = self._active_spans.pop(span_id, None)
            if span:
                duration = span.finish(status)
                self._traces[span.trace_id].append(span)
                return duration
            return 0.0
    
    def get_trace(self, trace_id: str) -> List[Span]:
        """Get all spans for trace."""
        with self._lock:
            return self._traces.get(trace_id, []).copy()
    
    def get_active_spans(self) -> List[Span]:
        """Get all active spans."""
        with self._lock:
            return list(self._active_spans.values())
    
    def get_stats(self) -> Dict[str, Any]:
        """Get trace statistics."""
        with self._lock:
            total_traces = len(self._traces)
            total_spans = sum(len(s) for s in self._traces.values())
            active_spans = len(self._active_spans)
            
            return {
                "total_traces": total_traces,
                "total_spans": total_spans,
                "active_spans": active_spans,
            }


class HealthChecker:
    """Monitors system health."""
    
    def __init__(self):
        """Initialize health checker."""
        self._checks: Dict[str, Callable] = {}
        self._results: Dict[str, HealthCheckResult] = {}
        self._lock = threading.RLock()
    
    def register_check(
        self,
        component: str,
        check_fn: Callable[[], HealthCheckResult]
    ) -> None:
        """Register health check function."""
        with self._lock:
            self._checks[component] = check_fn
    
    def run_checks(self) -> Dict[str, HealthCheckResult]:
        """Run all health checks."""
        results = {}
        
        with self._lock:
            checks = self._checks.copy()
        
        for component, check_fn in checks.items():
            try:
                result = check_fn()
                results[component] = result
            except Exception as e:
                results[component] = HealthCheckResult(
                    component=component,
                    status=HealthStatus.UNHEALTHY,
                    message=str(e)
                )
        
        with self._lock:
            self._results = results
        
        return results
    
    def get_overall_status(self) -> HealthStatus:
        """Get overall system health."""
        with self._lock:
            if not self._results:
                return HealthStatus.HEALTHY
            
            statuses = [r.status for r in self._results.values()]
            
            if HealthStatus.CRITICAL in statuses:
                return HealthStatus.CRITICAL
            elif HealthStatus.UNHEALTHY in statuses:
                return HealthStatus.UNHEALTHY
            elif HealthStatus.DEGRADED in statuses:
                return HealthStatus.DEGRADED
            else:
                return HealthStatus.HEALTHY
    
    def get_health_report(self) -> Dict[str, Any]:
        """Get health report."""
        with self._lock:
            return {
                "overall_status": self.get_overall_status().value,
                "timestamp": datetime.now(UTC).isoformat(),
                "components": {
                    name: result.to_dict()
                    for name, result in self._results.items()
                },
            }


class AlertManager:
    """Manages alerts and thresholds."""
    
    def __init__(self):
        """Initialize alert manager."""
        self._alerts: Dict[str, Alert] = {}
        self._thresholds: Dict[str, tuple[float, AlertSeverity]] = {}
        self._lock = threading.RLock()
    
    def set_threshold(
        self,
        metric_name: str,
        threshold: float,
        severity: AlertSeverity
    ) -> None:
        """Set alert threshold."""
        with self._lock:
            self._thresholds[metric_name] = (threshold, severity)
    
    def check_threshold(self, metric_name: str, value: float) -> Optional[Alert]:
        """Check if metric exceeds threshold."""
        with self._lock:
            if metric_name not in self._thresholds:
                return None
            
            threshold, severity = self._thresholds[metric_name]
            
            if value > threshold:
                alert_id = f"alert_{uuid4().hex[:12]}"
                alert = Alert(
                    alert_id=alert_id,
                    metric_name=metric_name,
                    severity=severity,
                    threshold=threshold,
                    current_value=value,
                    message=f"{metric_name} exceeded threshold: {value} > {threshold}"
                )
                self._alerts[alert_id] = alert
                return alert
            
            return None
    
    def acknowledge_alert(self, alert_id: str, user_id: str) -> bool:
        """Acknowledge alert."""
        with self._lock:
            alert = self._alerts.get(alert_id)
            if alert:
                alert.acknowledge(user_id)
                return True
            return False
    
    def get_active_alerts(self) -> List[Alert]:
        """Get all unacknowledged alerts."""
        with self._lock:
            return [a for a in self._alerts.values() if not a.acknowledged]
    
    def get_all_alerts(self) -> List[Alert]:
        """Get all alerts."""
        with self._lock:
            return list(self._alerts.values())
    
    def get_alert_stats(self) -> Dict[str, Any]:
        """Get alert statistics."""
        with self._lock:
            alerts = list(self._alerts.values())
            active_count = sum(1 for a in alerts if not a.acknowledged)
            acknowledged_count = sum(1 for a in alerts if a.acknowledged)
            
            by_severity = {}
            for alert in alerts:
                sev = alert.severity.value
                if sev not in by_severity:
                    by_severity[sev] = 0
                by_severity[sev] += 1
            
            return {
                "total_alerts": len(alerts),
                "active_alerts": active_count,
                "acknowledged_alerts": acknowledged_count,
                "by_severity": by_severity,
            }


class ObservabilityManager:
    """Central observability coordinator."""
    
    def __init__(self, logger: Optional[AuditLogger] = None):
        """Initialize observability manager."""
        self.metrics = MetricsCollector()
        self.traces = TraceCollector()
        self.health = HealthChecker()
        self.alerts = AlertManager()
        self._logger = logger or AuditLogger()
        self._lock = threading.RLock()
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get complete system status."""
        return {
            "timestamp": datetime.now(UTC).isoformat(),
            "health": self.health.get_health_report(),
            "metrics": self.metrics.get_stats(),
            "traces": self.traces.get_stats(),
            "alerts": self.alerts.get_alert_stats(),
        }
    
    def trace_operation(
        self,
        operation: str,
        service: str
    ):
        """Decorator for tracing operations."""
        def decorator(func):
            @wraps(func)
            def wrapper(*args, **kwargs):
                span = self.traces.start_span(
                    operation=operation,
                    service=service
                )
                
                try:
                    result = func(*args, **kwargs)
                    self.traces.finish_span(span.span_id, "success")
                    return result
                except Exception as e:
                    span.add_log("error", error=str(e))
                    self.traces.finish_span(span.span_id, "error")
                    raise
            
            return wrapper
        return decorator
    
    def measure_performance(self, operation: str):
        """Decorator for performance measurement."""
        def decorator(func):
            @wraps(func)
            def wrapper(*args, **kwargs):
                start_time = time.time()
                try:
                    result = func(*args, **kwargs)
                    duration_ms = (time.time() - start_time) * 1000
                    self.metrics.record_metric(
                        f"{operation}_duration_ms",
                        duration_ms,
                        MetricType.HISTOGRAM
                    )
                    self.metrics.increment_counter(f"{operation}_calls")
                    return result
                except Exception as e:
                    duration_ms = (time.time() - start_time) * 1000
                    self.metrics.increment_counter(f"{operation}_errors")
                    raise
            
            return wrapper
        return decorator
    
    def get_dashboard_data(self) -> Dict[str, Any]:
        """Get data for dashboard visualization."""
        status = self.get_system_status()
        
        return {
            "timestamp": status["timestamp"],
            "overall_health": status["health"]["overall_status"],
            "active_alerts": self.alerts.get_active_alerts(),
            "metrics_summary": status["metrics"],
            "trace_summary": status["traces"],
            "component_health": status["health"]["components"],
        }
