"""
Canonical Resilience Primitives Module

Consolidates all circuit breaker, bulkhead, and retry patterns from:
- core/circuit_breaker.py (feature-complete CircuitBreaker)
- core/resilience.py (async-first patterns and ResilientExecutor)
- core/unified_orchestrator.py (embedded definitions)

This module provides authoritative implementations used across all subsystems,
preventing drift and reducing duplication.
"""

from __future__ import annotations

import asyncio
import random
import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple
from loguru import logger


# ============================================================================
# State enums (unified)
# ============================================================================


class CircuitBreakerState(Enum):
    """Finite states for the circuit breaker."""

    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Failing, reject requests
    HALF_OPEN = "half_open"  # Testing if recovered


class StepStatus(Enum):
    """Status of orchestration step."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    RETRY = "retry"


# ============================================================================
# Exception classes
# ============================================================================


class CircuitBreakerOpen(RuntimeError):
    """Raised when a circuit breaker is open."""


# ============================================================================
# Configuration dataclasses
# ============================================================================


@dataclass
class RetryPolicy:
    """Retry policy configuration with jittered backoff settings."""

    max_attempts: int = 3
    base_delay: float = 0.5
    max_delay: float = 5.0
    jitter: float = 0.1


@dataclass
class CircuitBreakerEvent:
    """Circuit breaker event for audit trail."""

    timestamp: datetime
    state: CircuitBreakerState
    event_type: str  # "opened", "closed", "half_open", "success", "failure", "reset"
    message: Optional[str] = None


# ============================================================================
# Circuit Breaker (unified from circuit_breaker.py with resilience.py simplifications)
# ============================================================================


class CircuitBreaker:
    """
    Implements circuit breaker pattern.

    Combines the feature-completeness of circuit_breaker.py with the simplicity
    of resilience.py. Supports sync detection via allow() and async via state property.
    """

    def __init__(
        self,
        name: str = "default",
        failure_threshold: int = 5,
        recovery_timeout_seconds: float = 60.0,
        success_threshold: int = 2,
        recovery_timeout: Optional[float] = None,
    ) -> None:
        """
        Initialize circuit breaker.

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

    # ---- Sync API (from resilience.py) ----
    @property
    def state(self) -> CircuitBreakerState:
        """Get current state (property interface)."""
        return self._state

    def allow(self) -> bool:
        """
        Check if a call is allowed (sync interface).

        Returns:
            True if call can proceed
        """
        if self._state == CircuitBreakerState.CLOSED:
            return True
        if self._state == CircuitBreakerState.HALF_OPEN:
            return True
        if self._opened_at is None:
            return False
        if (datetime.now() - self._opened_at).total_seconds() >= self.recovery_timeout_seconds:
            self._state = CircuitBreakerState.HALF_OPEN
            return True
        return False

    def record_success(self) -> None:
        """Record successful execution."""
        self._on_success()

    def record_failure(self) -> None:
        """Record failed execution."""
        self._on_failure("recorded via record_failure()")

    # ---- Full async call interface (from circuit_breaker.py) ----
    def call(
        self, func: Callable, *args, **kwargs
    ) -> Tuple[bool, Optional[Any], Optional[str]]:
        """
        Execute function through circuit breaker.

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

    # ---- Internal helpers ----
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
        """Check if should attempt recovery."""
        if not self._opened_at:
            return False
        elapsed = (datetime.now() - self._opened_at).total_seconds()
        return elapsed >= self.recovery_timeout_seconds

    def _record_event(self, event_type: str, message: Optional[str] = None) -> None:
        """Record circuit breaker event."""
        event = CircuitBreakerEvent(
            timestamp=datetime.now(),
            state=self._state,
            event_type=event_type,
            message=message,
        )
        self._events.append(event)

    # ---- Diagnostics ----
    def get_state(self) -> CircuitBreakerState:
        """Get current state."""
        return self._state

    def get_stats(self) -> Dict:
        """Get circuit breaker statistics."""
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
            "failure_count": self._failure_count,
            "success_count": self._success_count,
            "last_error": self._last_error,
            "time_until_recovery_seconds": time_until_recovery,
            "events": len(self._events),
        }

    def get_events(self, limit: int = 10) -> list[CircuitBreakerEvent]:
        """Get recent events."""
        return self._events[-limit:]

    def reset(self) -> None:
        """Reset circuit breaker to closed state."""
        self._state = CircuitBreakerState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._record_event("reset", "Circuit breaker manually reset")
        logger.info(f"{self.name}: Circuit breaker RESET")

    def is_available(self) -> bool:
        """Check if service is available."""
        return self._state in (CircuitBreakerState.CLOSED, CircuitBreakerState.HALF_OPEN)

    def can_execute(self) -> bool:
        """Check if execution is allowed (alias for is_available)."""
        return self.is_available()


# ============================================================================
# Bulkhead (from resilience.py with context manager)
# ============================================================================


class Bulkhead:
    """
    Bulkhead pattern for concurrency limiting and resource isolation.

    Uses asyncio.Semaphore for async context manager support.
    """

    def __init__(self, max_concurrency: int = 5, name: str = "default") -> None:
        """
        Initialize bulkhead.

        Args:
            max_concurrency: Maximum concurrent operations
            name: Bulkhead identifier
        """
        self.name = name
        self.max_concurrency = max_concurrency
        self._semaphore = asyncio.Semaphore(max_concurrency)
        self._active_count = 0
        self._total_acquired = 0

    async def acquire(self) -> None:
        """Acquire semaphore slot."""
        await self._semaphore.acquire()
        self._active_count += 1
        self._total_acquired += 1

    def release(self) -> None:
        """Release semaphore slot."""
        self._semaphore.release()
        self._active_count = max(0, self._active_count - 1)

    async def __aenter__(self) -> "Bulkhead":
        """Async context manager entry."""
        await self.acquire()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        """Async context manager exit."""
        self.release()

    async def execute(self, coro: Awaitable[Any]) -> Any:
        """Execute awaitable with bulkhead limit."""
        async with self:
            return await coro

    def get_stats(self) -> Dict[str, Any]:
        """Get bulkhead statistics."""
        return {
            "name": self.name,
            "max_concurrency": self.max_concurrency,
            "active": self._active_count,
            "total_acquired": self._total_acquired,
        }


# ============================================================================
# Circuit Breaker Group (from circuit_breaker.py)
# ============================================================================


class CircuitBreakerGroup:
    """Manages multiple circuit breakers."""

    def __init__(self) -> None:
        """Initialize circuit breaker group."""
        self._breakers: Dict[str, CircuitBreaker] = {}

    def add_breaker(self, breaker: CircuitBreaker) -> None:
        """Add or replace a circuit breaker."""
        self._breakers[breaker.name] = breaker

    def create_breaker(self, name: str, **kwargs) -> CircuitBreaker:
        """Create new circuit breaker."""
        breaker = CircuitBreaker(name, **kwargs)
        self._breakers[name] = breaker
        return breaker

    def get_breaker(self, name: str) -> Optional[CircuitBreaker]:
        """Get circuit breaker by name."""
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
        """Call function through named circuit breaker."""
        breaker = self.get_breaker(breaker_name)
        if not breaker:
            return False, None, f"Circuit breaker not found: {breaker_name}"
        return breaker.call(func, *args, **kwargs)

    def get_group_stats(self) -> Dict:
        """Get statistics for all breakers."""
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
        """Get names of unhealthy breakers."""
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
        """Reset all circuit breakers."""
        count = 0
        for breaker in self._breakers.values():
            if breaker.get_state() != CircuitBreakerState.CLOSED:
                breaker.reset()
                count += 1
        return count


# ============================================================================
# Resilient Executor (from resilience.py)
# ============================================================================


class ResilientExecutor:
    """Executes callables with circuit breaking, bulkheads, and retries."""

    def __init__(
        self,
        circuit_breaker: Optional[CircuitBreaker] = None,
        bulkhead: Optional[Bulkhead] = None,
        retry_policy: Optional[RetryPolicy] = None,
    ) -> None:
        """
        Initialize resilient executor.

        Args:
            circuit_breaker: Circuit breaker instance
            bulkhead: Bulkhead instance
            retry_policy: Retry policy
        """
        self._breaker = circuit_breaker or CircuitBreaker()
        self._bulkhead = bulkhead or Bulkhead()
        self._retry = retry_policy or RetryPolicy()

    async def run(
        self,
        func: Callable[[], Any] | Callable[[], Awaitable[Any]],
        *,
        timeout_s: Optional[float] = None,
    ) -> Any:
        """
        Execute function with resilience.

        Args:
            func: Callable to execute
            timeout_s: Optional timeout in seconds

        Returns:
            Function result

        Raises:
            CircuitBreakerOpen: If circuit breaker is open
        """
        if not self._breaker.allow():
            raise CircuitBreakerOpen("Circuit breaker is open")

        async with self._bulkhead:
            last_exc: Optional[BaseException] = None
            for attempt in range(1, self._retry.max_attempts + 1):
                try:
                    result = func()
                    if asyncio.iscoroutine(result):
                        if timeout_s is None:
                            result = await result
                        else:
                            result = await asyncio.wait_for(result, timeout=timeout_s)
                    self._breaker.record_success()
                    return result
                except Exception as exc:  # noqa: BLE001
                    last_exc = exc
                    self._breaker.record_failure()
                    if attempt >= self._retry.max_attempts:
                        break
                    await asyncio.sleep(self._backoff_delay(attempt))

            if last_exc:
                raise last_exc

        return None

    def _backoff_delay(self, attempt: int) -> float:
        """Calculate backoff delay with jitter."""
        base = min(
            self._retry.base_delay * (2 ** (attempt - 1)), self._retry.max_delay
        )
        jitter = random.uniform(0, self._retry.jitter)
        return base + jitter
