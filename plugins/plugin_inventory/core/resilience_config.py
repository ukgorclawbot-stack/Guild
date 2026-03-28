"""Resilience configuration for plugin_inventory plugin."""

from dataclasses import dataclass


@dataclass
class ResilienceConfig:
    """Resilience configuration for plugin_inventory."""

    inventory_load_timeout: int = 30  # seconds
    plugin_lookup_timeout: int = 5  # seconds
    sync_timeout: int = 60  # seconds
    retry_count: int = 3
    cache_ttl: int = 300  # seconds

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "inventory_load_timeout": self.inventory_load_timeout,
            "plugin_lookup_timeout": self.plugin_lookup_timeout,
            "sync_timeout": self.sync_timeout,
            "retry_count": self.retry_count,
            "cache_ttl": self.cache_ttl,
        }
