"""Coordinator for emergent intelligence signals."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..core.base import BaseComponent


@dataclass
class EmergentSignal:
    """Represents an emergent intelligence signal."""

    signal_id: str
    signal_type: str
    description: str
    timestamp: datetime
    contributing_components: List[str]
    strength: float


class EmergentIntelligenceCoordinator(BaseComponent):
    """Tracks emergent intelligence across components."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("emergent_intelligence_coordinator", config)
        self.signal_threshold = self.config.get("signal_threshold", 0.7)
        self.history_limit = self.config.get("history_limit", 200)
        self._signals: List[EmergentSignal] = []

    def initialize(self) -> None:
        """Initialize coordinator."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError(
                "Invalid configuration for EmergentIntelligenceCoordinator"
            )
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate configuration."""
        if not (0.0 <= self.signal_threshold <= 1.0):
            self.logger.error("signal_threshold must be between 0 and 1")
            return False
        if self.history_limit < 1:
            self.logger.error("history_limit must be >= 1")
            return False
        return True

    def analyze_signals(
        self, component_metrics: Dict[str, Any]
    ) -> List[EmergentSignal]:
        """Analyze component metrics for emergent signals."""
        signals: List[EmergentSignal] = []
        for component_id, metrics in component_metrics.items():
            if not isinstance(metrics, dict):
                continue
            score = float(metrics.get("emergence_score", 0.0))
            if score >= self.signal_threshold:
                signals.append(
                    EmergentSignal(
                        signal_id=f"signal_{component_id}_{len(self._signals) + 1}",
                        signal_type="emergent_performance",
                        description="Emergent improvement detected",
                        timestamp=datetime.now(),
                        contributing_components=[component_id],
                        strength=score,
                    )
                )

        if signals:
            self._signals.extend(signals)
            if len(self._signals) > self.history_limit:
                self._signals = self._signals[-self.history_limit :]
        return signals

    def get_status(self) -> Dict[str, Any]:
        """Return coordinator status."""
        return {
            "signal_count": len(self._signals),
            "history_limit": self.history_limit,
            "signal_threshold": self.signal_threshold,
        }
