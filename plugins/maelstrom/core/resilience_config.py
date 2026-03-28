"""Resilience configuration for maelstrom plugin."""

from dataclasses import dataclass


@dataclass
class ResilienceConfig:
    """Resilience configuration for maelstrom."""

    snapshot_fetch_timeout: int = 10  # seconds
    config_get_timeout: int = 5  # seconds
    config_set_timeout: int = 10  # seconds

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "snapshot_fetch_timeout": self.snapshot_fetch_timeout,
            "config_get_timeout": self.config_get_timeout,
            "config_set_timeout": self.config_set_timeout,
        }
