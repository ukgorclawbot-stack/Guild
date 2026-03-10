"""Test suite for consolidated resilience primitives."""

import asyncio
import pytest

from core.resilience_primitives import (
    CircuitBreaker,
    CircuitBreakerState,
    CircuitBreakerGroup,
    Bulkhead,
    RetryPolicy,
    ResilientExecutor,
    CircuitBreakerOpen,
)


def test_circuit_breaker_closed_state():
    """Circuit breaker starts in closed state."""
    cb = CircuitBreaker(name="test")
    assert cb.get_state() == CircuitBreakerState.CLOSED
    assert cb.allow()
    assert cb.is_available()


def test_circuit_breaker_opens_after_failures():
    """Circuit breaker opens after threshold failures."""
    cb = CircuitBreaker(name="test", failure_threshold=3)

    # Record failures
    cb.record_failure()
    cb.record_failure()
    assert cb.get_state() == CircuitBreakerState.CLOSED

    cb.record_failure()
    assert cb.get_state() == CircuitBreakerState.OPEN
    assert not cb.allow()


def test_circuit_breaker_call_interface():
    """Test traditional call() interface."""
    cb = CircuitBreaker(name="test", failure_threshold=2)

    def success_func():
        return "result"

    def failure_func():
        raise RuntimeError("fail")

    # Successful call
    ok, result, error = cb.call(success_func)
    assert ok is True
    assert result == "result"
    assert error is None

    # Failed call
    ok, result, error = cb.call(failure_func)
    assert ok is False
    assert error is not None

    # Another failed call opens circuit
    ok, result, error = cb.call(failure_func)
    assert ok is False

    # Next call rejected
    ok, result, error = cb.call(success_func)
    assert ok is False
    assert error == "Circuit breaker open"


def test_circuit_breaker_reset():
    """Circuit breaker can be manually reset."""
    cb = CircuitBreaker(name="test", failure_threshold=1)
    cb.record_failure()
    assert cb.get_state() == CircuitBreakerState.OPEN

    cb.reset()
    assert cb.get_state() == CircuitBreakerState.CLOSED
    assert cb.allow()


def test_circuit_breaker_stats():
    """Circuit breaker tracks statistics."""
    cb = CircuitBreaker(name="test", failure_threshold=2)

    def failing():
        raise RuntimeError("error")

    # Make 2 calls to hit threshold and open
    for _ in range(2):
        cb.call(failing)

    stats = cb.get_stats()
    assert stats["name"] == "test"
    assert stats["state"] == "open"
    assert stats["failures"] == 2


def test_circuit_breaker_group():
    """Circuit breaker group manages multiple breakers."""
    group = CircuitBreakerGroup()

    cb1 = group.create_breaker("breaker1", failure_threshold=1)
    cb2 = group.create_breaker("breaker2", failure_threshold=1)

    assert group.get_breaker("breaker1") is cb1
    assert group.get_all_breakers() == [cb1, cb2]

    # Record failures
    cb1.record_failure()
    assert cb1.get_state() == CircuitBreakerState.OPEN

    unhealthy = group.get_unhealthy_breakers()
    assert "breaker1" in unhealthy
    assert "breaker2" not in unhealthy


@pytest.mark.asyncio
async def test_bulkhead_concurrency_limit():
    """Bulkhead limits concurrent executions."""
    bulkhead = Bulkhead(max_concurrency=2, name="test")
    counter = {"active": 0, "max_active": 0}

    async def task():
        counter["active"] += 1
        counter["max_active"] = max(counter["max_active"], counter["active"])
        await asyncio.sleep(0.1)
        counter["active"] -= 1

    tasks = [bulkhead.execute(task()) for _ in range(5)]
    await asyncio.gather(*tasks)

    assert counter["max_active"] <= 2


@pytest.mark.asyncio
async def test_resilient_executor_basic():
    """ResilientExecutor runs function with resilience."""
    executor = ResilientExecutor()
    counter = {"calls": 0}

    async def increment():
        counter["calls"] += 1
        return counter["calls"]

    result = await executor.run(increment)
    assert result == 1


@pytest.mark.asyncio
async def test_resilient_executor_circuit_breaker_open():
    """ResilientExecutor respects circuit breaker state."""
    cb = CircuitBreaker(name="test", failure_threshold=1)
    executor = ResilientExecutor(circuit_breaker=cb)

    async def failing():
        raise RuntimeError("fail")

    # First call fails and opens circuit
    with pytest.raises(RuntimeError):
        await executor.run(failing)

    # Circuit is now open
    with pytest.raises(CircuitBreakerOpen):
        await executor.run(failing)


@pytest.mark.asyncio
async def test_retry_policy():
    """Retry policy controls retry behavior."""
    policy = RetryPolicy(max_attempts=3, base_delay=0.01, max_delay=0.1)
    assert policy.max_attempts == 3
    assert policy.base_delay == 0.01


@pytest.mark.asyncio
async def test_resilient_executor_retries():
    """ResilientExecutor retries on failure."""
    counter = {"attempts": 0}

    async def retry_func():
        counter["attempts"] += 1
        if counter["attempts"] < 3:
            raise RuntimeError("fail")
        return "success"

    executor = ResilientExecutor(
        retry_policy=RetryPolicy(max_attempts=3, base_delay=0.01)
    )
    result = await executor.run(retry_func)

    assert result == "success"
    assert counter["attempts"] == 3


def test_backward_compatibility_sync_api():
    """Circuit breaker provides backward-compatible sync API."""
    cb = CircuitBreaker(name="test")

    # Old resilience.py interface
    assert cb.allow()
    cb.record_success()
    assert cb.allow()
    cb.record_failure()
    assert cb.get_state() == CircuitBreakerState.CLOSED

    # Old circuit_breaker.py interface
    ok, result, error = cb.call(lambda: "ok")
    assert ok is True
    assert result == "ok"
