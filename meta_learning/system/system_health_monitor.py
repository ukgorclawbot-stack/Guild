"""System health monitoring for the meta-learning ecosystem."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..core.base import BaseComponent


@dataclass
class HealthSnapshot:
    """Snapshot of system health."""

    timestamp: datetime
    health_score: float
    component_scores: Dict[str, float]


class SystemHealthMonitor(BaseComponent):
    """Monitors system-level health metrics."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("system_health_monitor", config)
        self.health_threshold = self.config.get("health_threshold", 0.8)
        self.history_limit = self.config.get("history_limit", 200)
        self._history: List[HealthSnapshot] = []

    def initialize(self) -> None:
        """Initialize health monitor."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for SystemHealthMonitor")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate configuration."""
        if not (0.0 <= self.health_threshold <= 1.0):
            self.logger.error("health_threshold must be between 0 and 1")
            return False
        if self.history_limit < 1:
            self.logger.error("history_limit must be >= 1")
            return False
        return True

    def assess_health(self, component_statuses: Dict[str, Any]) -> Dict[str, Any]:
        """Assess health from component statuses."""
        component_scores: Dict[str, float] = {}
        for component_id, status in component_statuses.items():
            if isinstance(status, dict):
                score = float(status.get("health_score", status.get("stability", 1.0)))
            else:
                score = 1.0
            component_scores[component_id] = max(0.0, min(1.0, score))

        if component_scores:
            health_score = sum(component_scores.values()) / len(component_scores)
        else:
            health_score = 1.0

        snapshot = HealthSnapshot(
            timestamp=datetime.now(),
            health_score=health_score,
            component_scores=component_scores,
        )
        self._history.append(snapshot)
        if len(self._history) > self.history_limit:
            self._history = self._history[-self.history_limit :]

        return {
            "health_score": health_score,
            "component_scores": component_scores,
            "healthy": health_score >= self.health_threshold,
        }

    def get_status(self) -> Dict[str, Any]:
        """Return health monitor status."""
        latest = self._history[-1] if self._history else None
        return {
            "health_threshold": self.health_threshold,
            "history_length": len(self._history),
            "latest_health_score": latest.health_score if latest else None,
        }
