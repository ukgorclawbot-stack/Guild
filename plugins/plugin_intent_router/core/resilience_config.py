"""Resilience configuration for plugin_intent_router plugin."""

from dataclasses import dataclass


@dataclass
class ResilienceConfig:
    """Resilience configuration for plugin_intent_router."""

    routing_timeout: int = 10  # seconds
    classification_timeout: int = 5  # seconds
    plugin_availability_check_timeout: int = 3  # seconds
    retry_count: int = 3
    cache_ttl: int = 60  # seconds

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "routing_timeout": self.routing_timeout,
            "classification_timeout": self.classification_timeout,
            "plugin_availability_check_timeout": self.plugin_availability_check_timeout,
            "retry_count": self.retry_count,
            "cache_ttl": self.cache_ttl,
        }
