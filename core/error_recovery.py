"""
Error Recovery - Handle and recover from errors gracefully.
"""

from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import uuid
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


class ErrorSeverity(Enum):
    """Severity level of error."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class RecoveryStrategy(Enum):
    """Recovery strategy."""

    RETRY = "retry"
    FALLBACK = "fallback"
    GRACEFUL_DEGRADATION = "graceful_degradation"
    CIRCUIT_BREAK = "circuit_break"
    MANUAL_INTERVENTION = "manual_intervention"


@dataclass
class ErrorContext:
    """Context information about error."""

    error_id: str
    timestamp: datetime
    severity: ErrorSeverity
    component: str
    message: str
    exception_type: str = ""
    stack_trace: str = ""
    context_data: Dict[str, Any] = field(default_factory=dict)
    recovery_strategy: Optional[RecoveryStrategy] = None
    recovered: bool = False
    recovery_time: float = 0.0


@dataclass
class RecoveryRule:
    """Rule for error recovery."""

    rule_id: str
    error_pattern: str  # regex or exact match
    strategy: RecoveryStrategy
    max_retries: int = 3
    retry_delay: int = 1  # seconds
    fallback_action: Optional[Callable] = None
    enabled: bool = True


class ErrorRecoveryManager(LifecycleStateMixin):
    """Manage error recovery with strategies."""

    def __init__(self, max_error_history: int = 100):
        """Initialize error recovery manager."""
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.max_error_history = max_error_history
        self._errors: Dict[str, ErrorContext] = {}
        self._error_history: List[str] = []
        self._recovery_rules: Dict[str, RecoveryRule] = {}
        self._circuit_breaker_state: Dict[str, str] = {}  # component -> state
        self._error_counts: Dict[str, int] = {}  # component -> count
        self._last_error_time: Dict[str, datetime] = {}  # component -> timestamp
        self._recovery_callbacks: Dict[str, List[Callable]] = {}
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        unrecovered = len([e for e in self._errors.values() if not e.recovered])
        critical = len(
            [e for e in self._errors.values() if e.severity == ErrorSeverity.CRITICAL]
        )
        health_status = (
            HealthStatus.UNHEALTHY
            if critical > 0 and unrecovered > 0
            else HealthStatus.DEGRADED
            if unrecovered > 0
            else HealthStatus.HEALTHY
        )
        payload = (
            StatusPayloadBuilder(service_name="ErrorRecoveryManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_metric("tracked_errors", len(self._errors))
            .with_metric("history_count", len(self._error_history))
            .with_metric("recovery_rules", len(self._recovery_rules))
            .with_metric("unrecovered_errors", unrecovered)
            .build()
        )
        payload["type"] = "ErrorRecoveryManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        unrecovered = len([e for e in self._errors.values() if not e.recovered])
        checks = {
            "error_store_accessible": isinstance(self._errors, dict),
            "history_accessible": isinstance(self._error_history, list),
            "rules_accessible": isinstance(self._recovery_rules, dict),
            "callback_registry_accessible": isinstance(self._recovery_callbacks, dict),
            "no_unrecovered_errors": unrecovered == 0,
        }
        is_healthy = (
            checks["error_store_accessible"]
            and checks["history_accessible"]
            and checks["rules_accessible"]
            and checks["callback_registry_accessible"]
        )
        status = HealthStatus.HEALTHY if unrecovered == 0 else HealthStatus.DEGRADED
        return HealthCheckResult(
            status=status,
            is_healthy=is_healthy,
            message=f"ErrorRecoveryManager tracking {len(self._errors)} error(s)",
            checks=checks,
        )

    def register_recovery_rule(self, rule: RecoveryRule) -> None:
        """Register error recovery rule."""
        self._recovery_rules[rule.rule_id] = rule

    def report_error(
        self,
        component: str,
        message: str,
        severity: ErrorSeverity,
        exception_type: str = "",
        stack_trace: str = "",
        context_data: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Report error and attempt recovery."""
        error_id = str(uuid.uuid4())
        error = ErrorContext(
            error_id=error_id,
            timestamp=datetime.now(),
            severity=severity,
            component=component,
            message=message,
            exception_type=exception_type,
            stack_trace=stack_trace,
            context_data=context_data or {},
        )

        self._errors[error_id] = error
        self._error_history.append(error_id)
        if len(self._error_history) > self.max_error_history:
            old_id = self._error_history.pop(0)
            del self._errors[old_id]

        self._track_error(component)
        strategy = self._find_recovery_strategy(component, message)
        error.recovery_strategy = strategy

        if severity == ErrorSeverity.CRITICAL:
            self._trigger_circuit_breaker(component)

        self._attempt_recovery(error)
        return error_id

    def attempt_recovery(self, error_id: str) -> bool:
        """Attempt recovery of specific error."""
        error = self._errors.get(error_id)
        if error:
            self._attempt_recovery(error)
            return error.recovered
        return False

    def get_error(self, error_id: str) -> Optional[ErrorContext]:
        """Get error context."""
        return self._errors.get(error_id)

    def get_errors_by_component(self, component: str) -> List[ErrorContext]:
        """Get all errors for component."""
        return [e for e in self._errors.values() if e.component == component]

    def get_unrecovered_errors(self) -> List[ErrorContext]:
        """Get all unrecovered errors."""
        return [e for e in self._errors.values() if not e.recovered]

    def get_recent_errors(self, minutes: int = 5) -> List[ErrorContext]:
        """Get recent errors."""
        cutoff = datetime.now() - timedelta(minutes=minutes)
        return [e for e in self._errors.values() if e.timestamp > cutoff]

    def get_error_rate(self, component: str) -> float:
        """Get error rate for component."""
        errors = self.get_errors_by_component(component)
        if not errors:
            return 0.0
        total_errors = len(errors)
        recent_errors = sum(
            1 for e in errors if e.timestamp > datetime.now() - timedelta(minutes=1)
        )
        return recent_errors / max(total_errors, 1)

    def reset_component(self, component: str) -> None:
        """Reset component error state."""
        self._error_counts[component] = 0
        self._circuit_breaker_state[component] = "closed"

    def subscribe_to_recovery(self, component: str, callback: Callable) -> None:
        """Subscribe to recovery events."""
        if component not in self._recovery_callbacks:
            self._recovery_callbacks[component] = []
        self._recovery_callbacks[component].append(callback)

    def _track_error(self, component: str) -> None:
        """Track error occurrence."""
        if component not in self._error_counts:
            self._error_counts[component] = 0
        self._error_counts[component] += 1
        self._last_error_time[component] = datetime.now()

    def _find_recovery_strategy(
        self, component: str, message: str
    ) -> Optional[RecoveryStrategy]:
        """Find applicable recovery strategy."""
        for rule in self._recovery_rules.values():
            if rule.enabled and rule.error_pattern in message:
                return rule.strategy
        return None

    def _attempt_recovery(self, error: ErrorContext) -> None:
        """Attempt recovery based on strategy."""
        if error.recovery_strategy == RecoveryStrategy.RETRY:
            error.recovered = True
        elif error.recovery_strategy == RecoveryStrategy.FALLBACK:
            rule = self._find_recovery_rule_by_pattern(error.message)
            if rule and rule.fallback_action:
                try:
                    rule.fallback_action()
                    error.recovered = True
                except Exception:
                    error.recovered = False
        elif error.recovery_strategy == RecoveryStrategy.GRACEFUL_DEGRADATION:
            error.recovered = True
        elif error.recovery_strategy == RecoveryStrategy.CIRCUIT_BREAK:
            self._trigger_circuit_breaker(error.component)

        if error.recovered:
            self._notify_recovery(error.component, error)

    def _trigger_circuit_breaker(self, component: str) -> None:
        """Trigger circuit breaker for component."""
        self._circuit_breaker_state[component] = "open"

    def _find_recovery_rule_by_pattern(self, message: str) -> Optional[RecoveryRule]:
        """Find recovery rule by error pattern."""
        for rule in self._recovery_rules.values():
            if rule.enabled and rule.error_pattern in message:
                return rule
        return None

    def _notify_recovery(self, component: str, error: ErrorContext) -> None:
        """Notify recovery callbacks."""
        if component in self._recovery_callbacks:
            for callback in self._recovery_callbacks[component]:
                callback(error)

    def get_circuit_breaker_status(self, component: str) -> str:
        """Get circuit breaker status."""
        return self._circuit_breaker_state.get(component, "closed")

    def is_circuit_broken(self, component: str) -> bool:
        """Check if circuit is broken."""
        return self.get_circuit_breaker_status(component) == "open"
