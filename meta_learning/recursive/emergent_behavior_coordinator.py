"""Coordinator for emergent behaviors in recursive optimization."""

from __future__ import annotations

from collections import Counter
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..core.base import BaseComponent


class EmergentBehaviorCoordinator(BaseComponent):
    """Tracks emergent behaviors across recursive optimization cycles."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("emergent_behavior_coordinator", config)
        self.history_limit = self.config.get("history_limit", 100)
        self.significance_threshold = self.config.get("significance_threshold", 0.7)
        self._cycle_history: List[Dict[str, Any]] = []

    def initialize(self) -> None:
        """Initialize coordinator."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for EmergentBehaviorCoordinator")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate configuration."""
        if self.history_limit < 1:
            self.logger.error("history_limit must be >= 1")
            return False
        if not (0.0 <= self.significance_threshold <= 1.0):
            self.logger.error("significance_threshold must be between 0 and 1")
            return False
        return True

    def record_cycle(self, cycle_summary: Dict[str, Any]) -> None:
        """Record a recursive optimization cycle summary."""
        record = {
            "timestamp": datetime.now().isoformat(),
            "summary": cycle_summary,
        }
        self._cycle_history.append(record)
        if len(self._cycle_history) > self.history_limit:
            self._cycle_history = self._cycle_history[-self.history_limit :]

    def summarize_emergent_behaviors(self) -> Dict[str, Any]:
        """Summarize emergent behaviors in recorded cycles."""
        behavior_counts = Counter()
        for record in self._cycle_history:
            behaviors = (
                record["summary"]
                .get("meta_analysis", {})
                .get("optimization_opportunities", [])
            )
            for behavior in behaviors:
                behavior_type = behavior.get("type", "unknown")
                behavior_counts[behavior_type] += 1

        return {
            "total_cycles": len(self._cycle_history),
            "behavior_counts": dict(behavior_counts),
        }

    def get_status(self) -> Dict[str, Any]:
        """Return coordinator status."""
        summary = self.summarize_emergent_behaviors()
        return {
            "history_length": len(self._cycle_history),
            "behavior_summary": summary,
        }
