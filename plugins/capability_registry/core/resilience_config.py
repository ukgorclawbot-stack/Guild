"""Resilience configuration for capability_registry plugin."""

from dataclasses import dataclass


@dataclass
class ResilienceConfig:
    """Resilience configuration for capability_registry."""

    registration_timeout: int = 15  # seconds
    lookup_timeout: int = 5  # seconds
    storage_timeout: int = 10  # seconds
    retry_count: int = 3
    cache_ttl: int = 600  # seconds

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "registration_timeout": self.registration_timeout,
            "lookup_timeout": self.lookup_timeout,
            "storage_timeout": self.storage_timeout,
            "retry_count": self.retry_count,
            "cache_ttl": self.cache_ttl,
        }
