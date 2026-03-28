"""Resilience configuration for resource_broker plugin."""

from dataclasses import dataclass, field
from typing import Dict


@dataclass
class ResilienceConfig:
    """Resilience configuration for resource_broker."""

    operation_timeout: int = 30  # seconds
    retry_count: int = 3
    lease_duration: int = 300  # seconds
    lease_renewal_threshold: int = 60  # seconds before expiry
    max_concurrent_allocations: int = 100
    lock_wait_timeout: int = 10  # seconds
    default_quotas: Dict[str, int] = field(
        default_factory=lambda: {"cpu": 8, "memory_gb": 32, "storage_gb": 100}
    )

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "operation_timeout": self.operation_timeout,
            "retry_count": self.retry_count,
            "lease_duration": self.lease_duration,
            "lease_renewal_threshold": self.lease_renewal_threshold,
            "max_concurrent_allocations": self.max_concurrent_allocations,
            "lock_wait_timeout": self.lock_wait_timeout,
            "default_quotas": self.default_quotas,
        }

    def validate(self) -> bool:
        """Validate configuration values."""
        if self.operation_timeout <= 0:
            return False
        if self.retry_count < 0:
            return False
        if self.lease_duration <= 0:
            return False
        if self.lease_renewal_threshold >= self.lease_duration:
            return False
        return True
