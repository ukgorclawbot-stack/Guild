"""Baseline deployment services for Phase 2."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from uuid import uuid4

from .base import BaselineComponent
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class DeploymentSpec:
    record_id: str
    payload: Dict[str, Any]
    timestamp: datetime = field(default_factory=_utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "record_id": self.record_id,
            "payload": self.payload,
            "timestamp": self.timestamp.isoformat(),
        }


class DeploymentManager(BaselineComponent, LifecycleStateMixin):
    """Baseline service for deployment."""

    def __init__(self) -> None:
        super().__init__(name="deployment")
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, object]:
        payload = (
            StatusPayloadBuilder(service_name="DeploymentManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(HealthStatus.HEALTHY)
            .with_metric("record_count", len(self._cache))
            .with_metric("telemetry_events", self.telemetry.events_total)
            .build()
        )
        payload["component_name"] = self.name
        payload["type"] = "DeploymentManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        checks = {
            "store_ready": self.store is not None,
            "lifecycle_running": self.get_lifecycle_state() == LifecycleState.RUNNING,
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message="DeploymentManager baseline service ready",
            checks=checks,
        )

    def record_deployment(
        self, payload: Optional[Dict[str, Any]] = None, record_id: Optional[str] = None
    ) -> Dict[str, Any]:
        error = self._validate("record_deployment")
        if error:
            return {"success": False, "error": error}
        record = DeploymentSpec(
            record_id=record_id or f"dep_{uuid4().hex[:8]}",
            payload=payload or {},
        )
        stored = self.store_record(record.to_dict())
        self.telemetry.record_event()
        return {"success": True, "record": stored}
