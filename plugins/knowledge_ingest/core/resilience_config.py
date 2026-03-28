"""Resilience configuration for knowledge_ingest plugin."""

from dataclasses import dataclass, field
from typing import List


@dataclass
class ResilienceConfig:
    """Resilience configuration for knowledge_ingest."""

    operation_timeout: int = 60  # seconds
    retry_count: int = 3
    max_document_size_mb: int = 50
    chunk_size: int = 1000
    overlap_size: int = 200
    supported_formats: List[str] = field(
        default_factory=lambda: ["txt", "pdf", "md", "json", "html", "csv"]
    )
    batch_size: int = 10
    parallel_workers: int = 4

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "operation_timeout": self.operation_timeout,
            "retry_count": self.retry_count,
            "max_document_size_mb": self.max_document_size_mb,
            "chunk_size": self.chunk_size,
            "overlap_size": self.overlap_size,
            "supported_formats": self.supported_formats,
            "batch_size": self.batch_size,
            "parallel_workers": self.parallel_workers,
        }

    def validate(self) -> bool:
        """Validate configuration values."""
        if self.operation_timeout <= 0:
            return False
        if self.retry_count < 0:
            return False
        if self.chunk_size <= 0 or self.overlap_size < 0:
            return False
        if self.overlap_size >= self.chunk_size:
            return False
        return True
