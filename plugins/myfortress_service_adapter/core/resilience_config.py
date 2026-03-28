"""Resilience configuration for myfortress_service_adapter plugin."""

from dataclasses import dataclass


@dataclass
class ResilienceConfig:
    """Resilience configuration for myfortress_service_adapter."""

    http_request_timeout: int = 10  # seconds
    health_check_timeout: int = 5  # seconds
    info_timeout: int = 5  # seconds

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "http_request_timeout": self.http_request_timeout,
            "health_check_timeout": self.health_check_timeout,
            "info_timeout": self.info_timeout,
        }
