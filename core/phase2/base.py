"""Shared baseline helpers for Phase 2 components."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Tuple, List

from .storage import JsonlStore


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Telemetry:
    events_total: int = 0
    errors_total: int = 0
    last_event_at: Optional[datetime] = None
    custom_metrics: Dict[str, float] = field(default_factory=dict)

    def record_event(self, ok: bool = True) -> None:
        self.events_total += 1
        if not ok:
            self.errors_total += 1
        self.last_event_at = _utcnow()

    def snapshot(self) -> Dict[str, Any]:
        success_rate = (
            (self.events_total - self.errors_total) / self.events_total
            if self.events_total
            else 0.0
        )
        return {
            "events_total": self.events_total,
            "errors_total": self.errors_total,
            "success_rate": round(success_rate, 4),
            "last_event_at": (
                self.last_event_at.isoformat() if self.last_event_at else None
            ),
            "custom_metrics": dict(self.custom_metrics),
        }


@dataclass
class SafetyPolicy:
    allowed_actions: Optional[Iterable[str]] = None
    blocked_actions: Optional[Iterable[str]] = None

    def validate(self, action: str) -> Tuple[bool, str]:
        action_key = (action or "").strip().lower()
        if not action_key:
            return False, "Action is required"
        if self.allowed_actions is not None:
            allowed_set = {item.lower() for item in self.allowed_actions}
            if action_key not in allowed_set:
                return False, f"Action '{action_key}' not allowed"
        if self.blocked_actions is not None:
            blocked_set = {item.lower() for item in self.blocked_actions}
            if action_key in blocked_set:
                return False, f"Action '{action_key}' blocked"
        return True, "ok"


class BaselineComponent:
    """Base class for Phase 2 baseline implementations."""

    def __init__(
        self,
        name: str,
        safety: Optional[SafetyPolicy] = None,
        storage_dir: Optional[Path] = None,
        max_cache: int = 500,
    ) -> None:
        self.name = name
        self.safety = safety or SafetyPolicy()
        self.telemetry = Telemetry()
        self.optimizations: Dict[str, Any] = {}
        base_dir = storage_dir or Path("artifacts/phase2")
        self.store = JsonlStore(base_dir / f"{name}.jsonl")
        self._cache: List[Dict[str, Any]] = []
        self._max_cache = max(1, max_cache)

    def _validate(self, action: str) -> Optional[str]:
        allowed, reason = self.safety.validate(action)
        if not allowed:
            self.telemetry.record_event(ok=False)
            return reason
        return None

    def optimize(self, **kwargs: Any) -> Dict[str, Any]:
        self.optimizations.update(kwargs)
        return dict(self.optimizations)

    def health_check(self) -> Dict[str, Any]:
        return {
            "component": self.name,
            "ok": True,
            "telemetry": self.telemetry.snapshot(),
            "optimizations": dict(self.optimizations),
        }

    def store_record(self, record: Dict[str, Any]) -> Dict[str, Any]:
        stored = self.store.append(record)
        self._cache.append(stored)
        if len(self._cache) > self._max_cache:
            self._cache = self._cache[-self._max_cache :]
        return stored

    def list_records(self, limit: int = 1000) -> List[Dict[str, Any]]:
        if self._cache:
            return self._cache[-limit:]
        return self.store.read_recent(limit=limit)

    def latest(self) -> Optional[Dict[str, Any]]:
        if self._cache:
            return self._cache[-1]
        return self.store.latest()
