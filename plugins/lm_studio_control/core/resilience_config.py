"""Resilience configuration for lm_studio_control plugin."""

from dataclasses import dataclass


@dataclass
class ResilienceConfig:
    """Resilience configuration for lm_studio_control."""

    local_agent_request_timeout: int = 30  # seconds
    stream_check_timeout: int = 5  # seconds
    completion_timeout: int = 20  # seconds

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "local_agent_request_timeout": self.local_agent_request_timeout,
            "stream_check_timeout": self.stream_check_timeout,
            "completion_timeout": self.completion_timeout,
        }
