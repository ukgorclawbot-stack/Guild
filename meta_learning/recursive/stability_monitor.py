"""Stability monitoring for recursive optimization."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from statistics import mean, pstdev
from typing import Any, Dict, List, Optional

from ..core.base import BaseComponent


@dataclass
class StabilitySnapshot:
    """Snapshot of stability metrics at a point in time."""

    timestamp: datetime
    stability_score: float
    volatility: float
    metrics: Dict[str, float]
    stable: bool


class StabilityMonitor(BaseComponent):
    """Tracks system stability during recursive optimization."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("stability_monitor", config)
        self.stability_threshold = self.config.get("stability_threshold", 0.8)
        self.volatility_threshold = self.config.get("volatility_threshold", 0.2)
        self.history_window = self.config.get("history_window", 50)
        self._history: List[StabilitySnapshot] = []

    def initialize(self) -> None:
        """Initialize stability monitor."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for StabilityMonitor")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate configuration."""
        if not (0.0 <= self.stability_threshold <= 1.0):
            self.logger.error("stability_threshold must be between 0 and 1")
            return False
        if not (0.0 <= self.volatility_threshold <= 1.0):
            self.logger.error("volatility_threshold must be between 0 and 1")
            return False
        if self.history_window < 1:
            self.logger.error("history_window must be >= 1")
            return False
        return True

    def evaluate_stability(self, metrics: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate stability based on current metrics."""
        numeric_metrics = self._numeric_metrics(metrics)
        stability_score = self._extract_stability_score(numeric_metrics)
        volatility = self._calculate_volatility(stability_score)
        stable = (
            stability_score >= self.stability_threshold
            and volatility <= self.volatility_threshold
        )

        snapshot = StabilitySnapshot(
            timestamp=datetime.now(),
            stability_score=stability_score,
            volatility=volatility,
            metrics=numeric_metrics,
            stable=stable,
        )
        self._history.append(snapshot)
        if len(self._history) > self.history_window:
            self._history = self._history[-self.history_window :]

        return {
            "stability_score": stability_score,
            "volatility": volatility,
            "stable": stable,
            "metrics": numeric_metrics,
            "timestamp": snapshot.timestamp.isoformat(),
        }

    def detect_instability(self, window_size: Optional[int] = None) -> Dict[str, Any]:
        """Detect instability trends over a window."""
        history = self._history[-window_size:] if window_size else self._history
        if not history:
            return {
                "stable": True,
                "average_score": 1.0,
                "volatility": 0.0,
                "window_size": 0,
            }

        scores = [snapshot.stability_score for snapshot in history]
        avg_score = mean(scores)
        volatility = pstdev(scores) if len(scores) > 1 else 0.0
        stable = (
            avg_score >= self.stability_threshold
            and volatility <= self.volatility_threshold
        )

        return {
            "stable": stable,
            "average_score": avg_score,
            "volatility": volatility,
            "window_size": len(history),
        }

    def get_history(self, limit: Optional[int] = None) -> List[StabilitySnapshot]:
        """Return stability history."""
        return self._history[-limit:] if limit else list(self._history)

    def _numeric_metrics(self, metrics: Dict[str, Any]) -> Dict[str, float]:
        return {
            key: float(value)
            for key, value in metrics.items()
            if isinstance(value, (int, float))
        }

    def _extract_stability_score(self, metrics: Dict[str, float]) -> float:
        if "stability" in metrics:
            return max(0.0, min(1.0, metrics["stability"]))
        if metrics:
            return max(0.0, min(1.0, mean(metrics.values())))
        return 1.0

    def _calculate_volatility(self, stability_score: float) -> float:
        scores = [
            snapshot.stability_score
            for snapshot in self._history[-self.history_window :]
        ]
        scores.append(stability_score)
        if len(scores) < 2:
            return 0.0
        return pstdev(scores)
