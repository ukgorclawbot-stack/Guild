"""Telemetry helpers for game automation foundations."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Optional


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class TelemetrySnapshot:
    actions_total: int
    actions_failed: int
    observations_total: int
    errors_total: int
    sessions_started: int
    sessions_completed: int
    last_event_at: Optional[datetime]

    def to_dict(self) -> Dict[str, Any]:
        success_rate = (
            (self.actions_total - self.actions_failed) / self.actions_total
            if self.actions_total
            else 0.0
        )
        return {
            "actions_total": self.actions_total,
            "actions_failed": self.actions_failed,
            "observations_total": self.observations_total,
            "errors_total": self.errors_total,
            "sessions_started": self.sessions_started,
            "sessions_completed": self.sessions_completed,
            "success_rate": round(success_rate, 4),
            "last_event_at": (
                self.last_event_at.isoformat() if self.last_event_at else None
            ),
        }


class GameAutomationTelemetry:
    """Tracks minimal telemetry for automation workflows."""

    def __init__(self) -> None:
        self.actions_total = 0
        self.actions_failed = 0
        self.observations_total = 0
        self.errors_total = 0
        self.sessions_started = 0
        self.sessions_completed = 0
        self.last_event_at: Optional[datetime] = None

    def _touch(self) -> None:
        self.last_event_at = _utcnow()

    def record_action(self, success: bool) -> None:
        self.actions_total += 1
        if not success:
            self.actions_failed += 1
        self._touch()

    def record_observation(self) -> None:
        self.observations_total += 1
        self._touch()

    def record_error(self) -> None:
        self.errors_total += 1
        self._touch()

    def start_session(self) -> None:
        self.sessions_started += 1
        self._touch()

    def end_session(self) -> None:
        self.sessions_completed += 1
        self._touch()

    def snapshot(self) -> TelemetrySnapshot:
        return TelemetrySnapshot(
            actions_total=self.actions_total,
            actions_failed=self.actions_failed,
            observations_total=self.observations_total,
            errors_total=self.errors_total,
            sessions_started=self.sessions_started,
            sessions_completed=self.sessions_completed,
            last_event_at=self.last_event_at,
        )
