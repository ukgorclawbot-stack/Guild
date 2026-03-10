"""Compatibility window enforcement for protocol upgrades."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


DEFAULT_WINDOW_DAYS = int(os.getenv("AAS_COMPAT_WINDOW_DAYS", "30"))

# Map of new protocol -> legacy protocols that must remain enabled for the window.
UPGRADE_COMPATIBILITY: Dict[str, List[str]] = {
    "direct": ["http"],
    "grpc": ["http"],
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _parse_time(value: str) -> datetime:
    try:
        cleaned = value.strip()
        if cleaned.endswith("Z"):
            cleaned = cleaned[:-1] + "+00:00"
        parsed = datetime.fromisoformat(cleaned)
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=timezone.utc)
        return parsed
    except Exception:
        return _utcnow()


@dataclass
class CompatibilityWindow:
    protocol: str
    upgraded_at: str
    grace_until: str
    upgraded_by: Optional[str] = None


class CompatibilityWindowManager(LifecycleStateMixin):
    """Track and enforce compatibility windows for protocol upgrades."""

    def __init__(
        self,
        path: str = "artifacts/optimization/compatibility.json",
        window_days: int = DEFAULT_WINDOW_DAYS,
    ) -> None:
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.path = Path(path)
        self.window_days = window_days
        self._state: Dict[str, CompatibilityWindow] = {}
        self._load()
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, object]:
        payload = (
            StatusPayloadBuilder(service_name="CompatibilityWindowManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(HealthStatus.HEALTHY)
            .with_metric("tracked_protocols", len(self._state))
            .with_metric("window_days", self.window_days)
            .with_metric("state_path", str(self.path))
            .build()
        )
        payload["type"] = "CompatibilityWindowManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        checks = {
            "state_registry_accessible": isinstance(self._state, dict),
            "window_days_valid": self.window_days >= 0,
            "path_configured": isinstance(self.path, Path),
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message=f"CompatibilityWindowManager tracking {len(self._state)} protocol(s)",
            checks=checks,
        )

    def record_upgrade(self, protocol: str) -> None:
        legacy_protocols = UPGRADE_COMPATIBILITY.get(protocol, [])
        if not legacy_protocols:
            return
        now = _utcnow()
        grace_until = now + timedelta(days=self.window_days)

        for legacy in legacy_protocols:
            existing = self._state.get(legacy)
            if existing:
                existing_until = _parse_time(existing.grace_until)
                if existing_until >= grace_until:
                    continue
            self._state[legacy] = CompatibilityWindow(
                protocol=legacy,
                upgraded_at=now.isoformat(),
                grace_until=grace_until.isoformat(),
                upgraded_by=protocol,
            )
        self._save()

    def can_disable(self, protocol: str) -> Tuple[bool, Optional[str]]:
        entry = self._state.get(protocol)
        if not entry:
            return True, None
        now = _utcnow()
        grace_until = _parse_time(entry.grace_until)
        if now < grace_until:
            return False, entry.grace_until
        return True, None

    def remaining_days(self, protocol: str) -> Optional[int]:
        entry = self._state.get(protocol)
        if not entry:
            return None
        grace_until = _parse_time(entry.grace_until)
        delta = grace_until - _utcnow()
        return max(0, delta.days)

    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            for entry in data if isinstance(data, list) else []:
                if not isinstance(entry, dict):
                    continue
                protocol = str(entry.get("protocol", ""))
                if not protocol:
                    continue
                self._state[protocol] = CompatibilityWindow(
                    protocol=protocol,
                    upgraded_at=str(entry.get("upgraded_at", _utcnow().isoformat())),
                    grace_until=str(entry.get("grace_until", _utcnow().isoformat())),
                    upgraded_by=entry.get("upgraded_by"),
                )
        except Exception:
            self._state = {}

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            payload = [
                {
                    "protocol": entry.protocol,
                    "upgraded_at": entry.upgraded_at,
                    "grace_until": entry.grace_until,
                    "upgraded_by": entry.upgraded_by,
                }
                for entry in self._state.values()
            ]
            self.path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except Exception:
            return
