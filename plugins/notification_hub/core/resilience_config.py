"""Resilience configuration for notification_hub plugin."""

from dataclasses import dataclass, field
from typing import List


@dataclass
class ResilienceConfig:
    """Resilience configuration for notification_hub."""

    operation_timeout: int = 30  # seconds
    retry_count: int = 5
    retry_delay: int = 60  # seconds
    max_queue_size: int = 10000
    batch_size: int = 100
    rate_limit_per_minute: int = 1000
    channels: List[str] = field(
        default_factory=lambda: ["email", "slack", "webhook", "sms"]
    )
    priority_levels: List[str] = field(
        default_factory=lambda: ["critical", "high", "normal", "low"]
    )

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "operation_timeout": self.operation_timeout,
            "retry_count": self.retry_count,
            "retry_delay": self.retry_delay,
            "max_queue_size": self.max_queue_size,
            "batch_size": self.batch_size,
            "rate_limit_per_minute": self.rate_limit_per_minute,
            "channels": self.channels,
            "priority_levels": self.priority_levels,
        }

    def validate(self) -> bool:
        """Validate configuration values."""
        if self.operation_timeout <= 0:
            return False
        if self.retry_count < 0:
            return False
        if self.max_queue_size <= 0:
            return False
        if not self.channels:
            return False
        return True
