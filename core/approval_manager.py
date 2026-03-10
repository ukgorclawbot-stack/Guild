"""Approval manager for task execution gates."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from loguru import logger
from core.manager_health_protocol import (
    LifecycleStateMixin,
    LifecycleState,
    StatusPayloadBuilder,
    HealthStatus,
    HealthCheckResult,
)
from core.protocol_manager import ManagerProtocol


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class ApprovalRequest:
    approval_id: str
    task_id: str
    gate: str
    status: str = "pending"  # pending, approved, rejected
    requested_by: str = "guild"
    targets: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=_iso_now)
    updated_at: str = field(default_factory=_iso_now)
    decided_by: Optional[str] = None
    decision_note: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "approval_id": self.approval_id,
            "task_id": self.task_id,
            "gate": self.gate,
            "status": self.status,
            "requested_by": self.requested_by,
            "targets": list(self.targets),
            "metadata": self.metadata,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "decided_by": self.decided_by,
            "decision_note": self.decision_note,
        }


class ApprovalManager(ManagerProtocol, LifecycleStateMixin):
    """Track and resolve approval gates for tasks."""

    def __init__(self, hub: Any, store_path: str = "artifacts/approvals.json") -> None:
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.hub = hub
        self.store_path = Path(store_path)
        self._approvals: Dict[str, ApprovalRequest] = {}
        self._by_task_gate: Dict[str, str] = {}
        self._load()
        self._transition_state(LifecycleState.RUNNING)

    def get_status(self) -> Dict[str, Any]:
        """Return standardized status payload plus legacy fields."""
        store_exists = self.store_path.exists()
        pending_count = len([a for a in self._approvals.values() if a.status == "pending"])
        total_count = len(self._approvals)

        if total_count == 0 and not store_exists:
            health_status = HealthStatus.DEGRADED
        elif pending_count > 100:
            health_status = HealthStatus.DEGRADED
        else:
            health_status = HealthStatus.HEALTHY

        payload = (
            StatusPayloadBuilder("ApprovalManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_metric("total_approvals", total_count)
            .with_metric("pending_approvals", pending_count)
            .with_metric("store_exists", store_exists)
            .build()
        )

        payload.update(
            {
                "type": "ApprovalManager",
                "version": "2.0",
                "store_path": str(self.store_path),
                "total_approvals": total_count,
                "pending_approvals": pending_count,
            }
        )
        return payload

    def health_check(self) -> HealthCheckResult:
        """Return standardized health check for ApprovalManager."""
        store_parent_exists = self.store_path.parent.exists()
        total_count = len(self._approvals)
        pending_count = len([a for a in self._approvals.values() if a.status == "pending"])

        if not store_parent_exists:
            status = HealthStatus.UNHEALTHY
            is_healthy = False
        elif pending_count > 100:
            status = HealthStatus.DEGRADED
            is_healthy = False
        else:
            status = HealthStatus.HEALTHY
            is_healthy = True

        return (
            HealthCheckResult(
                status=status,
                is_healthy=is_healthy,
                message=f"approvals={total_count}, pending={pending_count}, store_parent={store_parent_exists}",
            )
            .add_check("store_parent_exists", store_parent_exists)
            .add_check("pending_backlog_acceptable", pending_count <= 100)
            .add_check("approvals_loaded", total_count >= 0)
        )

    def _load(self) -> None:
        if not self.store_path.exists():
            return
        try:
            data = json.loads(self.store_path.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning(f"Approval store load failed: {exc}")
            return
        for raw in data.get("approvals", []):
            try:
                approval = ApprovalRequest(
                    approval_id=raw["approval_id"],
                    task_id=raw["task_id"],
                    gate=raw["gate"],
                    status=raw.get("status", "pending"),
                    requested_by=raw.get("requested_by", "guild"),
                    targets=raw.get("targets", []) or [],
                    metadata=raw.get("metadata", {}) or {},
                    created_at=raw.get("created_at", _iso_now()),
                    updated_at=raw.get("updated_at", _iso_now()),
                    decided_by=raw.get("decided_by"),
                    decision_note=raw.get("decision_note"),
                )
                self._approvals[approval.approval_id] = approval
                self._by_task_gate[f"{approval.task_id}:{approval.gate}"] = (
                    approval.approval_id
                )
            except Exception as exc:
                logger.warning(f"Approval record skipped: {exc}")

    def _save(self) -> None:
        try:
            self.store_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "approvals": [
                    approval.to_dict() for approval in self._approvals.values()
                ],
                "updated_at": _iso_now(),
            }
            self.store_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except Exception as exc:
            logger.warning(f"Approval store save failed: {exc}")

    async def request(
        self,
        task_id: str,
        gate: str,
        requested_by: str = "guild",
        targets: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ApprovalRequest:
        existing = self.get_for_task(task_id, gate)
        if existing:
            return existing

        approval_id = f"appr_{len(self._approvals) + 1:04d}"
        approval = ApprovalRequest(
            approval_id=approval_id,
            task_id=task_id,
            gate=gate,
            requested_by=requested_by,
            targets=targets or [],
            metadata=metadata or {},
        )
        self._approvals[approval_id] = approval
        self._by_task_gate[f"{task_id}:{gate}"] = approval_id
        self._save()

        await self._notify_targets(approval)
        await self._emit_event("approval.requested", approval)
        return approval

    async def approve(
        self, approval_id: str, decided_by: str, note: Optional[str] = None
    ) -> Optional[ApprovalRequest]:
        approval = self._approvals.get(approval_id)
        if not approval:
            return None
        approval.status = "approved"
        approval.decided_by = decided_by
        approval.decision_note = note
        approval.updated_at = _iso_now()
        self._save()
        await self._emit_event("approval.approved", approval)
        return approval

    async def reject(
        self, approval_id: str, decided_by: str, note: Optional[str] = None
    ) -> Optional[ApprovalRequest]:
        approval = self._approvals.get(approval_id)
        if not approval:
            return None
        approval.status = "rejected"
        approval.decided_by = decided_by
        approval.decision_note = note
        approval.updated_at = _iso_now()
        self._save()
        await self._emit_event("approval.rejected", approval)
        return approval

    def get(self, approval_id: str) -> Optional[ApprovalRequest]:
        return self._approvals.get(approval_id)

    def get_for_task(self, task_id: str, gate: str) -> Optional[ApprovalRequest]:
        approval_id = self._by_task_gate.get(f"{task_id}:{gate}")
        if not approval_id:
            return None
        return self._approvals.get(approval_id)

    def list(self, status: Optional[str] = None, task_id: Optional[str] = None):
        approvals = list(self._approvals.values())
        if status:
            approvals = [a for a in approvals if a.status == status]
        if task_id:
            approvals = [a for a in approvals if a.task_id == task_id]
        return approvals

    async def _notify_targets(self, approval: ApprovalRequest) -> None:
        if not approval.targets:
            return
        gateway = getattr(self.hub, "agent_gateway", None)
        if not gateway:
            return
        for target in approval.targets:
            payload = {
                "type": "approval.request",
                "approval_id": approval.approval_id,
                "task_id": approval.task_id,
                "gate": approval.gate,
                "status": approval.status,
                "metadata": approval.metadata,
            }
            try:
                await gateway.send_to_agent(target, payload, message_type="approval")
            except Exception as exc:
                logger.debug(f"Approval notify failed for {target}: {exc}")

    async def _emit_event(self, event_type: str, approval: ApprovalRequest) -> None:
        events = getattr(self.hub, "events", None)
        if not events:
            payload = approval.to_dict()
        else:
            payload = approval.to_dict()
            try:
                events.emit(event_type, payload, source_component="approvals")
            except Exception as exc:
                logger.debug(f"Approval event emit failed: {exc}")

        ws_manager = getattr(self.hub, "ws", None)
        if ws_manager:
            try:
                await ws_manager.broadcast(
                    {
                        "event_type": event_type,
                        "channel": "approvals",
                        "data": payload,
                    }
                )
            except Exception as exc:
                logger.debug(f"Approval WS broadcast failed: {exc}")
