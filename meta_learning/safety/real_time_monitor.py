"""Real-time monitoring for safety-critical metrics."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..core.base import BaseComponent


@dataclass
class MonitorAlert:
    """Represents a monitoring alert."""

    alert_id: str
    metric: str
    value: float
    threshold: Dict[str, float]
    severity: str
    timestamp: datetime
    context: Dict[str, Any] = field(default_factory=dict)


@dataclass
class MonitorSnapshot:
    """Snapshot of monitored metrics."""

    timestamp: datetime
    metrics: Dict[str, float]
    alerts: List[MonitorAlert]


class RealTimeMonitor(BaseComponent):
    """Monitors system metrics and raises alerts."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("real_time_monitor", config)
        self.thresholds = self.config.get(
            "thresholds",
            {
                "error_rate": {"max": 0.2},
                "stability": {"min": 0.7},
                "stability_score": {"min": 0.7},
                "system_health": {"min": 0.7},
                "cpu_percent": {"max": 90.0},
                "memory_percent": {"max": 90.0},
            },
        )
        self.history_limit = self.config.get("history_limit", 200)
        self.alert_limit = self.config.get("alert_limit", 500)
        self.monitoring_active = False
        self._alerts: List[MonitorAlert] = []
        self._snapshots: List[MonitorSnapshot] = []

    def initialize(self) -> None:
        """Initialize real-time monitor."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for RealTimeMonitor")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate monitoring configuration."""
        if self.history_limit < 1:
            self.logger.error("history_limit must be >= 1")
            return False
        if self.alert_limit < 1:
            self.logger.error("alert_limit must be >= 1")
            return False
        return True

    def start_monitoring(self) -> None:
        """Enable monitoring."""
        self.monitoring_active = True

    def stop_monitoring(self) -> None:
        """Disable monitoring."""
        self.monitoring_active = False

    async def monitor_state(self, system_state: Dict[str, Any]) -> List[MonitorAlert]:
        """Evaluate system state and raise alerts for threshold violations."""
        metrics = self._extract_metrics(system_state)
        alerts: List[MonitorAlert] = []

        for metric, rules in self.thresholds.items():
            if metric not in metrics:
                continue
            value = metrics[metric]
            threshold = rules
            severity = self._evaluate_severity(metric, value, threshold)
            if severity:
                alerts.append(
                    MonitorAlert(
                        alert_id=f"alert_{metric}_{len(self._alerts) + len(alerts) + 1}",
                        metric=metric,
                        value=value,
                        threshold=threshold,
                        severity=severity,
                        timestamp=datetime.now(),
                        context={"source": "real_time_monitor"},
                    )
                )

        snapshot = MonitorSnapshot(
            timestamp=datetime.now(), metrics=metrics, alerts=alerts
        )
        self._snapshots.append(snapshot)
        if len(self._snapshots) > self.history_limit:
            self._snapshots = self._snapshots[-self.history_limit :]

        if alerts:
            self._alerts.extend(alerts)
            if len(self._alerts) > self.alert_limit:
                self._alerts = self._alerts[-self.alert_limit :]

        return alerts

    def get_status(self) -> Dict[str, Any]:
        """Get monitoring status."""
        latest_snapshot = self._snapshots[-1] if self._snapshots else None
        return {
            "monitoring_active": self.monitoring_active,
            "alerts": len(self._alerts),
            "snapshot_count": len(self._snapshots),
            "latest_metrics": latest_snapshot.metrics if latest_snapshot else {},
        }

    def get_recent_alerts(self, limit: Optional[int] = None) -> List[MonitorAlert]:
        """Return recent alerts."""
        return self._alerts[-limit:] if limit else list(self._alerts)

    def _extract_metrics(self, system_state: Dict[str, Any]) -> Dict[str, float]:
        metrics: Dict[str, float] = {}
        if not isinstance(system_state, dict):
            return metrics
        for key, value in system_state.items():
            if isinstance(value, (int, float)):
                metrics[key] = float(value)
            elif isinstance(value, dict):
                for nested_key, nested_value in value.items():
                    if isinstance(nested_value, (int, float)):
                        metrics[nested_key] = float(nested_value)
        return metrics

    def _evaluate_severity(
        self, metric: str, value: float, threshold: Dict[str, float]
    ) -> Optional[str]:
        if "max" in threshold and value > threshold["max"]:
            if value > threshold["max"] * 1.2:
                return "critical"
            return "high"
        if "min" in threshold and value < threshold["min"]:
            if value < threshold["min"] * 0.8:
                return "critical"
            return "high"
        return None
