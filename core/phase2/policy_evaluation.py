"""Baseline policy evaluation services for Phase 2."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from uuid import uuid4

from .base import BaselineComponent


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class EvaluationReport:
    record_id: str
    payload: Dict[str, Any]
    timestamp: datetime = field(default_factory=_utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "record_id": self.record_id,
            "payload": self.payload,
            "timestamp": self.timestamp.isoformat(),
        }


class OfflineEvaluator(BaselineComponent):
    """Baseline service for policy evaluation."""

    def __init__(self) -> None:
        super().__init__(name="policy_evaluation")

    def record_report(
        self, payload: Optional[Dict[str, Any]] = None, record_id: Optional[str] = None
    ) -> Dict[str, Any]:
        error = self._validate("record_report")
        if error:
            return {"success": False, "error": error}
        record = EvaluationReport(
            record_id=record_id or f"pol_{uuid4().hex[:8]}",
            payload=payload or {},
        )
        stored = self.store_record(record.to_dict())
        self.telemetry.record_event()
        return {"success": True, "record": stored}
