"""Tracking for recursive improvements and lineage."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..core.base import BaseComponent


@dataclass
class ImprovementRecord:
    """Record for a recursive improvement."""

    improvement_id: str
    created_at: datetime
    status: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    lineage: List[str] = field(default_factory=list)


class RecursiveImprovementTracker(BaseComponent):
    """Tracks recursive improvement lineage and status."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("recursive_improvement_tracker", config)
        self.max_records = self.config.get("max_records", 500)
        self._records: Dict[str, ImprovementRecord] = {}

    def initialize(self) -> None:
        """Initialize tracker."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for RecursiveImprovementTracker")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate tracker configuration."""
        if self.max_records < 1:
            self.logger.error("max_records must be >= 1")
            return False
        return True

    def record_improvement(
        self, improvement_id: str, metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Record a new improvement."""
        metadata = metadata or {}
        lineage = metadata.get("lineage", [])
        record = ImprovementRecord(
            improvement_id=improvement_id,
            created_at=datetime.now(),
            status=metadata.get("status", "recorded"),
            metadata=metadata,
            lineage=list(lineage),
        )
        self._records[improvement_id] = record
        self._enforce_limit()

    def update_status(
        self, improvement_id: str, status: str, details: Optional[Dict[str, Any]] = None
    ) -> None:
        """Update status for an improvement."""
        record = self._records.get(improvement_id)
        if not record:
            self.record_improvement(
                improvement_id, {"status": status, "details": details or {}}
            )
            return
        record.status = status
        if details:
            record.metadata.update(details)

    def get_record(self, improvement_id: str) -> Optional[ImprovementRecord]:
        """Retrieve an improvement record."""
        return self._records.get(improvement_id)

    def get_lineage(self, improvement_id: str) -> List[str]:
        """Return lineage for an improvement."""
        record = self._records.get(improvement_id)
        return list(record.lineage) if record else []

    def get_statistics(self) -> Dict[str, Any]:
        """Return tracker statistics."""
        statuses: Dict[str, int] = {}
        for record in self._records.values():
            statuses[record.status] = statuses.get(record.status, 0) + 1
        return {
            "total_records": len(self._records),
            "status_distribution": statuses,
        }

    def _enforce_limit(self) -> None:
        if len(self._records) <= self.max_records:
            return
        sorted_records = sorted(self._records.values(), key=lambda r: r.created_at)
        to_remove = sorted_records[: len(self._records) - self.max_records]
        for record in to_remove:
            self._records.pop(record.improvement_id, None)
