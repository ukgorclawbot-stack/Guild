"""Resilience configuration for observability plugin."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class ResilienceConfig:
    """Resilience configuration for observability."""

    operation_timeout: int = 15  # seconds
    retry_count: int = 3
    metrics_interval: int = 60  # seconds
    trace_sample_rate: float = 0.1
    log_buffer_size: int = 10000
    max_span_events: int = 128
    export_batch_size: int = 512
    retention_days: int = 7

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "operation_timeout": self.operation_timeout,
            "retry_count": self.retry_count,
            "metrics_interval": self.metrics_interval,
            "trace_sample_rate": self.trace_sample_rate,
            "log_buffer_size": self.log_buffer_size,
            "max_span_events": self.max_span_events,
            "export_batch_size": self.export_batch_size,
            "retention_days": self.retention_days,
        }

    def validate(self) -> bool:
        """Validate configuration values."""
        if self.operation_timeout <= 0:
            return False
        if self.retry_count < 0:
            return False
        if not 0.0 <= self.trace_sample_rate <= 1.0:
            return False
        if self.log_buffer_size <= 0:
            return False
        return True
