"""
Orchestration Metrics Data Models

This module defines data models for tracking orchestration performance,
including metrics collection, analysis, and reporting.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional
from enum import Enum
import time


class MetricType(Enum):
    """Types of orchestration metrics"""

    DISCOVERY = "discovery"
    SYNTHESIS = "synthesis"
    DEPLOYMENT = "deployment"
    PERFORMANCE = "performance"
    RESOURCE = "resource"
    USER_SATISFACTION = "user_satisfaction"


class MetricStatus(Enum):
    """Status of metric collection"""

    ACTIVE = "active"
    INACTIVE = "inactive"
    ERROR = "error"
    DEPRECATED = "deprecated"


@dataclass
class PerformanceMetric:
    """Individual performance metric"""

    metric_id: str
    metric_name: str
    metric_type: MetricType
    value: float
    unit: str
    timestamp: float
    metadata: Dict[str, Any] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {
            "metric_id": self.metric_id,
            "metric_name": self.metric_name,
            "metric_type": self.metric_type.value,
            "value": self.value,
            "unit": self.unit,
            "timestamp": self.timestamp,
            "metadata": self.metadata,
            "tags": self.tags,
        }


@dataclass
class MetricThreshold:
    """Threshold configuration for metrics"""

    metric_name: str
    warning_threshold: float
    critical_threshold: float
    comparison_operator: str  # "gt", "lt", "eq", "gte", "lte"
    enabled: bool = True

    def evaluate(self, value: float) -> str:
        """Evaluate threshold against value"""
        if not self.enabled:
            return "ok"

        if self.comparison_operator == "gt":
            if value > self.critical_threshold:
                return "critical"
            elif value > self.warning_threshold:
                return "warning"
        elif self.comparison_operator == "lt":
            if value < self.critical_threshold:
                return "critical"
            elif value < self.warning_threshold:
                return "warning"
        elif self.comparison_operator == "gte":
            if value >= self.critical_threshold:
                return "critical"
            elif value >= self.warning_threshold:
                return "warning"
        elif self.comparison_operator == "lte":
            if value <= self.critical_threshold:
                return "critical"
            elif value <= self.warning_threshold:
                return "warning"

        return "ok"


@dataclass
class MetricAlert:
    """Alert generated from metric threshold violation"""

    alert_id: str
    metric_name: str
    alert_level: str  # "warning", "critical"
    current_value: float
    threshold_value: float
    message: str
    timestamp: float
    resolved: bool = False
    resolution_timestamp: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {
            "alert_id": self.alert_id,
            "metric_name": self.metric_name,
            "alert_level": self.alert_level,
            "current_value": self.current_value,
            "threshold_value": self.threshold_value,
            "message": self.message,
            "timestamp": self.timestamp,
            "resolved": self.resolved,
            "resolution_timestamp": self.resolution_timestamp,
        }


@dataclass
class OrchestrationSession:
    """Orchestration session tracking"""

    session_id: str
    session_type: str  # "discovery", "synthesis", "deployment"
    start_time: float
    end_time: Optional[float] = None
    status: str = "active"  # "active", "completed", "failed"
    metrics: List[PerformanceMetric] = field(default_factory=list)
    alerts: List[MetricAlert] = field(default_factory=list)

    @property
    def duration(self) -> float:
        """Get session duration"""
        if self.end_time:
            return self.end_time - self.start_time
        return time.time() - self.start_time

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {
            "session_id": self.session_id,
            "session_type": self.session_type,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "status": self.status,
            "duration": self.duration,
            "metrics_count": len(self.metrics),
            "alerts_count": len(self.alerts),
        }


@dataclass
class OrchestrationMetrics:
    """Comprehensive orchestration metrics collection"""

    metrics: List[PerformanceMetric] = field(default_factory=list)
    thresholds: List[MetricThreshold] = field(default_factory=list)
    alerts: List[MetricAlert] = field(default_factory=list)
    sessions: List[OrchestrationSession] = field(default_factory=list)
    collection_start_time: float = field(default_factory=time.time)

    def add_metric(self, metric: PerformanceMetric):
        """Add a new metric"""
        self.metrics.append(metric)

        # Check thresholds
        for threshold in self.thresholds:
            if threshold.metric_name == metric.metric_name:
                alert_level = threshold.evaluate(metric.value)
                if alert_level in ["warning", "critical"]:
                    alert = MetricAlert(
                        alert_id=f"alert_{int(time.time())}_{len(self.alerts)}",
                        metric_name=metric.metric_name,
                        alert_level=alert_level,
                        current_value=metric.value,
                        threshold_value=(
                            threshold.warning_threshold
                            if alert_level == "warning"
                            else threshold.critical_threshold
                        ),
                        message=f"Metric {metric.metric_name} is {alert_level}: {metric.value} {metric.unit}",
                        timestamp=time.time(),
                    )
                    self.alerts.append(alert)

    def get_metrics_by_type(self, metric_type: MetricType) -> List[PerformanceMetric]:
        """Get metrics by type"""
        return [m for m in self.metrics if m.metric_type == metric_type]

    def get_active_alerts(self) -> List[MetricAlert]:
        """Get unresolved alerts"""
        return [a for a in self.alerts if not a.resolved]

    def get_session_metrics(self, session_id: str) -> List[PerformanceMetric]:
        """Get metrics for a specific session"""
        session = next((s for s in self.sessions if s.session_id == session_id), None)
        return session.metrics if session else []

    def get_summary(self) -> Dict[str, Any]:
        """Get metrics summary"""
        total_metrics = len(self.metrics)
        active_alerts = len(self.get_active_alerts())
        active_sessions = len([s for s in self.sessions if s.status == "active"])

        # Calculate average values by metric type
        type_averages = {}
        for metric_type in MetricType:
            type_metrics = self.get_metrics_by_type(metric_type)
            if type_metrics:
                type_averages[metric_type.value] = {
                    "count": len(type_metrics),
                    "average_value": sum(m.value for m in type_metrics)
                    / len(type_metrics),
                    "latest_value": type_metrics[-1].value if type_metrics else 0,
                }

        return {
            "collection_duration_hours": (time.time() - self.collection_start_time)
            / 3600,
            "total_metrics": total_metrics,
            "active_alerts": active_alerts,
            "active_sessions": active_sessions,
            "completed_sessions": len(
                [s for s in self.sessions if s.status == "completed"]
            ),
            "failed_sessions": len([s for s in self.sessions if s.status == "failed"]),
            "metric_types": type_averages,
        }

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {
            "summary": self.get_summary(),
            "metrics": [m.to_dict() for m in self.metrics[-100:]],  # Last 100 metrics
            "active_alerts": [a.to_dict() for a in self.get_active_alerts()],
            "recent_sessions": [
                s.to_dict() for s in self.sessions[-10:]
            ],  # Last 10 sessions
        }
