"""
Retry logic with exponential backoff for resilient operations.
"""

from enum import Enum
from typing import Callable, Any, Optional, Type, List, Tuple
from dataclasses import dataclass
import asyncio
import random
import logging


logger = logging.getLogger(__name__)


class RetryStrategy(Enum):
    """Retry strategies."""
    EXPONENTIAL_BACKOFF = "exponential_backoff"
    LINEAR_BACKOFF = "linear_backoff"
    FIXED_DELAY = "fixed_delay"
    RANDOM_JITTER = "random_jitter"


@dataclass
class RetryConfig:
    """Retry configuration."""
    max_retries: int = 3
    initial_delay: float = 1.0
    max_delay: float = 60.0
    strategy: RetryStrategy = RetryStrategy.EXPONENTIAL_BACKOFF
    exponential_base: float = 2.0
    jitter: bool = True
    retryable_exceptions: Tuple[Type[Exception], ...] = (Exception,)


class RetryMetrics:
    """Tracks retry metrics."""
    
    def __init__(self):
        self.total_attempts = 0
        self.total_retries = 0
        self.total_failures = 0
        self.total_successes = 0
    
    def record_attempt(self):
        self.total_attempts += 1
    
    def record_retry(self):
        self.total_retries += 1
    
    def record_success(self):
        self.total_successes += 1
    
    def record_failure(self):
        self.total_failures += 1
    
    @property
    def success_rate(self) -> float:
        return self.total_successes / max(self.total_attempts, 1)


class RetryHandler:
    """Handles retry logic."""
    
    def __init__(self, config: Optional[RetryConfig] = None):
        self.config = config or RetryConfig()
        self.metrics = RetryMetrics()
    
    def _calculate_delay(self, attempt: int) -> float:
        """Calculate delay for retry attempt."""
        if self.config.strategy == RetryStrategy.EXPONENTIAL_BACKOFF:
            delay = self.config.initial_delay * (self.config.exponential_base ** attempt)
        elif self.config.strategy == RetryStrategy.LINEAR_BACKOFF:
            delay = self.config.initial_delay * attempt
        elif self.config.strategy == RetryStrategy.FIXED_DELAY:
            delay = self.config.initial_delay
        elif self.config.strategy == RetryStrategy.RANDOM_JITTER:
            delay = random.uniform(self.config.initial_delay, self.config.max_delay)
        else:
            delay = self.config.initial_delay
        
        # Cap delay
        delay = min(delay, self.config.max_delay)
        
        # Add jitter if enabled
        if self.config.jitter and self.config.strategy != RetryStrategy.RANDOM_JITTER:
            jitter = random.uniform(0, delay * 0.1)  # 10% jitter
            delay += jitter
        
        return delay
    
    async def execute_with_retry(self, fn: Callable, *args, **kwargs) -> Any:
        """Execute function with retry logic."""
        self.metrics.record_attempt()
        last_exception = None
        
        for attempt in range(self.config.max_retries + 1):
            try:
                if asyncio.iscoroutinefunction(fn):
                    result = await fn(*args, **kwargs)
                else:
                    result = fn(*args, **kwargs)
                
                self.metrics.record_success()
                return result
            
            except self.config.retryable_exceptions as e:
                last_exception = e
                
                if attempt < self.config.max_retries:
                    self.metrics.record_retry()
                    delay = self._calculate_delay(attempt)
                    logger.warning(
                        f"Attempt {attempt + 1} failed: {e}. "
                        f"Retrying in {delay:.2f}s..."
                    )
                    await asyncio.sleep(delay)
                else:
                    self.metrics.record_failure()
                    logger.error(f"All retry attempts failed: {e}")
        
        if last_exception:
            raise last_exception


def retry(config: Optional[RetryConfig] = None):
    """Decorator for retry logic."""
    config = config or RetryConfig()
    handler = RetryHandler(config)
    
    def decorator(fn: Callable) -> Callable:
        async def async_wrapper(*args, **kwargs):
            return await handler.execute_with_retry(fn, *args, **kwargs)
        
        def sync_wrapper(*args, **kwargs):
            # For sync functions, create new event loop if needed
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    return loop.run_until_complete(handler.execute_with_retry(fn, *args, **kwargs))
                finally:
                    loop.close()
            else:
                return asyncio.run(handler.execute_with_retry(fn, *args, **kwargs))
        
        if asyncio.iscoroutinefunction(fn):
            return async_wrapper
        else:
            return sync_wrapper
    
    return decorator
