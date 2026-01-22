"""
Rate limiting framework for API endpoints and IPC communication.
Provides sliding window, token bucket, and leaky bucket implementations.
"""

from enum import Enum
from datetime import datetime, timedelta
from typing import Dict, Optional, Callable, Any
from dataclasses import dataclass, field
import asyncio
import time


class RateLimitStrategy(Enum):
    """Rate limiting strategies."""
    FIXED_WINDOW = "fixed_window"
    SLIDING_WINDOW = "sliding_window"
    TOKEN_BUCKET = "token_bucket"
    LEAKY_BUCKET = "leaky_bucket"


@dataclass
class RateLimitConfig:
    """Configuration for rate limiting."""
    strategy: RateLimitStrategy = RateLimitStrategy.SLIDING_WINDOW
    max_requests: int = 100
    window_size_seconds: int = 60
    bucket_capacity: float = 100.0
    refill_rate: float = 10.0  # tokens per second


@dataclass
class RateLimitStatus:
    """Status of rate limit check."""
    allowed: bool = True
    remaining: int = 0
    reset_at: Optional[datetime] = None
    retry_after_seconds: Optional[float] = None


class RateLimiter:
    """Base rate limiter class."""
    
    def __init__(self, config: RateLimitConfig):
        self.config = config
        self.requests: Dict[str, list] = {}
    
    async def check_limit(self, identifier: str) -> RateLimitStatus:
        """Check if request is within rate limit."""
        raise NotImplementedError


class SlidingWindowLimiter(RateLimiter):
    """Sliding window rate limiter."""
    
    async def check_limit(self, identifier: str) -> RateLimitStatus:
        """Check rate limit using sliding window."""
        now = datetime.now()
        
        if identifier not in self.requests:
            self.requests[identifier] = []
        
        # Remove old requests outside window
        cutoff = now - timedelta(seconds=self.config.window_size_seconds)
        self.requests[identifier] = [
            ts for ts in self.requests[identifier] if ts > cutoff
        ]
        
        if len(self.requests[identifier]) < self.config.max_requests:
            self.requests[identifier].append(now)
            remaining = self.config.max_requests - len(self.requests[identifier])
            return RateLimitStatus(
                allowed=True,
                remaining=remaining,
                reset_at=self.requests[identifier][0] + timedelta(seconds=self.config.window_size_seconds)
            )
        else:
            oldest = self.requests[identifier][0]
            reset_at = oldest + timedelta(seconds=self.config.window_size_seconds)
            retry_after = (reset_at - now).total_seconds()
            return RateLimitStatus(
                allowed=False,
                remaining=0,
                reset_at=reset_at,
                retry_after_seconds=retry_after
            )


class TokenBucketLimiter(RateLimiter):
    """Token bucket rate limiter."""
    
    def __init__(self, config: RateLimitConfig):
        super().__init__(config)
        self.buckets: Dict[str, Dict[str, Any]] = {}
    
    async def check_limit(self, identifier: str) -> RateLimitStatus:
        """Check rate limit using token bucket."""
        now = time.time()
        
        if identifier not in self.buckets:
            self.buckets[identifier] = {
                "tokens": self.config.bucket_capacity,
                "last_refill": now
            }
        
        bucket = self.buckets[identifier]
        
        # Add tokens based on time passed
        time_passed = now - bucket["last_refill"]
        new_tokens = time_passed * self.config.refill_rate
        bucket["tokens"] = min(
            self.config.bucket_capacity,
            bucket["tokens"] + new_tokens
        )
        bucket["last_refill"] = now
        
        if bucket["tokens"] >= 1.0:
            bucket["tokens"] -= 1.0
            return RateLimitStatus(
                allowed=True,
                remaining=int(bucket["tokens"]),
                reset_at=datetime.now() + timedelta(seconds=int(1.0 / self.config.refill_rate))
            )
        else:
            retry_after = (1.0 - bucket["tokens"]) / self.config.refill_rate
            return RateLimitStatus(
                allowed=False,
                remaining=0,
                retry_after_seconds=retry_after
            )


class RateLimitMiddleware:
    """Middleware for rate limiting."""
    
    def __init__(self, limiter: RateLimiter, get_identifier: Callable = None):
        self.limiter = limiter
        self.get_identifier = get_identifier or self._default_identifier
    
    @staticmethod
    def _default_identifier(request) -> str:
        """Default identifier extraction (IP address)."""
        return getattr(request, "client", ("unknown",))[0]
    
    async def __call__(self, request, call_next):
        """Rate limiting middleware."""
        identifier = self.get_identifier(request)
        status = await self.limiter.check_limit(identifier)
        
        if not status.allowed:
            return {
                "status": 429,
                "detail": "Rate limit exceeded",
                "retry_after": status.retry_after_seconds
            }
        
        response = await call_next(request)
        
        # Add rate limit headers
        response.headers["X-RateLimit-Remaining"] = str(status.remaining)
        if status.reset_at:
            response.headers["X-RateLimit-Reset"] = status.reset_at.isoformat()
        
        return response
