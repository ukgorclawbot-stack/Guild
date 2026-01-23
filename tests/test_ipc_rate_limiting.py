"""Tests for IPC Rate Limiting."""

import pytest
import time
from core.ipc_rate_limiting import (
    IPCRateLimiter,
    RateLimitConfig,
    RateLimitStrategy,
    TokenBucket,
)


def test_token_bucket_creation():
    """Test creating token bucket."""
    bucket = TokenBucket(capacity=10, refill_rate=1.0, tokens=10)
    assert bucket.capacity == 10
    assert bucket.tokens == 10


def test_token_bucket_get_tokens():
    """Test getting tokens from bucket."""
    bucket = TokenBucket(capacity=10, refill_rate=1.0, tokens=5)
    assert bucket.get_tokens(3)
    assert abs(bucket.tokens - 2) < 0.01


def test_token_bucket_insufficient_tokens():
    """Test insufficient tokens."""
    bucket = TokenBucket(capacity=10, refill_rate=1.0, tokens=2)
    assert not bucket.get_tokens(5)
    assert abs(bucket.tokens - 2) < 0.01


def test_rate_limiter_creation():
    """Test creating rate limiter."""
    config = RateLimitConfig(commands_per_second=10.0)
    limiter = IPCRateLimiter(config)
    assert limiter.config.commands_per_second == 10.0


def test_token_bucket_strategy_allow():
    """Test token bucket allows commands."""
    config = RateLimitConfig(
        commands_per_second=5.0,
        burst_size=5,
        strategy=RateLimitStrategy.TOKEN_BUCKET,
    )
    limiter = IPCRateLimiter(config)
    assert limiter.allow_command("client1")


def test_token_bucket_strategy_burst():
    """Test token bucket burst capacity."""
    config = RateLimitConfig(
        commands_per_second=1.0,
        burst_size=5,
        strategy=RateLimitStrategy.TOKEN_BUCKET,
    )
    limiter = IPCRateLimiter(config)
    for _ in range(5):
        assert limiter.allow_command("client1")
    assert not limiter.allow_command("client1")


def test_sliding_window_strategy():
    """Test sliding window strategy."""
    config = RateLimitConfig(
        commands_per_second=2.0,
        window_size_seconds=1,
        strategy=RateLimitStrategy.SLIDING_WINDOW,
    )
    limiter = IPCRateLimiter(config)
    assert limiter.allow_command("client1")
    assert limiter.allow_command("client1")
    assert not limiter.allow_command("client1")


def test_fixed_window_strategy():
    """Test fixed window strategy."""
    config = RateLimitConfig(
        commands_per_second=1.0,
        window_size_seconds=1,
        strategy=RateLimitStrategy.FIXED_WINDOW,
    )
    limiter = IPCRateLimiter(config)
    assert limiter.allow_command("client1")
    assert not limiter.allow_command("client1")


def test_get_metrics():
    """Test getting metrics."""
    config = RateLimitConfig(commands_per_second=10.0)
    limiter = IPCRateLimiter(config)
    limiter.allow_command("client1")
    limiter.allow_command("client1")

    metrics = limiter.get_metrics("client1")
    assert metrics.total_requests == 2
    assert metrics.allowed_requests == 2


def test_rejection_tracking():
    """Test tracking rejections."""
    config = RateLimitConfig(
        commands_per_second=1.0,
        burst_size=1,
        strategy=RateLimitStrategy.TOKEN_BUCKET,
    )
    limiter = IPCRateLimiter(config)
    limiter.allow_command("client1")
    limiter.allow_command("client1")

    metrics = limiter.get_metrics("client1")
    assert metrics.total_requests == 2
    assert metrics.rejected_requests == 1


def test_rejection_rate():
    """Test rejection rate calculation."""
    config = RateLimitConfig(
        commands_per_second=1.0,
        burst_size=1,
        strategy=RateLimitStrategy.TOKEN_BUCKET,
    )
    limiter = IPCRateLimiter(config)
    for _ in range(10):
        limiter.allow_command("client1")

    metrics = limiter.get_metrics("client1")
    assert metrics.rejection_rate > 0


def test_multiple_clients():
    """Test rate limiting for multiple clients."""
    config = RateLimitConfig(commands_per_second=2.0, burst_size=2)
    limiter = IPCRateLimiter(config)

    assert limiter.allow_command("client1")
    assert limiter.allow_command("client2")
    assert limiter.allow_command("client1")
    assert limiter.allow_command("client2")
    assert not limiter.allow_command("client1")
    assert not limiter.allow_command("client2")


def test_reset_client():
    """Test resetting client rate limit."""
    config = RateLimitConfig(commands_per_second=1.0, burst_size=1)
    limiter = IPCRateLimiter(config)
    limiter.allow_command("client1")
    assert not limiter.allow_command("client1")

    limiter.reset_client("client1")
    assert limiter.allow_command("client1")


def test_get_all_metrics():
    """Test getting all metrics."""
    config = RateLimitConfig(commands_per_second=10.0)
    limiter = IPCRateLimiter(config)
    limiter.allow_command("client1")
    limiter.allow_command("client2")

    all_metrics = limiter.get_all_metrics()
    assert "client1" in all_metrics
    assert "client2" in all_metrics


def test_estimate_retry_after():
    """Test retry-after estimation."""
    config = RateLimitConfig(commands_per_second=1.0, burst_size=1)
    limiter = IPCRateLimiter(config)
    limiter.allow_command("client1")

    retry_after = limiter.estimate_retry_after("client1")
    assert retry_after > 0


def test_token_refill():
    """Test token refill over time."""
    config = RateLimitConfig(commands_per_second=1.0, burst_size=10)
    limiter = IPCRateLimiter(config)

    # Use up burst
    for _ in range(10):
        limiter.allow_command("client1")
    assert not limiter.allow_command("client1")

    # Wait for refill
    time.sleep(1.5)
    assert limiter.allow_command("client1")
