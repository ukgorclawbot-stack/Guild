"""Human oversight interface for recursive optimization."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable, Deque, Dict, List, Optional

from ..core.base import BaseComponent


@dataclass
class OversightRequest:
    """Represents a human oversight request."""

    request_id: str
    context: Dict[str, Any]
    severity: str
    created_at: datetime
    status: str = "pending"
    decision: Optional[str] = None
    reviewer: Optional[str] = None


class HumanOversightInterface(BaseComponent):
    """Queues and tracks human oversight decisions."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("human_oversight", config)
        self.queue_limit = self.config.get("queue_limit", 100)
        self.auto_approve_threshold = self.config.get("auto_approve_threshold", 0.9)
        self._requests: Deque[OversightRequest] = deque(maxlen=self.queue_limit)
        self._callbacks: List[Callable[[OversightRequest], None]] = []

    def initialize(self) -> None:
        """Initialize oversight interface."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for HumanOversightInterface")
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

    def request_review(
        self,
        context: Dict[str, Any],
        severity: str = "medium",
        safety_score: Optional[float] = None,
    ) -> OversightRequest:
        """Create a new human oversight request."""
        request_id = (
            f"oversight_{len(self._requests) + 1}_{int(datetime.now().timestamp())}"
        )
        request = OversightRequest(
            request_id=request_id,
            context=context,
            severity=severity,
            created_at=datetime.now(),
        )

        if safety_score is not None and safety_score >= self.auto_approve_threshold:
            request.status = "auto_approved"
            request.decision = "proceed"
        else:
            self._requests.append(request)
            for callback in self._callbacks:
                try:
                    callback(request)
                except Exception as exc:
                    self.logger.error(f"Oversight callback failed: {exc}")

        return request

    def resolve_request(
        self, request_id: str, decision: str, reviewer: Optional[str] = None
    ) -> bool:
        """Resolve a pending oversight request."""
        for request in self._requests:
            if request.request_id == request_id:
                request.status = "resolved"
                request.decision = decision
                request.reviewer = reviewer
                return True
        return False

    def get_pending_requests(self) -> List[OversightRequest]:
        """Return pending oversight requests."""
        return [request for request in self._requests if request.status == "pending"]

    def register_callback(self, callback: Callable[[OversightRequest], None]) -> None:
        """Register callback for new oversight requests."""
        self._callbacks.append(callback)

    def get_status(self) -> Dict[str, Any]:
        """Return oversight interface status."""
        pending = len(self.get_pending_requests())
        return {
            "pending_requests": pending,
            "total_requests": len(self._requests),
            "queue_limit": self.queue_limit,
        }
