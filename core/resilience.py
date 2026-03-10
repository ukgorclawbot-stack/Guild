from __future__ import annotations

"""Resilience primitives for retries, circuit breaking, and bulkheads.

⚠️ DEPRECATED (Wave 2 Consolidation, 2026-03-09):
   This module has been consolidated into core.resilience_primitives.
   Please use: from core.resilience_primitives import Bulkhead, CircuitBreaker, ResilientExecutor, RetryPolicy
   This module re-exports for backward compatibility but will be removed in a future release.
"""

import asyncio
import warnings
import random
import time
from dataclasses import dataclass
from enum import Enum
from typing import Any, Awaitable, Callable, Optional


# Emit deprecation warning on module load
warnings.warn(
    "core.resilience is deprecated. Use core.resilience_primitives instead.",
    DeprecationWarning,
    stacklevel=2
)


class CircuitBreakerState(Enum):
    """Finite states for the circuit breaker."""

    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreakerOpen(RuntimeError):
    """Raised when a circuit breaker is open."""


@dataclass
class RetryPolicy:
    """Retry policy configuration with jittered backoff settings."""

    max_attempts: int = 3
    base_delay: float = 0.5
    max_delay: float = 5.0
    jitter: float = 0.1


class CircuitBreaker:
    """Simple circuit breaker with open/half-open transitions."""

    def __init__(self, failure_threshold: int = 5, reset_timeout: float = 30.0) -> None:
        self.failure_threshold = failure_threshold
        self.reset_timeout = reset_timeout
        self._state = CircuitBreakerState.CLOSED
        self._failure_count = 0
        self._opened_at: Optional[float] = None

    @property
    def state(self) -> CircuitBreakerState:
        return self._state

    def allow(self) -> bool:
        if self._state == CircuitBreakerState.CLOSED:
            return True
        if self._state == CircuitBreakerState.HALF_OPEN:
            return True
        if self._opened_at is None:
            return False
        if time.time() - self._opened_at >= self.reset_timeout:
            self._state = CircuitBreakerState.HALF_OPEN
            return True
        return False

    def record_success(self) -> None:
        self._failure_count = 0
        self._opened_at = None
        self._state = CircuitBreakerState.CLOSED

    def record_failure(self) -> None:
        self._failure_count += 1
        if self._failure_count >= self.failure_threshold:
            self._state = CircuitBreakerState.OPEN
            self._opened_at = time.time()


class Bulkhead:
    """Concurrency limiter using an asyncio semaphore."""

    def __init__(self, max_concurrency: int = 5) -> None:
        self._semaphore = asyncio.Semaphore(max_concurrency)

    async def acquire(self) -> None:
        await self._semaphore.acquire()

    def release(self) -> None:
        self._semaphore.release()

    async def __aenter__(self) -> "Bulkhead":
        await self.acquire()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        self.release()


class ResilientExecutor:
    """Executes callables with circuit breaking, bulkheads, and retries."""

    def __init__(
        self,
        circuit_breaker: Optional[CircuitBreaker] = None,
        bulkhead: Optional[Bulkhead] = None,
        retry_policy: Optional[RetryPolicy] = None,
    ) -> None:
        self._breaker = circuit_breaker or CircuitBreaker()
        self._bulkhead = bulkhead or Bulkhead()
        self._retry = retry_policy or RetryPolicy()

    async def run(
        self,
        func: Callable[[], Any] | Callable[[], Awaitable[Any]],
        *,
        timeout_s: Optional[float] = None,
    ) -> Any:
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
        base = min(self._retry.base_delay * (2 ** (attempt - 1)), self._retry.max_delay)
        jitter = random.uniform(0, self._retry.jitter)
        return base + jitter
