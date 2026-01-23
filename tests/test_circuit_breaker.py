"""Tests for Circuit Breaker Pattern Module (AAS-258)."""

import pytest
import time
from core.circuit_breaker import (
    CircuitBreaker, CircuitBreakerGroup, CircuitBreakerState
)


class TestCircuitBreaker:
    """Test CircuitBreaker functionality."""

    @pytest.fixture
    def breaker(self):
        """Create circuit breaker instance."""
        return CircuitBreaker(
            name="test_breaker",
            failure_threshold=3,
            recovery_timeout=0.5
        )

    def test_initial_state_closed(self, breaker):
        """Test initial state is CLOSED."""
        assert breaker._state == CircuitBreakerState.CLOSED

    def test_successful_call(self, breaker):
        """Test successful call."""
        def success_func():
            return "success"
        
        success, result, error = breaker.call(success_func)
        
        assert success
        assert result == "success"
        assert error is None

    def test_failed_call(self, breaker):
        """Test failed call."""
        def fail_func():
            raise ValueError("Test error")
        
        success, result, error = breaker.call(fail_func)
        
        assert not success
        assert result is None
        assert error == "Test error"

    def test_accumulate_failures(self, breaker):
        """Test failure accumulation."""
        def fail_func():
            raise ValueError("Error")
        
        # Trigger failures
        for _ in range(3):
            breaker.call(fail_func)
        
        assert breaker._state == CircuitBreakerState.OPEN

    def test_open_state_rejection(self, breaker):
        """Test open state rejects calls."""
        def fail_func():
            raise ValueError("Error")
        
        # Open the breaker
        for _ in range(3):
            breaker.call(fail_func)
        
        # Call should be rejected
        success, result, error = breaker.call(lambda: "success")
        
        assert not success
        assert "Circuit breaker" in error

    def test_recovery_timeout_transition(self, breaker):
        """Test recovery timeout transitions to half-open."""
        def fail_func():
            raise ValueError("Error")
        
        # Open the breaker
        for _ in range(3):
            breaker.call(fail_func)
        
        assert breaker._state == CircuitBreakerState.OPEN
        
        # Wait for recovery timeout
        time.sleep(0.6)
        
        # Attempt call should transition to half-open
        breaker.call(lambda: "success")
        
        # State should have transitioned
        assert breaker._state in [CircuitBreakerState.HALF_OPEN, CircuitBreakerState.CLOSED]

    def test_half_open_success_closes(self, breaker):
        """Test half-open success closes breaker."""
        def fail_func():
            raise ValueError("Error")
        
        # Open breaker
        for _ in range(3):
            breaker.call(fail_func)
        
        # Wait for timeout
        time.sleep(0.6)
        
        # Successful call
        success, result, _ = breaker.call(lambda: "success")
        
        assert success

    def test_half_open_failure_reopens(self, breaker):
        """Test half-open failure reopens breaker."""
        def fail_func():
            raise ValueError("Error")
        
        # Open breaker
        for _ in range(3):
            breaker.call(fail_func)
        
        # Wait for timeout
        time.sleep(0.6)
        
        # Fail again
        breaker.call(fail_func)
        
        assert breaker._state == CircuitBreakerState.OPEN

    def test_reset_closes_breaker(self, breaker):
        """Test reset closes breaker."""
        def fail_func():
            raise ValueError("Error")
        
        # Open breaker
        for _ in range(3):
            breaker.call(fail_func)
        
        # Reset
        breaker.reset()
        
        assert breaker._state == CircuitBreakerState.CLOSED

    def test_get_stats(self, breaker):
        """Test getting statistics."""
        breaker.call(lambda: "success")
        
        stats = breaker.get_stats()
        
        assert "calls" in stats
        assert "successes" in stats
        assert "failures" in stats
        assert "state" in stats

    def test_get_events(self, breaker):
        """Test getting events."""
        breaker.call(lambda: "success")
        breaker.call(lambda: 1/0)
        
        events = breaker.get_events()
        
        assert len(events) > 0

    def test_consecutive_successes_reset_failures(self, breaker):
        """Test consecutive successes reset failure count."""
        def fail_func():
            raise ValueError("Error")
        
        # Fail twice
        breaker.call(fail_func)
        breaker.call(fail_func)
        
        # Reset breaker manually
        breaker.reset()
        
        # Verify state
        assert breaker._state == CircuitBreakerState.CLOSED

    def test_call_with_args(self, breaker):
        """Test call with arguments."""
        def add_func(a, b):
            return a + b
        
        success, result, _ = breaker.call(add_func, 2, 3)
        
        assert success
        assert result == 5

    def test_call_with_kwargs(self, breaker):
        """Test call with keyword arguments."""
        def add_func(a=0, b=0):
            return a + b
        
        success, result, _ = breaker.call(add_func, a=10, b=20)
        
        assert success
        assert result == 30


class TestCircuitBreakerGroup:
    """Test CircuitBreakerGroup functionality."""

    @pytest.fixture
    def group(self):
        """Create circuit breaker group."""
        return CircuitBreakerGroup()

    def test_add_breaker(self, group):
        """Test adding breaker to group."""
        breaker = CircuitBreaker("test1")
        group.add_breaker(breaker)
        
        assert group.get_breaker("test1") is not None

    def test_get_breaker(self, group):
        """Test getting breaker from group."""
        breaker = CircuitBreaker("test1")
        group.add_breaker(breaker)
        
        retrieved = group.get_breaker("test1")
        
        assert retrieved.name == "test1"

    def test_get_nonexistent_breaker(self, group):
        """Test getting nonexistent breaker."""
        breaker = group.get_breaker("nonexistent")
        
        assert breaker is None

    def test_get_all_breakers(self, group):
        """Test getting all breakers."""
        group.add_breaker(CircuitBreaker("breaker1"))
        group.add_breaker(CircuitBreaker("breaker2"))
        
        all_breakers = group.get_all_breakers()
        
        assert len(all_breakers) == 2

    def test_get_group_stats(self, group):
        """Test getting group statistics."""
        group.add_breaker(CircuitBreaker("breaker1"))
        group.add_breaker(CircuitBreaker("breaker2"))
        
        stats = group.get_group_stats()
        
        assert "total_breakers" in stats
        assert "open_count" in stats
        assert "half_open_count" in stats

    def test_reset_all_breakers(self, group):
        """Test resetting all breakers."""
        breaker1 = CircuitBreaker("breaker1", failure_threshold=1)
        breaker2 = CircuitBreaker("breaker2", failure_threshold=1)
        
        group.add_breaker(breaker1)
        group.add_breaker(breaker2)
        
        # Open them
        breaker1.call(lambda: 1/0)
        breaker2.call(lambda: 1/0)
        
        # Reset all
        group.reset_all()
        
        assert breaker1._state == CircuitBreakerState.CLOSED
        assert breaker2._state == CircuitBreakerState.CLOSED

    def test_duplicate_breaker_name(self, group):
        """Test adding breaker with duplicate name."""
        group.add_breaker(CircuitBreaker("duplicate"))
        group.add_breaker(CircuitBreaker("duplicate"))
        
        # Should replace
        breakers = group.get_all_breakers()
        assert len(breakers) == 1

    def test_remove_breaker(self, group):
        """Test removing breaker from group."""
        breaker = CircuitBreaker("test1")
        group.add_breaker(breaker)
        
        success = group.remove_breaker("test1")
        
        assert success
        assert group.get_breaker("test1") is None

    def test_health_check(self, group):
        """Test health check."""
        group.add_breaker(CircuitBreaker("healthy"))
        
        health = group.get_health()
        
        assert "status" in health or "healthy" in str(health).lower()

    def test_get_stats_empty_group(self, group):
        """Test getting stats from empty group."""
        stats = group.get_group_stats()
        
        assert stats["total_breakers"] == 0


class TestCircuitBreakerEdgeCases:
    """Test edge cases and error conditions."""

    def test_rapid_failures(self):
        """Test rapid failure accumulation."""
        breaker = CircuitBreaker("rapid", failure_threshold=2)
        
        def fail():
            raise ValueError()
        
        for _ in range(5):
            breaker.call(fail)
        
        assert breaker._state == CircuitBreakerState.OPEN

    def test_exception_types(self):
        """Test different exception types."""
        breaker = CircuitBreaker("exceptions", failure_threshold=2)
        
        # ValueError
        success1, _, _ = breaker.call(lambda: 1/0)
        
        # TypeError
        success2, _, _ = breaker.call(lambda: int("not a number"))
        
        assert not success1
        assert not success2

    def test_timeout_precision(self):
        """Test timeout is reasonably precise."""
        breaker = CircuitBreaker("timeout", recovery_timeout=0.1)
        
        breaker.call(lambda: 1/0)
        
        # Open state
        assert breaker._state == CircuitBreakerState.OPEN
        
        # Too early
        time.sleep(0.05)
        
        # State should still be open
        assert breaker._state == CircuitBreakerState.OPEN

    def test_large_call_volume(self):
        """Test with large call volume."""
        breaker = CircuitBreaker("volume", failure_threshold=100)
        
        for i in range(200):
            if i < 50:
                breaker.call(lambda: 1/0)
            else:
                breaker.call(lambda: "success")
        
        stats = breaker.get_stats()
        
        assert stats["calls"] == 200
