"""
Phase 5.3: Enhanced Analytics - Workflow execution history, performance trending, and cost analysis

Provides:
- Workflow execution history and statistics
- Performance trending and anomaly detection
- Cost analysis per workflow and task
- Success rate tracking
- Execution time distribution analysis
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, List, Any, Optional, Tuple
import statistics
import json


class TimeRange(Enum):
    """Time ranges for analytics."""

    HOUR = "hour"
    DAY = "day"
    WEEK = "week"
    MONTH = "month"
    ALL = "all"


@dataclass
class ExecutionMetric:
    """Metrics for single execution."""

    workflow_id: str
    task_id: str
    start_time: datetime
    end_time: datetime
    status: str  # completed, failed, timeout
    duration_ms: float
    cost_usd: float = 0.0
    tokens_used: int = 0
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "workflow_id": self.workflow_id,
            "task_id": self.task_id,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat(),
            "status": self.status,
            "duration_ms": self.duration_ms,
            "cost_usd": self.cost_usd,
            "tokens_used": self.tokens_used,
            "error": self.error,
        }


@dataclass
class ExecutionStats:
    """Statistics for a group of executions."""

    count: int = 0
    success_count: int = 0
    failure_count: int = 0
    total_duration_ms: float = 0.0
    total_cost_usd: float = 0.0
    avg_duration_ms: float = 0.0
    min_duration_ms: float = float("inf")
    max_duration_ms: float = 0.0
    p50_duration_ms: float = 0.0
    p95_duration_ms: float = 0.0
    p99_duration_ms: float = 0.0

    @property
    def success_rate_percent(self) -> float:
        """Calculate success rate."""
        if self.count == 0:
            return 0.0
        return (self.success_count / self.count) * 100.0

    @property
    def failure_rate_percent(self) -> float:
        """Calculate failure rate."""
        if self.count == 0:
            return 0.0
        return (self.failure_count / self.count) * 100.0

    @property
    def avg_cost_usd(self) -> float:
        """Calculate average cost."""
        if self.count == 0:
            return 0.0
        return self.total_cost_usd / self.count

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "count": self.count,
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "success_rate_percent": round(self.success_rate_percent, 2),
            "total_duration_ms": round(self.total_duration_ms, 2),
            "avg_duration_ms": round(self.avg_duration_ms, 2),
            "min_duration_ms": round(self.min_duration_ms, 2),
            "max_duration_ms": round(self.max_duration_ms, 2),
            "p50_duration_ms": round(self.p50_duration_ms, 2),
            "p95_duration_ms": round(self.p95_duration_ms, 2),
            "p99_duration_ms": round(self.p99_duration_ms, 2),
            "total_cost_usd": round(self.total_cost_usd, 4),
            "avg_cost_usd": round(self.avg_cost_usd, 4),
        }


class AnalyticsEngine:
    """Analytics for workflow execution."""

    def __init__(self, max_history: int = 100000):
        self.metrics: List[ExecutionMetric] = []
        self.max_history = max_history
        self.workflow_stats: Dict[str, ExecutionStats] = {}
        self.task_stats: Dict[str, ExecutionStats] = {}

    def record_execution(self, metric: ExecutionMetric) -> None:
        """Record execution metric."""
        if len(self.metrics) >= self.max_history:
            self.metrics.pop(0)  # Remove oldest

        self.metrics.append(metric)
        self._update_stats(metric)

    def get_workflow_stats(
        self, workflow_id: str, time_range: TimeRange = TimeRange.ALL
    ) -> ExecutionStats:
        """Get statistics for workflow."""
        metrics = self._filter_by_time(
            [m for m in self.metrics if m.workflow_id == workflow_id], time_range
        )
        return self._calculate_stats(metrics)

    def get_task_stats(
        self, task_id: str, time_range: TimeRange = TimeRange.ALL
    ) -> ExecutionStats:
        """Get statistics for task."""
        metrics = self._filter_by_time(
            [m for m in self.metrics if m.task_id == task_id], time_range
        )
        return self._calculate_stats(metrics)

    def get_overall_stats(
        self, time_range: TimeRange = TimeRange.ALL
    ) -> ExecutionStats:
        """Get overall statistics."""
        metrics = self._filter_by_time(self.metrics, time_range)
        return self._calculate_stats(metrics)

    def get_cost_analysis(self) -> Dict[str, Any]:
        """Analyze costs."""
        if not self.metrics:
            return {}

        workflow_costs: Dict[str, float] = {}
        task_costs: Dict[str, float] = {}

        for metric in self.metrics:
            workflow_costs[metric.workflow_id] = (
                workflow_costs.get(metric.workflow_id, 0) + metric.cost_usd
            )
            task_costs[metric.task_id] = (
                task_costs.get(metric.task_id, 0) + metric.cost_usd
            )

        return {
            "total_cost_usd": sum(m.cost_usd for m in self.metrics),
            "workflow_costs": workflow_costs,
            "task_costs": task_costs,
            "avg_cost_per_execution": (
                sum(m.cost_usd for m in self.metrics) / len(self.metrics)
                if self.metrics
                else 0.0
            ),
            "most_expensive_workflow": (
                max(workflow_costs.items(), key=lambda x: x[1])[0]
                if workflow_costs
                else None
            ),
            "most_expensive_task": (
                max(task_costs.items(), key=lambda x: x[1])[0] if task_costs else None
            ),
        }

    def get_performance_trend(
        self, task_id: str, window_size: int = 10
    ) -> List[Dict[str, Any]]:
        """Get performance trending."""
        task_metrics = [m for m in self.metrics if m.task_id == task_id]
        task_metrics.sort(key=lambda m: m.start_time)

        trend = []
        for i in range(0, len(task_metrics), window_size):
            window = task_metrics[i : i + window_size]
            stats = self._calculate_stats(window)
            trend.append(
                {
                    "window_start": (
                        window[0].start_time.isoformat() if window else None
                    ),
                    "window_end": window[-1].start_time.isoformat() if window else None,
                    "execution_count": len(window),
                    "avg_duration_ms": stats.avg_duration_ms,
                    "avg_cost_usd": stats.avg_cost_usd,
                    "success_rate_percent": stats.success_rate_percent,
                }
            )

        return trend

    def detect_anomalies(
        self, task_id: str, threshold_sigma: float = 2.0
    ) -> List[ExecutionMetric]:
        """Detect anomalous executions."""
        task_metrics = [m for m in self.metrics if m.task_id == task_id]

        if len(task_metrics) < 3:
            return []

        durations = [m.duration_ms for m in task_metrics]
        mean_duration = statistics.mean(durations)
        std_dev = statistics.stdev(durations)

        anomalies = []
        for metric in task_metrics:
            z_score = (
                abs((metric.duration_ms - mean_duration) / std_dev)
                if std_dev > 0
                else 0
            )
            if z_score > threshold_sigma:
                anomalies.append(metric)

        return anomalies

    def export_report(
        self, filepath: str, time_range: TimeRange = TimeRange.ALL
    ) -> None:
        """Export analytics report."""
        report = {
            "generated_at": datetime.now().isoformat(),
            "time_range": time_range.value,
            "overall_stats": self.get_overall_stats(time_range).to_dict(),
            "cost_analysis": self.get_cost_analysis(),
            "workflow_count": len(set(m.workflow_id for m in self.metrics)),
            "task_count": len(set(m.task_id for m in self.metrics)),
            "metric_count": len(self.metrics),
        }

        with open(filepath, "w") as f:
            json.dump(report, f, indent=2)

    def _update_stats(self, metric: ExecutionMetric) -> None:
        """Update cached statistics."""
        # Update workflow stats
        if metric.workflow_id not in self.workflow_stats:
            self.workflow_stats[metric.workflow_id] = ExecutionStats()

        # Update task stats
        if metric.task_id not in self.task_stats:
            self.task_stats[metric.task_id] = ExecutionStats()

    def _calculate_stats(self, metrics: List[ExecutionMetric]) -> ExecutionStats:
        """Calculate statistics from metrics."""
        if not metrics:
            return ExecutionStats()

        stats = ExecutionStats()
        stats.count = len(metrics)
        stats.success_count = sum(1 for m in metrics if m.status == "completed")
        stats.failure_count = sum(1 for m in metrics if m.status == "failed")

        durations = [m.duration_ms for m in metrics]
        costs = [m.cost_usd for m in metrics]

        stats.total_duration_ms = sum(durations)
        stats.total_cost_usd = sum(costs)
        stats.avg_duration_ms = statistics.mean(durations) if durations else 0.0
        stats.min_duration_ms = min(durations) if durations else 0.0
        stats.max_duration_ms = max(durations) if durations else 0.0

        sorted_durations = sorted(durations)
        n = len(sorted_durations)
        stats.p50_duration_ms = sorted_durations[n // 2] if n > 0 else 0.0
        stats.p95_duration_ms = sorted_durations[int(n * 0.95)] if n > 0 else 0.0
        stats.p99_duration_ms = sorted_durations[int(n * 0.99)] if n > 0 else 0.0

        return stats

    def _filter_by_time(
        self, metrics: List[ExecutionMetric], time_range: TimeRange
    ) -> List[ExecutionMetric]:
        """Filter metrics by time range."""
        if time_range == TimeRange.ALL:
            return metrics

        now = datetime.now()
        if time_range == TimeRange.HOUR:
            cutoff = now - timedelta(hours=1)
        elif time_range == TimeRange.DAY:
            cutoff = now - timedelta(days=1)
        elif time_range == TimeRange.WEEK:
            cutoff = now - timedelta(weeks=1)
        elif time_range == TimeRange.MONTH:
            cutoff = now - timedelta(days=30)
        else:
            return metrics

        return [m for m in metrics if m.start_time >= cutoff]
