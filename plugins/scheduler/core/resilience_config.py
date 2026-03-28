"""Resilience configuration for scheduler plugin."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class ResilienceConfig:
    """Resilience configuration for scheduler."""

    operation_timeout: int = 60  # seconds
    retry_count: int = 3
    retry_delay: int = 30  # seconds
    max_concurrent_tasks: int = 50
    task_timeout: int = 3600  # seconds (1 hour)
    missed_deadline_threshold: int = 300  # seconds
    dependency_check_interval: int = 10  # seconds
    schedule_lookahead: int = 86400  # seconds (24 hours)

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "operation_timeout": self.operation_timeout,
            "retry_count": self.retry_count,
            "retry_delay": self.retry_delay,
            "max_concurrent_tasks": self.max_concurrent_tasks,
            "task_timeout": self.task_timeout,
            "missed_deadline_threshold": self.missed_deadline_threshold,
            "dependency_check_interval": self.dependency_check_interval,
            "schedule_lookahead": self.schedule_lookahead,
        }

    def validate(self) -> bool:
        """Validate configuration values."""
        if self.operation_timeout <= 0:
            return False
        if self.retry_count < 0:
            return False
        if self.max_concurrent_tasks <= 0:
            return False
        if self.task_timeout <= 0:
            return False
        return True
