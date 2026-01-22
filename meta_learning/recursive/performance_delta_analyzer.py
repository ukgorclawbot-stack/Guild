"""Performance delta analysis for recursive improvements."""

from __future__ import annotations

from dataclasses import dataclass
from statistics import mean
from typing import Any, Dict, List, Optional, Tuple

from ..core.base import BaseComponent


@dataclass
class DeltaSummary:
    """Summary of performance deltas."""

    average_delta: float
    max_delta: float
    min_delta: float
    metrics_count: int


class PerformanceDeltaAnalyzer(BaseComponent):
    """Analyzes performance deltas and significance."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("performance_delta_analyzer", config)
        self.delta_threshold = self.config.get("delta_threshold", 0.01)
        self.min_confidence = self.config.get("min_confidence", 0.7)

    def initialize(self) -> None:
        """Initialize analyzer."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for PerformanceDeltaAnalyzer")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate analyzer configuration."""
        if not (0.0 <= self.delta_threshold <= 1.0):
            self.logger.error("delta_threshold must be between 0 and 1")
            return False
        if not (0.0 <= self.min_confidence <= 1.0):
            self.logger.error("min_confidence must be between 0 and 1")
            return False
        return True

    def analyze_delta(
        self, baseline: Dict[str, float], improved: Dict[str, float]
    ) -> Dict[str, float]:
        """Compute performance deltas between baseline and improved metrics."""
        deltas: Dict[str, float] = {}
        metrics = set(baseline.keys()) | set(improved.keys())
        for metric in metrics:
            deltas[metric] = float(improved.get(metric, 0.0)) - float(
                baseline.get(metric, 0.0)
            )
        return deltas

    def calculate_significance(
        self, deltas: Dict[str, float], significance_threshold: float
    ) -> Dict[str, float]:
        """Return heuristic significance estimates for deltas."""
        significance = {}
        for metric, delta in deltas.items():
            magnitude = abs(delta)
            if magnitude >= self.delta_threshold:
                significance[metric] = max(0.0, significance_threshold * 0.5)
            else:
                significance[metric] = min(1.0, significance_threshold * 2.0)
        return significance

    def estimate_confidence_intervals(
        self,
        baseline: Dict[str, float],
        improved: Dict[str, float],
        confidence_level: float,
    ) -> Dict[str, Tuple[float, float]]:
        """Estimate simple confidence intervals for performance deltas."""
        deltas = self.analyze_delta(baseline, improved)
        intervals = {}
        spread = (1.0 - confidence_level) * 0.5
        for metric, delta in deltas.items():
            intervals[metric] = (delta - spread, delta + spread)
        return intervals

    def summarize_deltas(self, deltas: Dict[str, float]) -> DeltaSummary:
        """Return summary statistics for deltas."""
        if not deltas:
            return DeltaSummary(
                average_delta=0.0, max_delta=0.0, min_delta=0.0, metrics_count=0
            )
        values = list(deltas.values())
        return DeltaSummary(
            average_delta=mean(values),
            max_delta=max(values),
            min_delta=min(values),
            metrics_count=len(values),
        )
