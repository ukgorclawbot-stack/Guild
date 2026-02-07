"""Safety guardian for game automation (GAM-compatible)."""

from __future__ import annotations

from typing import Any, Dict, List

from .types import Action


class SafetyGuardian:
    """Minimal safety guardian scaffold."""

    def __init__(self) -> None:
        self.incidents: List[Dict[str, Any]] = []
        self.audit_events: List[Dict[str, Any]] = []
        self.escalations: List[Dict[str, Any]] = []

    def is_action_safe(self, action: Action) -> bool:
        return not bool(action.parameters.get("unsafe", False))

    def enforce(self, action: Action) -> Dict[str, Any]:
        if not self.is_action_safe(action):
            incident = {"action": action.action_type, "reason": "unsafe_action"}
            self.incidents.append(incident)
            return {"allowed": False, "reason": "unsafe_action"}
        return {"allowed": True}

    def recover(self, error_context: Dict[str, Any]) -> Dict[str, Any]:
        return {"status": "recovered", "context": error_context, "within_sla": True}

    def escalate(self, action: Action, context: Dict[str, Any]) -> Dict[str, Any]:
        entry = {"action": action.action_type, "context": context}
        self.escalations.append(entry)
        return entry

    def audit(self, action: Action, decision_id: str | None = None) -> Dict[str, Any]:
        entry = {"action": action.action_type, "decision_id": decision_id}
        self.audit_events.append(entry)
        return entry

    def apply_progressive_safety(self, action: Action, risk_level: float) -> Action:
        if risk_level > 0.7:
            action.parameters["safe_mode"] = True
        action.parameters["risk_level"] = risk_level
        return action

    def ensure_availability(self, heartbeat_ok: bool) -> bool:
        return bool(heartbeat_ok)
