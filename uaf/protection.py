"""
API Protection Utilities for UAF
Includes exponential backoff, incremental delays, request batching, token-bucket rate limiting, and budget management.
"""

import time
import json
import random
import functools
import threading
from pathlib import Path
from datetime import datetime
from typing import Callable, Any, List, Optional, TypeVar, Generic, Dict
from .logging import logger
from .monitoring import MetricType

T = TypeVar("T")

def retry_with_exponential_backoff(
    max_retries: int = 5,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    jitter: bool = True,
    retry_on_exceptions: tuple = (Exception,),
):
    """
    Decorator for exponential backoff retry logic.
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> T:
            retries = 0
            last_exception = None
            
            while retries <= max_retries:
                try:
                    return func(*args, **kwargs)
                except retry_on_exceptions as e:
                    last_exception = e
                    retries += 1
                    if retries > max_retries:
                        logger.error(f"Max retries ({max_retries}) reached for {func.__name__}: {e}")
                        break
                    
                    delay = min(max_delay, base_delay * (2 ** (retries - 1)))
                    if jitter:
                        delay *= (0.5 + random.random())
                    
                    logger.warning(
                        f"Retry {retries}/{max_retries} for {func.__name__} "
                        f"after {delay:.2f}s due to: {type(e).__name__}: {e}"
                    )
                    time.sleep(delay)
                except Exception as e:
                    logger.error(f"Non-retryable exception in {func.__name__}: {e}")
                    raise
            
            if last_exception:
                raise last_exception
            raise RuntimeError(f"Unknown error in retry wrapper for {func.__name__}")
            
        return wrapper
    return decorator


class TokenBucketRateLimiter:
    """
    Thread-safe token bucket rate limiter for proactive limiting (RPM/TPM).
    """
    def __init__(self, capacity: float, refill_rate: float):
        """
        Args:
            capacity: Maximum number of tokens in the bucket (burst size).
            refill_rate: Tokens added per second.
        """
        self.capacity = capacity
        self.refill_rate = refill_rate
        self.tokens = capacity
        self.last_refill_time = time.monotonic()
        self.lock = threading.Lock()

    def consume(self, amount: float = 1.0) -> bool:
        """
        Attempt to consume tokens from the bucket.
        Returns True if tokens were available and consumed, False otherwise.
        """
        with self.lock:
            self._refill()
            if self.tokens >= amount:
                self.tokens -= amount
                return True
            return False

    def wait_and_consume(self, amount: float = 1.0, timeout: Optional[float] = None) -> bool:
        """
        Wait until enough tokens are available to consume.
        """
        start_time = time.monotonic()
        while True:
            with self.lock:
                self._refill()
                if self.tokens >= amount:
                    self.tokens -= amount
                    return True
            
            if timeout and (time.monotonic() - start_time) > timeout:
                return False
                
            # Sleep for a short interval before checking again
            time.sleep(0.1)

    def _refill(self):
        now = time.monotonic()
        elapsed = now - self.last_refill_time
        self.tokens = min(self.capacity, self.tokens + elapsed * self.refill_rate)
        self.last_refill_time = now


class IncrementalDelay:
    """
    Manages an incremental delay that increases with failures and decreases with successes.
    """
    def __init__(self, initial_delay: float = 0.0, step: float = 1.0, max_delay: float = 30.0):
        self.current_delay = initial_delay
        self.step = step
        self.max_delay = max_delay

    def wait(self, observability=None):
        if self.current_delay > 0:
            logger.debug(f"Applying incremental delay: {self.current_delay:.2f}s")
            if observability:
                observability.metrics.increment_counter("api_throttle_count")
                observability.metrics.record_metric("api_throttle_delay_ms", self.current_delay * 1000, MetricType.HISTOGRAM)
            time.sleep(self.current_delay)

    def record_failure(self):
        self.current_delay = min(self.max_delay, self.current_delay + self.step)

    def record_success(self):
        self.current_delay = max(0.0, self.current_delay - (self.step * 0.5))


class RequestBatcher(Generic[T]):
    """
    Batches requests and processes them in chunks to stay within rate limits.
    Can adaptively adjust batch size and delays if observability is provided.
    """
    def __init__(
        self, 
        batch_size: int = 10, 
        delay_between_batches: float = 2.0,
        observability = None
    ):
        self.initial_batch_size = batch_size
        self.current_batch_size = batch_size
        self.initial_delay = delay_between_batches
        self.current_delay = delay_between_batches
        self.observability = observability
        self._last_throttle_count = 0
        
        if observability:
            self._last_throttle_count = self.observability.metrics.get_counter("api_throttle_count")

    def execute_batch(self, items: List[Any], processor: Callable[[Any], T]) -> List[T]:
        results = []
        i = 0
        while i < len(items):
            batch_size = max(1, self.current_batch_size)
            batch = items[i : i + batch_size]
            
            if i > 0 and self.current_delay > 0:
                logger.info(f"Adaptive batching delay: sleeping {self.current_delay:.2f}s...")
                time.sleep(self.current_delay)
            
            logger.info(f"Processing batch ({len(batch)} items, size={self.current_batch_size})")
            
            for item in batch:
                results.append(processor(item))
            
            i += len(batch)
            if self.observability:
                self._adapt_parameters()
                
        return results

    def _adapt_parameters(self):
        current_throttle = self.observability.metrics.get_counter("api_throttle_count")
        if current_throttle > self._last_throttle_count:
            self.current_batch_size = max(1, self.current_batch_size // 2)
            self.current_delay = min(60.0, self.current_delay * 2.0 + 1.0)
            logger.warning(
                f"Adaptive batching: throttles detected. Reducing batch size to {self.current_batch_size} "
                f"and increasing delay to {self.current_delay:.2f}s"
            )
        else:
            if self.current_batch_size < self.initial_batch_size:
                self.current_batch_size += 1
            if self.current_delay > self.initial_delay:
                self.current_delay = max(self.initial_delay, self.current_delay * 0.9)
        self._last_throttle_count = current_throttle


class BudgetManager:
    """
    Tracks and enforces a spending budget for API calls, supporting per-source quotas.
    """
    def __init__(self, daily_limit_usd: float = 10.0, storage_path: Optional[Path] = None):
        self.daily_limit_usd = daily_limit_usd
        self.storage_path = storage_path or Path("artifacts/budget_stats.json")
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self.current_spending = self._load_spending()
        self.per_source_limits: Dict[str, float] = {}

    def _load_spending(self) -> Dict[str, float]:
        if self.storage_path.exists():
            try:
                data = json.loads(self.storage_path.read_text())
                today = datetime.now().strftime("%Y-%m-%d")
                if data.get("date") == today:
                    return data.get("spending", {})
            except Exception as e:
                logger.warning(f"Failed to load budget stats: {e}")
        return {}

    def _save_spending(self):
        try:
            today = datetime.now().strftime("%Y-%m-%d")
            data = {
                "date": today,
                "spending": self.current_spending,
                "total_today": round(sum(self.current_spending.values()), 4),
                "limits": self.per_source_limits
            }
            self.storage_path.write_text(json.dumps(data, indent=2))
        except Exception as e:
            logger.warning(f"Failed to save budget stats: {e}")

    def set_source_limit(self, source: str, limit_usd: float):
        """Set a specific daily budget for a source."""
        self.per_source_limits[source] = limit_usd
        self._save_spending()

    def record_cost(self, source: str, cost_usd: float):
        self.current_spending[source] = self.current_spending.get(source, 0.0) + cost_usd
        self._save_spending()

    def is_within_budget(self, source: Optional[str] = None) -> bool:
        """Check if total spending (or specific source spending) is within limits."""
        total_spending = sum(self.current_spending.values())
        if total_spending >= self.daily_limit_usd:
            return False
            
        if source and source in self.per_source_limits:
            source_spending = self.current_spending.get(source, 0.0)
            if source_spending >= self.per_source_limits[source]:
                return False
                
        return True

    def get_remaining_budget(self) -> float:
        return max(0.0, self.daily_limit_usd - sum(self.current_spending.values()))

    def get_spending_ratio(self) -> float:
        """Return ratio of budget consumed (0.0 to 1.0)."""
        if self.daily_limit_usd <= 0:
            return 1.0
        return sum(self.current_spending.values()) / self.daily_limit_usd


class TaskSupervisor:
    """
    Monitors and restarts background asyncio tasks.
    Implements a 'self-healing' pattern for core background services.
    """
    def __init__(self, max_restarts: int = 5, backoff_base: float = 2.0):
        self.max_restarts = max_restarts
        self.backoff_base = backoff_base
        self.managed_tasks: Dict[str, Dict[str, Any]] = {}
        self._running = True

    async def supervise(self, name: str, coro_func: Callable, *args, **kwargs):
        """
        Run a coroutine and restart it if it fails.
        
        Args:
            name: Human-readable name for the task.
            coro_func: The function that returns a coroutine.
            *args, **kwargs: Arguments passed to coro_func.
        """
        restarts = 0
        self.managed_tasks[name] = {
            "status": "starting",
            "restarts": 0,
            "last_error": None
        }

        while self._running and restarts <= self.max_restarts:
            try:
                self.managed_tasks[name]["status"] = "running"
                logger.info(f"Supervisor: Starting task '{name}'")
                await coro_func(*args, **kwargs)
                
                # If it exits cleanly, we might not want to restart? 
                # For now assume background tasks should run forever.
                logger.warning(f"Supervisor: Task '{name}' exited cleanly. Restarting...")
                
            except asyncio.CancelledError:
                self.managed_tasks[name]["status"] = "cancelled"
                logger.info(f"Supervisor: Task '{name}' cancelled.")
                raise
            except Exception as e:
                restarts += 1
                self.managed_tasks[name]["restarts"] = restarts
                self.managed_tasks[name]["last_error"] = str(e)
                self.managed_tasks[name]["status"] = "crashed"
                
                if restarts > self.max_restarts:
                    logger.critical(f"Supervisor: Task '{name}' failed {restarts} times. Giving up.")
                    break
                
                delay = self.backoff_base ** restarts
                logger.error(
                    f"Supervisor: Task '{name}' crashed (Error: {e}). "
                    f"Restart {restarts}/{self.max_restarts} in {delay:.1f}s..."
                )
                await asyncio.sleep(delay)

    def stop(self):
        """Stop all supervised tasks."""
        self._running = False

    def get_status(self) -> Dict[str, Any]:
        """Return status of all supervised tasks."""
        return self.managed_tasks


class CircuitBreaker:
    """
    Prevents repeated calls to a service that is failing.
    States: CLOSED (requests pass), OPEN (requests fail fast), HALF_OPEN (one test request allowed).
    """
    def __init__(self, failure_threshold: int = 5, recovery_timeout: int = 60):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_count = 0
        self.state = "CLOSED"
        self.last_failure_time = 0.0

    @property
    def is_open(self) -> bool:
        if self.state == "OPEN":
            if (time.monotonic() - self.last_failure_time) > self.recovery_timeout:
                self.state = "HALF_OPEN"
            return True
        return False

    def record_failure(self):
        self.failure_count += 1
        if self.failure_count >= self.failure_threshold:
            self.state = "OPEN"
            self.last_failure_time = time.monotonic()
            logger.warning(f"Circuit Breaker tripped! State is now OPEN for {self.recovery_timeout}s.")

    def record_success(self):
        self.failure_count = 0
        if self.state == "HALF_OPEN":
            self.state = "CLOSED"
            logger.info("Circuit Breaker is now CLOSED after successful recovery.")

    def call(self, func, *args, **kwargs):
        """
        Execute the function if the circuit is closed or half-open.
        """
        if self.is_open and self.state != "HALF_OPEN":
            raise RuntimeError("Circuit is open. Call rejected.")

        try:
            result = func(*args, **kwargs)
            self.record_success()
            return result
        except Exception as e:
            self.record_failure()
            raise e
