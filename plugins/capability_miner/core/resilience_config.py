"""Resilience configuration for capability_miner plugin."""

from dataclasses import dataclass


@dataclass
class ResilienceConfig:
    """Resilience configuration for capability_miner."""

    extraction_timeout: int = 30  # seconds
    parsing_timeout: int = 10  # seconds
    max_mining_depth: int = 5
    retry_count: int = 3
    cache_ttl: int = 300  # seconds

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "extraction_timeout": self.extraction_timeout,
            "parsing_timeout": self.parsing_timeout,
            "max_mining_depth": self.max_mining_depth,
            "retry_count": self.retry_count,
            "cache_ttl": self.cache_ttl,
        }
