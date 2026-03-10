"""Alert manager for optimization monitoring."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Optional
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


@dataclass
class AlertRule:
    metric: str
    threshold: float
    severity: str = "warning"


class AlertManager(LifecycleStateMixin):
    """Generate and deduplicate alerts based on thresholds."""

    def __init__(self, dedupe_seconds: int = 60) -> None:
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.rules: Dict[str, AlertRule] = {}
        self.alert_history: List[Dict[str, str]] = []
        self.dedupe_seconds = dedupe_seconds
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, object]:
        payload = (
            StatusPayloadBuilder(service_name="AlertManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(HealthStatus.HEALTHY)
            .with_metric("rule_count", len(self.rules))
            .with_metric("alert_history_size", len(self.alert_history))
            .with_metric("dedupe_seconds", self.dedupe_seconds)
            .build()
        )
        payload["type"] = "AlertManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        checks = {
            "rule_registry_accessible": isinstance(self.rules, dict),
            "history_accessible": isinstance(self.alert_history, list),
            "dedupe_window_valid": self.dedupe_seconds >= 0,
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message=f"AlertManager managing {len(self.rules)} rule(s)",
            checks=checks,
        )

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
