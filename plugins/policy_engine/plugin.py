"""
Policy Engine - wraps approval manager and phase2 policy/constraints.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class PolicyState:
    initialized: bool = False


class PolicyEnginePlugin:
    id = "policy_engine"
    version = "0.1.0"
    capabilities = [
        "policy.evaluate",
        "policy.constraint.register",
        "policy.approval.request",
        "policy.approval.resolve",
        "policy.health",
    ]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub
        self.state = PolicyState()

    def commands(self) -> Dict[str, Any]:
        return {
            "policy.evaluate": self.evaluate,
            "policy.constraint.register": self.register_constraint,
            "policy.approval.request": self.request_approval,
            "policy.approval.resolve": self.resolve_approval,
            "policy.health": self.health,
        }

    def health(self) -> Dict[str, Any]:
        return {"ok": True, "plugin": self.id, "initialized": self.state.initialized}

    def evaluate(self, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        evaluator = self._get_policy_evaluator()
        if evaluator is None:
            return {"ok": False, "error": "policy evaluator unavailable"}
        result = evaluator.record_report(payload or {})
        self.state.initialized = True
        return {"ok": True, "result": result}

    def register_constraint(
        self, payload: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        engine = self._get_constraint_engine()
        if engine is None:
            return {"ok": False, "error": "constraint engine unavailable"}
        result = engine.register_rule(payload or {})
        self.state.initialized = True
        return {"ok": True, "result": result}

    async def request_approval(
        self,
        task_id: str,
        gate: str,
        requested_by: str = "policy_engine",
        targets: Optional[list[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        manager = self._get_approval_manager()
        if manager is None:
            return {"ok": False, "error": "approval manager unavailable"}
        if not task_id or not gate:
            return {"ok": False, "error": "task_id and gate are required"}
        approval = await manager.request(
            task_id=task_id,
            gate=gate,
            requested_by=requested_by,
            targets=targets or [],
            metadata=metadata or {},
        )
        self.state.initialized = True
        return {"ok": True, "approval": approval.to_dict()}

    async def resolve_approval(
        self,
        approval_id: str,
        decision: str,
        decided_by: str,
        note: Optional[str] = None,
    ) -> Dict[str, Any]:
        manager = self._get_approval_manager()
        if manager is None:
            return {"ok": False, "error": "approval manager unavailable"}
        if decision not in {"approved", "rejected"}:
            return {"ok": False, "error": "decision must be approved or rejected"}
        if decision == "approved":
            approval = await manager.approve(approval_id, decided_by, note)
        else:
            approval = await manager.reject(approval_id, decided_by, note)
        if not approval:
            return {"ok": False, "error": "approval not found"}
        self.state.initialized = True
        return {"ok": True, "approval": approval.to_dict()}

    def _get_policy_evaluator(self):
        if not self.hub:
            return None
        try:
            from core.phase2.registry import Phase2Registry

            registry = Phase2Registry()
            return registry.policy_evaluator
        except Exception:
            return None

    def _get_constraint_engine(self):
        if not self.hub:
            return None
        try:
            from core.phase2.registry import Phase2Registry

            registry = Phase2Registry()
            return registry.safety_constraints
        except Exception:
            return None

    def _get_approval_manager(self):
        if not self.hub:
            return None
        return getattr(self.hub, "approvals", None)


def register(hub: Optional[Any] = None) -> PolicyEnginePlugin:
    return PolicyEnginePlugin(hub)

