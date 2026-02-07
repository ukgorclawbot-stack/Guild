"""Alert manager for optimization monitoring."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Optional


@dataclass
class AlertRule:
    metric: str
    threshold: float
    severity: str = "warning"


class AlertManager:
    """Generate and deduplicate alerts based on thresholds."""

    def __init__(self, dedupe_seconds: int = 60) -> None:
        self.rules: Dict[str, AlertRule] = {}
        self.alert_history: List[Dict[str, str]] = []
        self.dedupe_seconds = dedupe_seconds

    def add_rule(self, rule: AlertRule) -> None:
        self.rules[rule.metric] = rule

    def evaluate(self, metrics: Dict[str, float]) -> List[Dict[str, str]]:
        alerts: List[Dict[str, str]] = []
        for metric, value in metrics.items():
            rule = self.rules.get(metric)
            if not rule:
                continue
            if value >= rule.threshold:
                alert = {
                    "metric": metric,
                    "value": str(value),
                    "threshold": str(rule.threshold),
                    "severity": rule.severity,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                if not self._is_duplicate(alert):
                    self.alert_history.append(alert)
                    alerts.append(alert)
        return alerts

    def compare_performance(
        self, before: Dict[str, float], after: Dict[str, float]
    ) -> Dict[str, float]:
        comparison = {}
        for metric, before_value in before.items():
            comparison[metric] = after.get(metric, before_value) - before_value
        return comparison

    def _is_duplicate(self, alert: Dict[str, str]) -> bool:
        if not self.alert_history:
            return False
        last = self.alert_history[-1]
        return last.get("metric") == alert.get("metric")
