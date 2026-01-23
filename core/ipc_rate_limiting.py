"""
IPC Rate Limiting - Apply rate limiting to IPC commands.
"""

from typing import Dict, Optional
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import time


class RateLimitStrategy(Enum):
    """Rate limiting strategy."""

    TOKEN_BUCKET = "token_bucket"
    SLIDING_WINDOW = "sliding_window"
    FIXED_WINDOW = "fixed_window"


@dataclass
class RateLimitConfig:
    """Configuration for rate limiting."""

    commands_per_second: float = 10.0
    burst_size: int = 20
    strategy: RateLimitStrategy = RateLimitStrategy.TOKEN_BUCKET
    window_size_seconds: int = 60


@dataclass
class RateLimitMetrics:
    """Metrics for rate limiting."""

    total_requests: int = 0
    allowed_requests: int = 0
    rejected_requests: int = 0
    last_reset_time: datetime = field(default_factory=datetime.now)

    @property
    def rejection_rate(self) -> float:
        """Calculate rejection rate."""
        if self.total_requests == 0:
            return 0.0
        return self.rejected_requests / self.total_requests


@dataclass
class TokenBucket:
    """Token bucket for rate limiting."""

    capacity: int
    refill_rate: float
    tokens: float
    last_refill: datetime = field(default_factory=datetime.now)

    def get_tokens(self, count: int = 1) -> bool:
        """Check if tokens are available."""
        self._refill()
        if self.tokens >= count:
            self.tokens -= count
            return True
        return False

    def _refill(self) -> None:
        """Refill tokens based on elapsed time."""
        now = datetime.now()
        elapsed = (now - self.last_refill).total_seconds()
        self.tokens = min(self.capacity, self.tokens + (elapsed * self.refill_rate))
        self.last_refill = now


class IPCRateLimiter:
    """Rate limiter for IPC commands."""

    def __init__(self, config: Optional[RateLimitConfig] = None):
        """Initialize rate limiter."""
        self.config = config or RateLimitConfig()
        self._token_buckets: Dict[str, TokenBucket] = {}
        self._sliding_windows: Dict[str, list] = {}
        self._metrics: Dict[str, RateLimitMetrics] = {}

    def allow_command(self, client_id: str, command_id: str = "") -> bool:
        """Check if command is allowed."""
        if client_id not in self._metrics:
            self._metrics[client_id] = RateLimitMetrics()

        metrics = self._metrics[client_id]
        metrics.total_requests += 1

        if self.config.strategy == RateLimitStrategy.TOKEN_BUCKET:
            allowed = self._check_token_bucket(client_id)
        elif self.config.strategy == RateLimitStrategy.SLIDING_WINDOW:
            allowed = self._check_sliding_window(client_id)
        else:  # FIXED_WINDOW
            allowed = self._check_fixed_window(client_id)

        if allowed:
            metrics.allowed_requests += 1
        else:
            metrics.rejected_requests += 1

        return allowed

    def get_metrics(self, client_id: str) -> Optional[RateLimitMetrics]:
        """Get metrics for client."""
        return self._metrics.get(client_id)

    def reset_client(self, client_id: str) -> None:
        """Reset rate limit for client."""
        if client_id in self._token_buckets:
            self._token_buckets[client_id].tokens = self._token_buckets[
                client_id
            ].capacity
        if client_id in self._sliding_windows:
            self._sliding_windows[client_id].clear()
        if client_id in self._metrics:
            self._metrics[client_id] = RateLimitMetrics()

    def _check_token_bucket(self, client_id: str) -> bool:
        """Check token bucket strategy."""
        if client_id not in self._token_buckets:
            refill_rate = self.config.commands_per_second
            self._token_buckets[client_id] = TokenBucket(
                capacity=self.config.burst_size,
                refill_rate=refill_rate,
                tokens=self.config.burst_size,
            )

        bucket = self._token_buckets[client_id]
        return bucket.get_tokens(1)

    def _check_sliding_window(self, client_id: str) -> bool:
        """Check sliding window strategy."""
        if client_id not in self._sliding_windows:
            self._sliding_windows[client_id] = []

        window = self._sliding_windows[client_id]
        now = time.time()
        cutoff = now - self.config.window_size_seconds

        # Remove old entries
        self._sliding_windows[client_id] = [t for t in window if t > cutoff]

        max_requests = int(
            self.config.commands_per_second * self.config.window_size_seconds
        )
        if len(self._sliding_windows[client_id]) < max_requests:
            self._sliding_windows[client_id].append(now)
            return True
        return False

    def _check_fixed_window(self, client_id: str) -> bool:
        """Check fixed window strategy."""
        if client_id not in self._sliding_windows:
            self._sliding_windows[client_id] = []

        window = self._sliding_windows[client_id]
        now = time.time()
        window_start = (
            int(now / self.config.window_size_seconds)
        ) * self.config.window_size_seconds

        # Reset window if needed
        if window and window[0] < window_start:
            self._sliding_windows[client_id] = []

        max_requests = int(
            self.config.commands_per_second * self.config.window_size_seconds
        )
        if len(self._sliding_windows[client_id]) < max_requests:
            self._sliding_windows[client_id].append(now)
            return True
        return False

    def get_all_metrics(self) -> Dict[str, RateLimitMetrics]:
        """Get all metrics."""
        return self._metrics.copy()

    def estimate_retry_after(self, client_id: str) -> float:
        """Estimate retry-after time in seconds."""
        if self.config.strategy == RateLimitStrategy.TOKEN_BUCKET:
            if client_id in self._token_buckets:
                bucket = self._token_buckets[client_id]
                tokens_needed = 1 - bucket.tokens
                if tokens_needed > 0:
                    return tokens_needed / bucket.refill_rate
        return 1.0 / self.config.commands_per_second
