"""Performance monitoring for game automation (GAM-compatible)."""

from __future__ import annotations

from dataclasses import dataclass, field
from statistics import mean
from typing import Dict, List


@dataclass
class MetricSeries:
    values: List[float] = field(default_factory=list)

    def add(self, value: float) -> None:
        self.values.append(float(value))

    def latest(self) -> float | None:
        if not self.values:
            return None
        return self.values[-1]

    def average(self) -> float:
        if not self.values:
            return 0.0
        return float(mean(self.values))


class PerformanceMonitor:
    """Track performance metrics and generate optimization signals."""

    def __init__(self) -> None:
        self.metrics: Dict[str, Dict[str, MetricSeries]] = {}
        self.last_optimizations: List[str] = []

    def record_metric(self, component_id: str, metric_name: str, value: float) -> None:
        component_metrics = self.metrics.setdefault(component_id, {})
        series = component_metrics.setdefault(metric_name, MetricSeries())
        series.add(value)

    def latest(self, component_id: str, metric_name: str) -> float | None:
        series = self.metrics.get(component_id, {}).get(metric_name)
        if not series:
            return None
        return series.latest()

    def check_optimization_triggers(
        self, component_id: str, thresholds: Dict[str, float]
    ) -> List[str]:
        triggered: List[str] = []
        for metric_name, threshold in thresholds.items():
            latest_value = self.latest(component_id, metric_name)
            if latest_value is None:
                continue
            if latest_value >= threshold:
                triggered.append(metric_name)
        return triggered

    def apply_optimizations(self, triggers: List[str]) -> Dict[str, str]:
        self.last_optimizations = list(triggers)
        return {"status": "applied", "count": str(len(triggers))}

    def generate_analytics(self, component_id: str) -> Dict[str, Dict[str, float]]:
        analytics: Dict[str, Dict[str, float]] = {}
        for metric_name, series in self.metrics.get(component_id, {}).items():
            analytics[metric_name] = {
                "latest": series.latest() or 0.0,
                "average": series.average(),
            }
        return analytics

    def scale_resources(
        self,
        current_instances: int,
        target_load: float,
        min_instances: int = 1,
        max_instances: int = 10,
    ) -> int:
        if target_load > 0.7:
            return min(max_instances, current_instances + 1)
        if target_load < 0.3:
            return max(min_instances, current_instances - 1)
        return current_instances

    def generate_report(
        self, component_id: str, thresholds: Dict[str, float]
    ) -> Dict[str, List[str] | Dict[str, Dict[str, float]]]:
        analytics = self.generate_analytics(component_id)
        recommendations: List[str] = []
        for metric_name, metric_threshold in thresholds.items():
            latest = analytics.get(metric_name, {}).get("latest", 0.0)
            if latest >= metric_threshold:
                recommendations.append(f"optimize:{metric_name}")
        return {"analytics": analytics, "recommendations": recommendations}
