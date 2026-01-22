"""Meta-process analysis for recursive optimization."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..core.base import BaseComponent


@dataclass
class MetaProcessInsight:
    """Insight derived from meta-process analysis."""

    insight_id: str
    summary: str
    score: float
    category: str
    details: Dict[str, Any]


class MetaProcessAnalyzer(BaseComponent):
    """Analyzes the meta-learning process itself for optimization opportunities."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("meta_process_analyzer", config)
        self.min_performance_threshold = self.config.get(
            "min_performance_threshold", 0.7
        )
        self.bottleneck_threshold = self.config.get("bottleneck_threshold", 0.8)
        self.min_health_threshold = self.config.get("min_health_threshold", 0.6)
        self._analysis_history: List[Dict[str, Any]] = []

    def initialize(self) -> None:
        """Initialize the meta-process analyzer."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for MetaProcessAnalyzer")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate analyzer configuration."""
        if not (0.0 <= self.min_performance_threshold <= 1.0):
            self.logger.error("min_performance_threshold must be between 0 and 1")
            return False
        if not (0.0 <= self.bottleneck_threshold <= 1.0):
            self.logger.error("bottleneck_threshold must be between 0 and 1")
            return False
        if not (0.0 <= self.min_health_threshold <= 1.0):
            self.logger.error("min_health_threshold must be between 0 and 1")
            return False
        return True

    async def analyze_meta_learning_process(
        self,
        meta_learning_state: Dict[str, Any],
        optimization_history: List[Dict[str, Any]],
        current_depth: int,
    ) -> Dict[str, Any]:
        """Analyze the meta-learning process for optimization opportunities."""
        performance_history = meta_learning_state.get("performance_history", [])
        avg_performance = self._average_metric_values(performance_history)
        system_health = float(meta_learning_state.get("system_health", 1.0))
        learning_trajectory = meta_learning_state.get("learning_trajectory", [])
        trend = self._calculate_trend(learning_trajectory)

        bottlenecks = await self.identify_process_bottlenecks(meta_learning_state)
        efficiency = await self.analyze_learning_efficiency(meta_learning_state)

        depth_effects = {
            "current_depth": current_depth,
            "depth_risk": max(0.0, min(1.0, current_depth / 5.0)),
            "depth_adjustment_needed": current_depth >= 4 and system_health < 0.8,
        }

        analysis = {
            "analysis_timestamp": datetime.now().isoformat(),
            "performance_summary": {
                "average_performance": avg_performance,
                "trend": trend,
                "system_health": system_health,
                "performance_threshold": self.min_performance_threshold,
            },
            "bottlenecks": bottlenecks,
            "efficiency": efficiency,
            "depth_effects": depth_effects,
            "optimization_history_length": len(optimization_history),
            "meta_learning_state_snapshot": {
                "strategies": len(meta_learning_state.get("current_strategies", [])),
                "recursive_depth": meta_learning_state.get(
                    "recursive_depth", current_depth
                ),
            },
        }

        self._analysis_history.append(analysis)
        return analysis

    async def identify_process_bottlenecks(
        self, process_data: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Identify bottlenecks in the meta-learning process."""
        bottlenecks: List[Dict[str, Any]] = []
        performance_history = process_data.get("performance_history", [])

        for entry in performance_history:
            if not isinstance(entry, dict):
                continue
            for metric, value in entry.items():
                if not isinstance(value, (int, float)):
                    continue
                if value >= self.bottleneck_threshold and "time" in str(metric).lower():
                    bottlenecks.append(
                        {
                            "metric": metric,
                            "value": float(value),
                            "severity": "high" if value > 0.9 else "medium",
                            "category": "latency",
                        }
                    )

        system_health = float(process_data.get("system_health", 1.0))
        if system_health < self.min_health_threshold:
            bottlenecks.append(
                {
                    "metric": "system_health",
                    "value": system_health,
                    "severity": "high",
                    "category": "stability",
                }
            )

        if not bottlenecks:
            bottlenecks.append(
                {
                    "metric": "none",
                    "value": 0.0,
                    "severity": "low",
                    "category": "no_bottlenecks",
                }
            )

        return bottlenecks

    async def analyze_learning_efficiency(
        self, learning_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Analyze efficiency of learning processes."""
        trajectory = learning_data.get("learning_trajectory", [])
        if trajectory and len(trajectory) >= 2:
            improvement = trajectory[-1] - trajectory[0]
            efficiency_score = max(0.0, min(1.0, 0.5 + improvement))
        else:
            efficiency_score = 0.5

        return {
            "efficiency_score": efficiency_score,
            "trajectory_length": len(trajectory),
            "improvement_rate": (
                (trajectory[-1] - trajectory[0]) if len(trajectory) >= 2 else 0.0
            ),
        }

    def get_analysis_history(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """Return meta-process analysis history."""
        if limit:
            return self._analysis_history[-limit:]
        return list(self._analysis_history)

    def _average_metric_values(
        self, performance_history: List[Dict[str, Any]]
    ) -> float:
        values = []
        for entry in performance_history:
            if isinstance(entry, dict):
                values.extend(
                    float(value)
                    for value in entry.values()
                    if isinstance(value, (int, float))
                )
        if not values:
            return 0.0
        return sum(values) / len(values)

    def _calculate_trend(self, trajectory: List[float]) -> float:
        if len(trajectory) < 2:
            return 0.0
        return trajectory[-1] - trajectory[0]
