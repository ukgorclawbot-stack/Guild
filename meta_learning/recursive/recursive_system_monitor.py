"""System monitor for recursive optimization ecosystem."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..core.base import BaseComponent


@dataclass
class SystemSnapshot:
    """Snapshot of recursive system status."""

    timestamp: datetime
    metrics: Dict[str, Any]


class RecursiveSystemMonitor(BaseComponent):
    """Collects system-level metrics for recursive optimization."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("recursive_system_monitor", config)
        self.history_limit = self.config.get("history_limit", 100)
        self._history: List[SystemSnapshot] = []

    def initialize(self) -> None:
        """Initialize system monitor."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for RecursiveSystemMonitor")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate monitor configuration."""
        if self.history_limit < 1:
            self.logger.error("history_limit must be >= 1")
            return False
        return True

    def collect_metrics(self, components: Dict[str, Any]) -> SystemSnapshot:
        """Collect a snapshot of metrics from components."""
        metrics = {}
        for name, component in components.items():
            if hasattr(component, "get_status"):
                try:
                    metrics[name] = component.get_status()
                except Exception as exc:
                    metrics[name] = {"error": str(exc)}
            else:
                metrics[name] = {"status": "unavailable"}

        snapshot = SystemSnapshot(timestamp=datetime.now(), metrics=metrics)
        self._history.append(snapshot)
        if len(self._history) > self.history_limit:
            self._history = self._history[-self.history_limit :]
        return snapshot

    def get_history(self, limit: Optional[int] = None) -> List[SystemSnapshot]:
        """Return recent snapshots."""
        return self._history[-limit:] if limit else list(self._history)

    def get_status(self) -> Dict[str, Any]:
        """Return monitor status."""
        return {
            "history_length": len(self._history),
            "latest_snapshot": self._history[-1].metrics if self._history else None,
        }
