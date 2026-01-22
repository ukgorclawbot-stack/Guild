"""Tests for rate limiting, retry logic, and connection pooling."""

import pytest
import asyncio
from core.rate_limiting import (
    RateLimitStrategy, RateLimitConfig, RateLimiter,
    SlidingWindowLimiter, TokenBucketLimiter, RateLimitMiddleware
)
from core.retry_logic import RetryStrategy, RetryConfig, RetryHandler, retry
from core.connection_pooling import (
    DatabaseType, PoolConfig, PooledConnection, ConnectionPool,
    DatabaseConnectionManager
)


# ============================================================================
# Rate Limiting Tests
# ============================================================================

@pytest.mark.asyncio
async def test_sliding_window_limiter():
    """Test sliding window rate limiting."""
    config = RateLimitConfig(
        strategy=RateLimitStrategy.SLIDING_WINDOW,
        max_requests=3,
        window_size_seconds=1
    )
    limiter = SlidingWindowLimiter(config)
    
    # First 3 requests should be allowed
    for _ in range(3):
        status = await limiter.check_limit("client1")
        assert status.allowed
    
    # 4th request should be rejected
    status = await limiter.check_limit("client1")
    assert not status.allowed
    assert status.retry_after_seconds > 0


@pytest.mark.asyncio
async def test_token_bucket_limiter():
    """Test token bucket rate limiting."""
    config = RateLimitConfig(
        strategy=RateLimitStrategy.TOKEN_BUCKET,
        bucket_capacity=5.0,
        refill_rate=1.0
    )
    limiter = TokenBucketLimiter(config)
    
    # Consume tokens
    for _ in range(5):
        status = await limiter.check_limit("client1")
        assert status.allowed
    
    # Should be rejected when out of tokens
    status = await limiter.check_limit("client1")
    assert not status.allowed


def test_rate_limit_config():
    """Test rate limit config defaults."""
    config = RateLimitConfig()
    assert config.strategy == RateLimitStrategy.SLIDING_WINDOW
    assert config.max_requests == 100


# ============================================================================
# Retry Logic Tests
# ============================================================================

@pytest.mark.asyncio
async def test_retry_handler_success():
    """Test successful execution with retry handler."""
    config = RetryConfig(max_retries=3)
    handler = RetryHandler(config)
    
    async def success_fn():
        return "success"
    
    result = await handler.execute_with_retry(success_fn)
    assert result == "success"
    assert handler.metrics.total_successes == 1


@pytest.mark.asyncio
async def test_retry_handler_eventual_success():
    """Test eventual success after retries."""
    config = RetryConfig(
        max_retries=3,
        initial_delay=0.01,
        retryable_exceptions=(ValueError,)
    )
    handler = RetryHandler(config)
    
    attempt_count = 0
    
    async def eventual_success():
        nonlocal attempt_count
        attempt_count += 1
        if attempt_count < 3:
            raise ValueError("Not yet")
        return "success"
    
    result = await handler.execute_with_retry(eventual_success)
    assert result == "success"
    assert handler.metrics.total_retries == 2


@pytest.mark.asyncio
async def test_retry_handler_max_retries_exceeded():
    """Test failure after max retries."""
    config = RetryConfig(
        max_retries=2,
        initial_delay=0.01,
        retryable_exceptions=(ValueError,)
    )
    handler = RetryHandler(config)
    
    async def always_fails():
        raise ValueError("Always fails")
    
    with pytest.raises(ValueError):
        await handler.execute_with_retry(always_fails)
    
    assert handler.metrics.total_failures == 1


def test_retry_config_exponential_backoff():
    """Test exponential backoff calculation."""
    config = RetryConfig(
        strategy=RetryStrategy.EXPONENTIAL_BACKOFF,
        initial_delay=1.0,
        exponential_base=2.0
    )
    handler = RetryHandler(config)
    
    delay_1 = handler._calculate_delay(0)
    delay_2 = handler._calculate_delay(1)
    
    assert delay_2 > delay_1  # Exponential grows


# ============================================================================
# Connection Pooling Tests
# ============================================================================

@pytest.fixture
def mock_connection_pool():
    """Create mock connection pool."""
    config = PoolConfig(min_size=2, max_size=5)
    
    async def create_conn():
        return {"id": id({}), "connected": True}
    
    async def setup():
        pool = ConnectionPool(config, create_conn)
        await pool.initialize()
        return pool
    
    # Return coroutine that will be awaited in test
    return setup


@pytest.mark.asyncio
async def test_connection_pool_acquire_release(mock_connection_pool):
    """Test acquiring and releasing connections."""
    pool = await mock_connection_pool()
    conn = await pool.acquire()
    assert conn is not None
    assert pool.statistics.active_connections == 1
    
    await pool.release(conn)
    assert pool.statistics.active_connections == 0
    await pool.close()


@pytest.mark.asyncio
async def test_connection_pool_statistics(mock_connection_pool):
    """Test pool statistics."""
    pool = await mock_connection_pool()
    stats = pool.get_statistics()
    
    assert stats.total_connections >= 2
    assert stats.active_connections >= 0
    assert stats.total_acquired >= 0
    await pool.close()


@pytest.mark.asyncio
async def test_pooled_connection_lifecycle():
    """Test pooled connection lifecycle."""
    mock_conn = {"id": 1}
    
    class MockPool:
        pass
    
    pooled = PooledConnection(mock_conn, MockPool())
    assert not pooled.in_use
    assert pooled.connection == mock_conn


def test_pool_config_defaults():
    """Test pool config default values."""
    config = PoolConfig()
    assert config.min_size == 5
    assert config.max_size == 20
    assert config.timeout == 30.0


@pytest.mark.asyncio
async def test_database_connection_manager():
    """Test database connection manager."""
    manager = DatabaseConnectionManager()
    
    config = PoolConfig(min_size=1, max_size=3)
    
    async def create_conn():
        return {"id": id({})}
    
    pool = ConnectionPool(config, create_conn)
    await pool.initialize()
    manager.register_pool("test", pool)
    
    conn = await manager.get_connection("test")
    assert conn is not None
    
    await manager.release_connection(conn, "test")
    await manager.close_all()
