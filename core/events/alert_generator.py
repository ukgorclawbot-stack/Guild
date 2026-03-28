#!/usr/bin/env python3
"""
Event Alert Generator - Converts topology and metrics events into alerts.

Monitors:
- Provider health changes (join/leave/unhealthy)
- Capability discovery delays
- High error rates
- High churn rates
- SLA violations
- Cost threshold breaches

Generates alerts for the unified webhook handler.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
import logging

from core.webhook import AlertEnvelope, AlertSeverity, EventKind, EventSource

logger = logging.getLogger(__name__)


@dataclass
class AlertRule:
    """Configuration for alert generation."""

    rule_id: str
    topic: str
    name: str
    description: str
    condition: str  # e.g., "error_rate > 5", "churn_rate > 2"
    severity: AlertSeverity
    threshold: float
    min_duration_seconds: Optional[int] = (
        None  # Alert only if condition persists for N seconds
    )


class EventAlertGenerator:
    """Generates alerts from metrics and topology events."""

    def __init__(self):
        """Initialize alert generator with default rules."""
        self.rules: Dict[str, AlertRule] = {}
        self._setup_default_rules()

        # Track ongoing conditions
        self._ongoing_conditions: Dict[
            str, float
        ] = {}  # condition_id -> start_timestamp

    def _setup_default_rules(self) -> None:
        """Set up default alert rules."""

        # High error rate
        self.add_rule(
            AlertRule(
                rule_id="high_error_rate",
                topic="mesh.error_rate_high",
                name="High Error Rate",
                description="Error rate exceeded threshold",
                condition="error_rate > 5.0",
                severity=AlertSeverity.WARNING,
                threshold=5.0,
                min_duration_seconds=60,
            )
        )

        # High provider churn
        self.add_rule(
            AlertRule(
                rule_id="high_churn",
                topic="mesh.provider_churn_high",
                name="High Provider Churn",
                description="Provider churn rate exceeded threshold",
                condition="churn_rate > 2.0",
                severity=AlertSeverity.WARNING,
                threshold=2.0,
                min_duration_seconds=120,
            )
        )

        # Critical: Coordinator down
        self.add_rule(
            AlertRule(
                rule_id="coordinator_down",
                topic="mesh.coordinator_down",
                name="Mesh Coordinator Down",
                description="Mesh directory coordinator is not responding",
                condition="coordinator_up == false",
                severity=AlertSeverity.CRITICAL,
                threshold=0.0,
            )
        )

        # Low provider availability
        self.add_rule(
            AlertRule(
                rule_id="low_availability",
                topic="mesh.provider_availability_low",
                name="Low Provider Availability",
                description="Provider availability below threshold",
                condition="provider_availability < 80.0",
                severity=AlertSeverity.WARNING,
                threshold=80.0,
            )
        )

        # Low capability coverage
        self.add_rule(
            AlertRule(
                rule_id="low_coverage",
                topic="mesh.capability_coverage_low",
                name="Low Capability Coverage",
                description="Capability coverage below threshold",
                condition="capability_coverage < 85.0",
                severity=AlertSeverity.WARNING,
                threshold=85.0,
            )
        )

        # SLA violation
        self.add_rule(
            AlertRule(
                rule_id="sla_violation",
                topic="mesh.sla_violation",
                name="SLA Violation",
                description="SLA compliance below threshold",
                condition="sla_compliance < 99.0",
                severity=AlertSeverity.CRITICAL,
                threshold=99.0,
            )
        )

        # Cost threshold exceeded
        self.add_rule(
            AlertRule(
                rule_id="cost_overage",
                topic="mesh.cost_overage",
                name="Cost Threshold Exceeded",
                description="Monthly spend exceeded 90% of budget",
                condition="spend_ratio > 0.9",
                severity=AlertSeverity.WARNING,
                threshold=0.9,
            )
        )

    def add_rule(self, rule: AlertRule) -> None:
        """Add an alert rule.

        Args:
            rule: AlertRule to add
        """
        self.rules[rule.rule_id] = rule
        logger.debug(f"Added alert rule: {rule.rule_id}")

    def generate_alerts(
        self,
        metrics: Dict[str, Any],
    ) -> List[AlertEnvelope]:
        """Generate alerts based on current metrics.

        Args:
            metrics: Dictionary of current metrics (from TopologyDetector.get_stats())

        Returns:
            List of AlertEnvelope instances to send
        """
        alerts = []
        now = datetime.now(timezone.utc).timestamp()

        for rule_id, rule in self.rules.items():
            triggered = self._evaluate_rule(rule, metrics, now)

            if triggered:
                alert = self._create_alert(rule, metrics)
                alerts.append(alert)
                logger.info(f"Generated alert: {rule.name}")
            else:
                # Clear ongoing condition if rule no longer triggered
                self._ongoing_conditions.pop(rule_id, None)

        return alerts

    def _evaluate_rule(
        self, rule: AlertRule, metrics: Dict[str, Any], now: float
    ) -> bool:
        """Evaluate if a rule is triggered.

        Args:
            rule: AlertRule to evaluate
            metrics: Current metrics dictionary
            now: Current timestamp

        Returns:
            True if rule is triggered
        """
        # Parse condition
        condition = rule.condition

        # Map metric names to values
        metric_value = self._get_metric_value(condition, metrics)

        if metric_value is None:
            return False

        # Evaluate threshold
        triggered = self._evaluate_threshold(condition, metric_value, rule.threshold)

        if not triggered:
            return False

        # Check duration if required
        if rule.min_duration_seconds:
            condition_id = f"{rule.rule_id}:{id(rule)}"

            if condition_id not in self._ongoing_conditions:
                # Condition just started
                self._ongoing_conditions[condition_id] = now
                logger.debug(f"Condition starting: {rule.rule_id}")
                return False  # Don't alert yet

            # Check if condition has persisted
            duration = now - self._ongoing_conditions[condition_id]
            if duration < rule.min_duration_seconds:
                return False

        return True

    def _get_metric_value(
        self, condition: str, metrics: Dict[str, Any]
    ) -> Optional[float]:
        """Extract metric value from condition.

        Args:
            condition: Condition string (e.g., "error_rate > 5.0")
            metrics: Metrics dictionary

        Returns:
            Extracted metric value or None
        """
        # Simple parser - extract metric name before comparison operator
        for operator in [">", "<", "==", "!=", ">=", "<="]:
            if operator in condition:
                parts = condition.split(operator)
                metric_name = parts[0].strip()

                # Map metric names to values
                if metric_name == "error_rate":
                    return metrics.get("error_rate", 0.0)
                elif metric_name == "churn_rate":
                    return metrics.get("provider_churn_rate", 0.0)
                elif metric_name == "coordinator_up":
                    return 1.0 if metrics.get("coordinator_up") else 0.0
                elif metric_name == "provider_availability":
                    return metrics.get("provider_availability_percent", 100.0)
                elif metric_name == "capability_coverage":
                    return metrics.get("capability_coverage_percent", 100.0)
                elif metric_name == "sla_compliance":
                    return metrics.get("sla_compliance", 100.0)
                elif metric_name == "spend_ratio":
                    budget = metrics.get("monthly_budget_cents", 1)
                    spend = metrics.get("monthly_spend_cents", 0)
                    return spend / budget if budget > 0 else 0.0

        return None

    def _evaluate_threshold(
        self,
        condition: str,
        value: float,
        threshold: float,
    ) -> bool:
        """Evaluate if value meets threshold in condition.

        Args:
            condition: Condition string
            value: Actual metric value
            threshold: Threshold value

        Returns:
            True if condition is met
        """
        if "==" in condition:
            return value == threshold
        elif "!=" in condition:
            return value != threshold
        elif ">=" in condition:
            return value >= threshold
        elif ">" in condition:
            return value > threshold
        elif "<=" in condition:
            return value <= threshold
        elif "<" in condition:
            return value < threshold

        return False

    def _create_alert(self, rule: AlertRule, metrics: Dict[str, Any]) -> AlertEnvelope:
        """Create AlertEnvelope from rule and metrics.

        Args:
            rule: AlertRule that triggered
            metrics: Current metrics

        Returns:
            AlertEnvelope instance
        """
        metric_value = self._get_metric_value(rule.condition, metrics)

        labels = {
            "rule_id": rule.rule_id,
            "threshold": str(rule.threshold),
            "actual_value": str(metric_value)
            if metric_value is not None
            else "unknown",
        }

        # Add relevant metrics as labels
        if "error_rate" in rule.condition:
            labels["error_rate"] = str(metrics.get("error_rate", 0.0))
        if "churn" in rule.condition:
            labels["churn_rate"] = str(metrics.get("provider_churn_rate", 0.0))
        if "availability" in rule.condition:
            labels["provider_availability"] = str(
                metrics.get("provider_availability_percent", 0.0)
            )
        if "coverage" in rule.condition:
            labels["capability_coverage"] = str(
                metrics.get("capability_coverage_percent", 0.0)
            )
        if "sla" in rule.condition:
            labels["sla_compliance"] = str(metrics.get("sla_compliance", 0.0))

        return AlertEnvelope(
            kind=EventKind.ALERT,
            topic=rule.topic,
            severity=rule.severity,
            source=EventSource.MESH,
            message=rule.description,
            labels=labels,
            annotations={
                "rule_name": rule.name,
                "rule_description": rule.description,
            },
        )

    def get_active_conditions(self) -> Dict[str, float]:
        """Get all currently active conditions.

        Returns:
            Dictionary of condition_id -> start_timestamp
        """
        return self._ongoing_conditions.copy()

    def reset(self) -> None:
        """Reset all state (for testing)."""
        self._ongoing_conditions.clear()


# Global singleton
_ALERT_GENERATOR = None


def get_alert_generator() -> EventAlertGenerator:
    """Get singleton alert generator instance."""
    global _ALERT_GENERATOR
    if _ALERT_GENERATOR is None:
        _ALERT_GENERATOR = EventAlertGenerator()
    return _ALERT_GENERATOR


def reset_alert_generator() -> None:
    """Reset singleton (for testing)."""
    global _ALERT_GENERATOR
    if _ALERT_GENERATOR:
        _ALERT_GENERATOR.reset()
    _ALERT_GENERATOR = None
