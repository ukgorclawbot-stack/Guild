"""Resilience configuration for vector_store plugin."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class ResilienceConfig:
    """Resilience configuration for vector_store."""

    operation_timeout: int = 30  # seconds
    retry_count: int = 3
    connection_timeout: int = 10
    max_results: int = 100
    default_dimension: int = 1536
    similarity_threshold: float = 0.7
    batch_insert_size: int = 100
    cache_ttl: int = 3600  # seconds

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "operation_timeout": self.operation_timeout,
            "retry_count": self.retry_count,
            "connection_timeout": self.connection_timeout,
            "max_results": self.max_results,
            "default_dimension": self.default_dimension,
            "similarity_threshold": self.similarity_threshold,
            "batch_insert_size": self.batch_insert_size,
            "cache_ttl": self.cache_ttl,
        }

    def validate(self) -> bool:
        """Validate configuration values."""
        if self.operation_timeout <= 0:
            return False
        if self.retry_count < 0:
            return False
        if self.default_dimension <= 0:
            return False
        if not 0.0 <= self.similarity_threshold <= 1.0:
            return False
        return True
