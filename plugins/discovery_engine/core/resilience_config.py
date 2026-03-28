"""Resilience configuration for discovery_engine plugin."""

from dataclasses import dataclass


@dataclass
class ResilienceConfig:
    """Resilience configuration for discovery_engine."""

    discovery_timeout: int = 60  # seconds
    service_scan_timeout: int = 10  # seconds
    endpoint_check_timeout: int = 5  # seconds
    retry_count: int = 3
    cache_ttl: int = 120  # seconds

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "discovery_timeout": self.discovery_timeout,
            "service_scan_timeout": self.service_scan_timeout,
            "endpoint_check_timeout": self.endpoint_check_timeout,
            "retry_count": self.retry_count,
            "cache_ttl": self.cache_ttl,
        }
