"""Circuit Breaker Pattern - Prevents cascading failures.

Implements circuit breaker with states: closed, open, half-open.
Part of AAS-258 infrastructure enhancement.

⚠️ DEPRECATED (Wave 2 Consolidation, 2026-03-09):
   This module has been consolidated into core.resilience_primitives.
   Please use: from core.resilience_primitives import CircuitBreaker, CircuitBreakerState
   This module re-exports for backward compatibility but will be removed in a future release.
"""

import warnings
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Dict, Optional, Callable, Any, Tuple
from loguru import logger


# Emit deprecation warning on module load
warnings.warn(
    "core.circuit_breaker is deprecated. Use core.resilience_primitives instead.",
    DeprecationWarning,
    stacklevel=2
)


class CircuitBreakerState(Enum):
    """Circuit breaker state."""

    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Failing, reject requests
    HALF_OPEN = "half_open"  # Testing if recovered


@dataclass
class CircuitBreakerEvent:
    """Circuit breaker event."""

    timestamp: datetime
    state: CircuitBreakerState
    event_type: str  # "opened", "closed", "half_open", "success", "failure"
    message: Optional[str] = None


class CircuitBreaker:
    """Implements circuit breaker pattern."""

    def __init__(
        self,
        name: str,
        failure_threshold: int = 5,
        recovery_timeout_seconds: float = 60.0,
        success_threshold: int = 2,
        recovery_timeout: Optional[float] = None,
    ):
        """Initialize circuit breaker.

        Args:
            name: Circuit breaker name
            failure_threshold: Failures before opening
            recovery_timeout_seconds: Time before attempting recovery
            recovery_timeout: Backwards-compatible alias for recovery_timeout_seconds
            success_threshold: Successes in half-open before closing
        """
        if recovery_timeout is not None:
            recovery_timeout_seconds = recovery_timeout
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout_seconds = recovery_timeout_seconds
        self.success_threshold = success_threshold

        self._state = CircuitBreakerState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._success_total = 0
        self._failure_total = 0
        self._last_failure_time: Optional[datetime] = None
        self._opened_at: Optional[datetime] = None
        self._events: list[CircuitBreakerEvent] = []
        self._call_count = 0
        self._last_error: Optional[str] = None

    def call(
        self, func: Callable, *args, **kwargs
    ) -> Tuple[bool, Optional[Any], Optional[str]]:
        """Execute function through circuit breaker.

        Args:
            func: Function to call
            *args: Function arguments
            **kwargs: Function keyword arguments

        Returns:
            Tuple of (success, result, error)
        """
        self._call_count += 1

        # Check state transitions
        if self._state == CircuitBreakerState.OPEN:
            if self._should_attempt_recovery():
                self._state = CircuitBreakerState.HALF_OPEN
                self._success_count = 0
                self._record_event("half_open", "Attempting recovery")
            else:
                self._last_error = "Circuit breaker open"
                return False, None, "Circuit breaker open"

        # Try to execute
        try:
            result = func(*args, **kwargs)
            self._on_success()
            return True, result, None

        except Exception as e:
            self._on_failure(str(e))
            return False, None, str(e)

    def _on_success(self) -> None:
        """Handle successful call."""
        self._success_total += 1
        self._record_event("success")
        if self._state == CircuitBreakerState.HALF_OPEN:
            self._success_count += 1

            if self._success_count >= self.success_threshold:
                self._close()
        else:
            # Reset failure count in closed state
            self._failure_count = 0
            self._success_count = 0

    def _on_failure(self, error: str) -> None:
        """Handle failed call."""
        self._failure_count += 1
        self._failure_total += 1
        self._last_failure_time = datetime.now()
        self._last_error = error
        self._record_event("failure", error)

        if self._state == CircuitBreakerState.HALF_OPEN:
            # Failed during recovery
            self._open()
        elif self._failure_count >= self.failure_threshold:
            self._open()

    def _open(self) -> None:
        """Open circuit breaker."""
        self._state = CircuitBreakerState.OPEN
        self._opened_at = datetime.now()
        self._record_event(
            "opened", f"Circuit breaker opened after {self._failure_count} failures"
        )
        logger.warning(f"{self.name}: Circuit breaker OPENED")

    def _close(self) -> None:
        """Close circuit breaker."""
        self._state = CircuitBreakerState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._record_event("closed", "Circuit breaker CLOSED, normal operation resumed")
        logger.info(f"{self.name}: Circuit breaker CLOSED")

    def _should_attempt_recovery(self) -> bool:
        """Check if should attempt recovery.

        Returns:
            True if recovery timeout elapsed
        """
        if not self._opened_at:
            return False

        elapsed = datetime.now() - self._opened_at
        return elapsed.total_seconds() >= self.recovery_timeout_seconds

    def _record_event(self, event_type: str, message: Optional[str] = None) -> None:
        """Record circuit breaker event.

        Args:
            event_type: Type of event
            message: Optional message
        """
        event = CircuitBreakerEvent(
            timestamp=datetime.now(),
            state=self._state,
            event_type=event_type,
            message=message,
        )
        self._events.append(event)

    def get_state(self) -> CircuitBreakerState:
        """Get current state.

        Returns:
            Current state
        """
        return self._state

    def get_stats(self) -> Dict:
        """Get circuit breaker statistics.

        Returns:
            Statistics dictionary
        """
        time_until_recovery = None
        if self._state == CircuitBreakerState.OPEN and self._opened_at:
            elapsed = (datetime.now() - self._opened_at).total_seconds()
            time_until_recovery = max(0, self.recovery_timeout_seconds - elapsed)

        return {
            "name": self.name,
            "state": self._state.value,
            "calls": self._call_count,
            "successes": self._success_total,
            "failures": self._failure_total,
            "total_calls": self._call_count,
            "failure_count": self._failure_count,
            "success_count": self._success_count,
            "last_error": self._last_error,
            "time_until_recovery_seconds": time_until_recovery,
            "events": len(self._events),
        }

    def get_events(self, limit: int = 10) -> list[CircuitBreakerEvent]:
        """Get recent events.

        Args:
            limit: Maximum events to return

        Returns:
            List of events
        """
        return self._events[-limit:]

    def reset(self) -> None:
        """Reset circuit breaker to closed state."""
        self._state = CircuitBreakerState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._record_event("reset", "Circuit breaker manually reset")
        logger.info(f"{self.name}: Circuit breaker RESET")

    def is_available(self) -> bool:
        """Check if service is available.

        Returns:
            True if can accept calls
        """
        if self._state == CircuitBreakerState.CLOSED:
            return True
        elif self._state == CircuitBreakerState.HALF_OPEN:
            return True
        return False


class CircuitBreakerGroup:
    """Manages multiple circuit breakers."""

    def __init__(self):
        """Initialize circuit breaker group."""
        self._breakers: Dict[str, CircuitBreaker] = {}

    def add_breaker(self, breaker: CircuitBreaker) -> None:
        """Add or replace a circuit breaker."""
        self._breakers[breaker.name] = breaker

    def create_breaker(self, name: str, **kwargs) -> CircuitBreaker:
        """Create new circuit breaker.

        Args:
            name: Breaker name
            **kwargs: Arguments for CircuitBreaker

        Returns:
            Created circuit breaker
        """
        breaker = CircuitBreaker(name, **kwargs)
        self._breakers[name] = breaker
        return breaker

    def get_breaker(self, name: str) -> Optional[CircuitBreaker]:
        """Get circuit breaker by name.

        Args:
            name: Breaker name

        Returns:
            Circuit breaker or None
        """
        return self._breakers.get(name)

    def get_all_breakers(self) -> list[CircuitBreaker]:
        """Get all breakers."""
        return list(self._breakers.values())

    def remove_breaker(self, name: str) -> bool:
        """Remove breaker by name."""
        return self._breakers.pop(name, None) is not None

    def call(
        self, breaker_name: str, func: Callable, *args, **kwargs
    ) -> Tuple[bool, Optional[Any], Optional[str]]:
        """Call function through named circuit breaker.

        Args:
            breaker_name: Circuit breaker name
            func: Function to call
            *args: Function arguments
            **kwargs: Function keyword arguments

        Returns:
            Tuple of (success, result, error)
        """
        breaker = self.get_breaker(breaker_name)
        if not breaker:
            return False, None, f"Circuit breaker not found: {breaker_name}"

        return breaker.call(func, *args, **kwargs)

    def get_group_stats(self) -> Dict:
        """Get statistics for all breakers.

        Returns:
            Statistics dictionary
        """
        breakers: Dict[str, Dict[str, Any]] = {}
        stats: Dict[str, Any] = {
            "total_breakers": len(self._breakers),
            "open_count": 0,
            "half_open_count": 0,
            "closed_count": 0,
            "breakers": breakers,
        }

        for name, breaker in self._breakers.items():
            state = breaker.get_state()
            breakers[name] = {
                "state": state.value,
                "calls": breaker._call_count,
                "failures": breaker._failure_count,
            }

            if state == CircuitBreakerState.OPEN:
                stats["open_count"] += 1
            elif state == CircuitBreakerState.HALF_OPEN:
                stats["half_open_count"] += 1
            else:
                stats["closed_count"] += 1

        return stats

    def get_unhealthy_breakers(self) -> list[str]:
        """Get names of unhealthy breakers.

        Returns:
            List of breaker names
        """
        return [
            name
            for name, breaker in self._breakers.items()
            if breaker.get_state()
            in [CircuitBreakerState.OPEN, CircuitBreakerState.HALF_OPEN]
        ]

    def get_health(self) -> Dict[str, Any]:
        """Get health summary for the group."""
        unhealthy = self.get_unhealthy_breakers()
        return {
            "status": "healthy" if not unhealthy else "degraded",
            "unhealthy": unhealthy,
            "stats": self.get_group_stats(),
        }

    def reset_all(self) -> int:
        """Reset all circuit breakers.

        Returns:
            Number of breakers reset
        """
        count = 0
        for breaker in self._breakers.values():
            if breaker.get_state() != CircuitBreakerState.CLOSED:
                breaker.reset()
                count += 1
        return count
