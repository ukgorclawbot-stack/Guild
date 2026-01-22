"""Human oversight coordination for safety-critical decisions."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Deque, Dict, List, Optional

from ..core.base import BaseComponent


@dataclass
class OversightRequest:
    """Represents a human oversight request."""

    request_id: str
    created_at: datetime
    context: Dict[str, Any]
    severity: str
    status: str = "pending"
    decision: Optional[str] = None


class HumanOversightCoordinator(BaseComponent):
    """Coordinates human oversight for safety decisions."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("human_oversight_coordinator", config)
        self.queue_limit = self.config.get("queue_limit", 100)
        self.auto_approve_threshold = self.config.get("auto_approve_threshold", 0.9)
        self._requests: Deque[OversightRequest] = deque(maxlen=self.queue_limit)

    def initialize(self) -> None:
        """Initialize oversight coordinator."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for HumanOversightCoordinator")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate configuration."""
        if self.queue_limit < 1:
            self.logger.error("queue_limit must be >= 1")
            return False
        if not (0.0 <= self.auto_approve_threshold <= 1.0):
            self.logger.error("auto_approve_threshold must be between 0 and 1")
            return False
        return True

    async def request_human_intervention(
        self, safety_analysis: Dict[str, Any], oversight_assessment: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Request human intervention for a safety decision."""
        safety_score = float(oversight_assessment.get("safety_score", 0.0))
        severity = oversight_assessment.get("severity", "medium")
        request_id = (
            f"oversight_{len(self._requests) + 1}_{int(datetime.now().timestamp())}"
        )
        request = OversightRequest(
            request_id=request_id,
            created_at=datetime.now(),
            context={
                "safety_analysis": safety_analysis,
                "assessment": oversight_assessment,
            },
            severity=severity,
        )

        if safety_score >= self.auto_approve_threshold:
            request.status = "auto_approved"
            request.decision = "proceed"
        else:
            self._requests.append(request)

        return {
            "request_id": request.request_id,
            "status": request.status,
            "decision": request.decision,
        }

    async def emergency_notification(
        self, emergency_context: Dict[str, Any], emergency_id: str
    ) -> Dict[str, Any]:
        """Notify human oversight of an emergency."""
        request_id = f"emergency_{emergency_id}"
        request = OversightRequest(
            request_id=request_id,
            created_at=datetime.now(),
            context=emergency_context,
            severity="critical",
            status="notified",
        )
        self._requests.append(request)
        return {
            "request_id": request.request_id,
            "status": request.status,
        }

    def resolve_request(self, request_id: str, decision: str) -> bool:
        """Resolve an oversight request."""
        for request in self._requests:
            if request.request_id == request_id:
                request.status = "resolved"
                request.decision = decision
                return True
        return False

    async def get_oversight_status(self) -> Dict[str, Any]:
        """Return oversight status."""
        pending = sum(1 for req in self._requests if req.status == "pending")
        return {
            "pending_requests": pending,
            "total_requests": len(self._requests),
            "auto_approve_threshold": self.auto_approve_threshold,
        }
