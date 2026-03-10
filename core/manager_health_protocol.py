"""
Standardized manager/service health & lifecycle protocol

Consolidates repeated status/health patterns across:
- core/orchestrator.py (20x get_status methods)
- core/plugins/plugin_manager.py
- services/*_service.py
- managers/*_manager.py

Provides:
- StatusPayloadBuilder: Fluent status schema construction
- LifecycleStateMixin: start/stop/pause/resume state machine
- ManagerHealthContract: Protocol for status queries
- HealthCheck: Standard health check result
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Dict, List, Optional
from abc import ABC, abstractmethod
import time


# ============================================================================
# Enums: Lifecycle and Health States
# ============================================================================


class LifecycleState(Enum):
    """Manager/service lifecycle state."""

    UNINITIALIZED = "uninitialized"
    STARTING = "starting"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPING = "stopping"
    STOPPED = "stopped"
    ERROR = "error"
    DEGRADED = "degraded"


class HealthStatus(Enum):
    """Health check status."""

    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


class ValidationResult(Enum):
    """Validation result status."""

    VALID = "valid"
    INVALID = "invalid"
    WARNING = "warning"
    SKIPPED = "skipped"


# ============================================================================
# Data Models
# ============================================================================


@dataclass
class HealthCheckResult:
    """Result of a health check."""

    status: HealthStatus
    is_healthy: bool
    message: str = ""
    checks: Dict[str, bool] = field(default_factory=dict)
    last_check_time: datetime = field(default_factory=datetime.utcnow)
    check_duration_ms: float = 0.0

    def add_check(self, name: str, passed: bool) -> HealthCheckResult:
        """Add a sub-check result."""
        self.checks[name] = passed
        return self


@dataclass
class ValidationReport:
    """Validation report for configuration/state."""

    result: ValidationResult
    valid: bool
    message: str = ""
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    checked_fields: List[str] = field(default_factory=list)
    validation_time_ms: float = 0.0

    def add_error(self, error: str) -> ValidationReport:
        """Add validation error."""
        self.errors.append(error)
        self.valid = False
        return self

    def add_warning(self, warning: str) -> ValidationReport:
        """Add validation warning."""
        self.warnings.append(warning)
        return self


@dataclass
class LifecycleEvent:
    """Event in lifecycle state machine."""

    event_type: str  # "start", "stop", "pause", "resume", "error", etc.
    timestamp: datetime = field(default_factory=datetime.utcnow)
    previous_state: Optional[LifecycleState] = None
    new_state: Optional[LifecycleState] = None
    details: Dict[str, Any] = field(default_factory=dict)


# ============================================================================
# Status Payload Builder (Fluent Interface)
# ============================================================================


class StatusPayloadBuilder:
    """Fluent builder for consistent status payloads."""

    def __init__(self, service_name: str):
        self._payload: Dict[str, Any] = {
            "service_name": service_name,
            "timestamp": datetime.utcnow().isoformat(),
            "lifecycle_state": None,
            "health_status": None,
            "metrics": {},
            "configuration": {},
            "recent_events": [],
            "dependencies": {},
            "custom_data": {},
        }

    def with_lifecycle_state(self, state: LifecycleState) -> StatusPayloadBuilder:
        """Set lifecycle state."""
        self._payload["lifecycle_state"] = state.value
        return self

    def with_health_status(self, status: HealthStatus) -> StatusPayloadBuilder:
        """Set health status."""
        self._payload["health_status"] = status.value
        return self

    def with_metric(self, name: str, value: Any) -> StatusPayloadBuilder:
        """Add a metric."""
        self._payload["metrics"][name] = value
        return self

    def with_metrics(self, metrics: Dict[str, Any]) -> StatusPayloadBuilder:
        """Add multiple metrics."""
        self._payload["metrics"].update(metrics)
        return self

    def with_config(self, key: str, value: Any) -> StatusPayloadBuilder:
        """Add a configuration value."""
        self._payload["configuration"][key] = value
        return self

    def with_configs(self, configs: Dict[str, Any]) -> StatusPayloadBuilder:
        """Add multiple configuration values."""
        self._payload["configuration"].update(configs)
        return self

    def with_event(self, event: LifecycleEvent) -> StatusPayloadBuilder:
        """Add a recent event."""
        event_dict = {
            "event_type": event.event_type,
            "timestamp": event.timestamp.isoformat(),
            "details": event.details,
        }
        if event.previous_state:
            event_dict["previous_state"] = event.previous_state.value
        if event.new_state:
            event_dict["new_state"] = event.new_state.value
        self._payload["recent_events"].append(event_dict)
        return self

    def with_dependency(self, name: str, status: str, message: str = "") -> StatusPayloadBuilder:
        """Add dependency status."""
        self._payload["dependencies"][name] = {
            "status": status,
            "message": message,
        }
        return self

    def with_custom_data(self, key: str, value: Any) -> StatusPayloadBuilder:
        """Add custom data."""
        self._payload["custom_data"][key] = value
        return self

    def build(self) -> Dict[str, Any]:
        """Build the final payload."""
        return self._payload


# ============================================================================
# Lifecycle State Machine Mixin
# ============================================================================


class LifecycleStateMixin:
    """Mixin for common lifecycle state management."""

    def __init__(self):
        self._lifecycle_state = LifecycleState.UNINITIALIZED
        self._state_lock = False
        self._lifecycle_events: List[LifecycleEvent] = []
        self._state_change_callbacks: List[Callable[[LifecycleEvent], None]] = []

    def get_lifecycle_state(self) -> LifecycleState:
        """Get current lifecycle state."""
        return self._lifecycle_state

    def is_running(self) -> bool:
        """Check if in RUNNING state."""
        return self._lifecycle_state == LifecycleState.RUNNING

    def is_stopped(self) -> bool:
        """Check if in STOPPED state."""
        return self._lifecycle_state == LifecycleState.STOPPED

    def is_paused(self) -> bool:
        """Check if in PAUSED state."""
        return self._lifecycle_state == LifecycleState.PAUSED
    
    def is_uninitialized(self) -> bool:
        """Check if in UNINITIALIZED state."""
        return self._lifecycle_state == LifecycleState.UNINITIALIZED

    def is_in_error(self) -> bool:
        """Check if in ERROR state."""
        return self._lifecycle_state == LifecycleState.ERROR

    def _transition_state(
        self,
        target_state: LifecycleState,
        details: Optional[Dict[str, Any]] = None,
    ) -> LifecycleEvent:
        """Transition to a new lifecycle state."""
        if self._state_lock:
            raise RuntimeError(f"Cannot transition: state lock is active")

        previous_state = self._lifecycle_state
        self._lifecycle_state = target_state

        event = LifecycleEvent(
            event_type=target_state.value,
            previous_state=previous_state,
            new_state=target_state,
            details=details or {},
        )

        self._lifecycle_events.append(event)
        for callback in self._state_change_callbacks:
            try:
                callback(event)
            except Exception:
                pass  # Suppress callback errors

        return event

    def on_state_change(self, callback: Callable[[LifecycleEvent], None]) -> None:
        """Register callback for state changes."""
        self._state_change_callbacks.append(callback)

    def get_lifecycle_events(self, limit: Optional[int] = None) -> List[LifecycleEvent]:
        """Get recent lifecycle events."""
        events = self._lifecycle_events
        if limit:
            events = events[-limit:]
        return events


# ============================================================================
# Manager Health Protocol (Abstract Base)
# ============================================================================


class ManagerHealthContract(ABC):
    """Protocol contract for manager/service status queries."""

    @abstractmethod
    def get_status(self) -> Dict[str, Any]:
        """
        Get comprehensive status payload.

        Returns:
            dict with keys: service_name, lifecycle_state, health_status,
                   metrics, configuration, recent_events, dependencies
        """
        pass

    @abstractmethod
    def validate(self) -> ValidationReport:
        """
        Validate configuration and internal state.

        Returns:
            ValidationReport with result (VALID/INVALID/WARNING)
        """
        pass

    @abstractmethod
    def health_check(self) -> HealthCheckResult:
        """
        Perform health check.

        Returns:
            HealthCheckResult with status and sub-checks
        """
        pass

    def start(self) -> None:
        """Start the manager/service."""
        pass

    def stop(self) -> None:
        """Stop the manager/service."""
        pass

    def pause(self) -> None:
        """Pause the manager/service."""
        pass

    def resume(self) -> None:
        """Resume a paused manager/service."""
        pass


# ============================================================================
# Standard Health Check Implementations
# ============================================================================


def check_dependency_availability(
    name: str,
    check_fn: Callable[[], bool],
    timeout_s: float = 5.0,
) -> tuple[bool, str]:
    """
    Check if a dependency is available.

    Args:
        name: Dependency name
        check_fn: Function that returns True if available
        timeout_s: Timeout for check

    Returns:
        Tuple of (available, message)
    """
    try:
        result = check_fn()
        message = f"{name} is available" if result else f"{name} is unavailable"
        return result, message
    except Exception as e:
        return False, f"{name} check failed: {str(e)}"


def check_resource_limits(
    resource_name: str,
    current: float,
    limit: float,
    warning_threshold: float = 0.8,
) -> tuple[str, bool]:
    """
    Check resource usage against limits.

    Args:
        resource_name: Resource name
        current: Current usage
        limit: Maximum limit
        warning_threshold: Warn if usage > this ratio of limit

    Returns:
        Tuple of (status, is_healthy)
    """
    ratio = current / limit if limit > 0 else 0.0

    if ratio > 1.0:
        return f"{resource_name} exceeded limit ({current}/{limit})", False
    elif ratio > warning_threshold:
        return f"{resource_name} near limit ({current}/{limit})", True
    else:
        return f"{resource_name} within limits ({current}/{limit})", True


# ============================================================================
# Composite Status Reporter
# ============================================================================


@dataclass
class CompositeStatusReport:
    """Aggregated status from multiple components."""

    components: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    aggregated_health: HealthStatus = HealthStatus.UNKNOWN
    aggregated_lifecycle_state: Optional[LifecycleState] = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    generation_time_ms: float = 0.0

    def add_component_status(self, name: str, status_dict: Dict[str, Any]) -> CompositeStatusReport:
        """Add status from a component."""
        self.components[name] = status_dict
        return self

    def compute_aggregate_health(self) -> HealthStatus:
        """Compute aggregated health from component statuses."""
        statuses = []
        for component_status in self.components.values():
            if "health_status" in component_status:
                status_str = component_status["health_status"]
                try:
                    statuses.append(HealthStatus(status_str))
                except ValueError:
                    statuses.append(HealthStatus.UNKNOWN)

        if not statuses:
            self.aggregated_health = HealthStatus.UNKNOWN
        elif HealthStatus.UNHEALTHY in statuses:
            self.aggregated_health = HealthStatus.UNHEALTHY
        elif HealthStatus.DEGRADED in statuses:
            self.aggregated_health = HealthStatus.DEGRADED
        else:
            self.aggregated_health = HealthStatus.HEALTHY

        return self.aggregated_health

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "components": self.components,
            "aggregated_health": self.aggregated_health.value,
            "aggregated_lifecycle_state": (
                self.aggregated_lifecycle_state.value
                if self.aggregated_lifecycle_state
                else None
            ),
            "timestamp": self.timestamp.isoformat(),
            "generation_time_ms": self.generation_time_ms,
        }
