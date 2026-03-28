"""Resilience configuration for plugin_capability_mapper plugin."""

from dataclasses import dataclass


@dataclass
class ResilienceConfig:
    """Resilience configuration for plugin_capability_mapper."""

    mapping_timeout: int = 20  # seconds
    validation_timeout: int = 10  # seconds
    dependency_resolution_timeout: int = 15  # seconds
    retry_count: int = 3
    cache_ttl: int = 300  # seconds

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "mapping_timeout": self.mapping_timeout,
            "validation_timeout": self.validation_timeout,
            "dependency_resolution_timeout": self.dependency_resolution_timeout,
            "retry_count": self.retry_count,
            "cache_ttl": self.cache_ttl,
        }
