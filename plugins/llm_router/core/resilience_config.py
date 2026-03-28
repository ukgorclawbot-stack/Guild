"""Resilience configuration for llm_router plugin."""

from dataclasses import dataclass


@dataclass
class ResilienceConfig:
    """Resilience configuration for llm_router."""

    provider_call_timeout: int = 10  # seconds
    message_validation_timeout: int = 5  # seconds
    routing_timeout: int = 15  # seconds

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "provider_call_timeout": self.provider_call_timeout,
            "message_validation_timeout": self.message_validation_timeout,
            "routing_timeout": self.routing_timeout,
        }
