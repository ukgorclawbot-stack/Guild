"""Baseline active learning services for Phase 2."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from uuid import uuid4

from .base import BaselineComponent


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class FailureCase:
    record_id: str
    payload: Dict[str, Any]
    timestamp: datetime = field(default_factory=_utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "record_id": self.record_id,
            "payload": self.payload,
            "timestamp": self.timestamp.isoformat(),
        }


class FailureMiningService(BaselineComponent):
    """Baseline service for active learning."""

    def __init__(self) -> None:
        super().__init__(name="active_learning")

    def record_failure(
        self, payload: Optional[Dict[str, Any]] = None, record_id: Optional[str] = None
    ) -> Dict[str, Any]:
        error = self._validate("record_failure")
        if error:
            return {"success": False, "error": error}
        record = FailureCase(
            record_id=record_id or f"act_{uuid4().hex[:8]}",
            payload=payload or {},
        )
        stored = self.store_record(record.to_dict())
        self.telemetry.record_event()
        return {"success": True, "record": stored}
