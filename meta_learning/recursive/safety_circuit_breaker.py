"""Circuit breaker for recursive optimization safety."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

from ..core.base import BaseComponent


@dataclass
class CircuitBreakerState:
    """State for the safety circuit breaker."""

    is_open: bool
    failure_count: int
    last_failure: Optional[datetime]
    opened_at: Optional[datetime]
    open_until: Optional[datetime]


class SafetyCircuitBreaker(BaseComponent):
    """Circuit breaker that halts unsafe recursive optimization."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("safety_circuit_breaker", config)
        self.failure_threshold = self.config.get("failure_threshold", 3)
        self.cooldown_seconds = self.config.get("cooldown_seconds", 300)
        self.recovery_successes = self.config.get("recovery_successes", 2)
        self.state = CircuitBreakerState(
            is_open=False,
            failure_count=0,
            last_failure=None,
            opened_at=None,
            open_until=None,
        )
        self._success_streak = 0

    def initialize(self) -> None:
        """Initialize circuit breaker."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for SafetyCircuitBreaker")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate configuration."""
        if self.failure_threshold < 1:
            self.logger.error("failure_threshold must be >= 1")
            return False
        if self.cooldown_seconds < 0:
            self.logger.error("cooldown_seconds must be >= 0")
            return False
        if self.recovery_successes < 1:
            self.logger.error("recovery_successes must be >= 1")
            return False
        return True

    def can_proceed(self) -> bool:
        """Return whether optimization can proceed."""
        if not self.state.is_open:
            return True
        if self.state.open_until and datetime.now() >= self.state.open_until:
            self.reset()
            return True
        return False

    def record_failure(self, reason: str) -> CircuitBreakerState:
        """Record a safety failure and update breaker state."""
        now = datetime.now()
        self.state.failure_count += 1
        self.state.last_failure = now
        self._success_streak = 0

        if self.state.failure_count >= self.failure_threshold:
            self.trip(reason)
        return self.state

    def record_success(self) -> CircuitBreakerState:
        """Record a successful safety check."""
        if self.state.is_open:
            return self.state
        self._success_streak += 1
        if self._success_streak >= self.recovery_successes:
            self.state.failure_count = max(0, self.state.failure_count - 1)
            self._success_streak = 0
        return self.state

    def evaluate(self, safe_to_proceed: bool, reason: str) -> Dict[str, Any]:
        """Evaluate breaker based on safety decision."""
        if safe_to_proceed:
            self.record_success()
        else:
            self.record_failure(reason)

        return {
            "can_proceed": self.can_proceed(),
            "state": self.state,
        }

    def trip(self, reason: str) -> None:
        """Open the circuit breaker."""
        now = datetime.now()
        self.state.is_open = True
        self.state.opened_at = now
        self.state.open_until = now + timedelta(seconds=self.cooldown_seconds)
        self.logger.warning(f"Circuit breaker opened: {reason}")

    def reset(self) -> None:
        """Reset the circuit breaker."""
        self.state.is_open = False
        self.state.failure_count = 0
        self.state.opened_at = None
        self.state.open_until = None
        self._success_streak = 0

    def get_status(self) -> Dict[str, Any]:
        """Return circuit breaker status."""
        return {
            "is_open": self.state.is_open,
            "failure_count": self.state.failure_count,
            "last_failure": (
                self.state.last_failure.isoformat() if self.state.last_failure else None
            ),
            "opened_at": (
                self.state.opened_at.isoformat() if self.state.opened_at else None
            ),
            "open_until": (
                self.state.open_until.isoformat() if self.state.open_until else None
            ),
        }
