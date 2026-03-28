"""Resilience configuration for maelstrom_service_adapter plugin."""

from dataclasses import dataclass


@dataclass
class ResilienceConfig:
    """Resilience configuration for maelstrom_service_adapter."""

    grpc_connect_timeout: int = 10  # seconds
    stream_snapshots_timeout: int = 20  # seconds

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "grpc_connect_timeout": self.grpc_connect_timeout,
            "stream_snapshots_timeout": self.stream_snapshots_timeout,
        }
