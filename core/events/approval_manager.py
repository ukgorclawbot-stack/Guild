"""
Approval Manager - Human-in-the-loop approval system for remediation actions.

Implements:
- Approval request generation
- Approval decision tracking
- Auto-approval policies for low-risk actions
- Timeout and escalation handling
"""

import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Callable
from enum import Enum


class ApprovalStatus(Enum):
    """Status of approval request."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"
    AUTO_APPROVED = "auto_approved"


@dataclass
class ApprovalRequest:
    """Request for human approval of remediation action."""

    request_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    action_id: str = ""
    plan_id: str = ""
    action_type: str = ""
    target_service: str = ""
    target_region: str = ""
    root_cause: str = ""
    severity: str = "warning"
    parameters: Dict = field(default_factory=dict)
    estimated_duration_sec: int = 0
    status: ApprovalStatus = ApprovalStatus.PENDING
    approved_by: Optional[str] = None
    approval_reason: str = ""
    rejection_reason: str = ""
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    approved_at: Optional[str] = None
    expires_at: str = field(
        default_factory=lambda: (datetime.utcnow() + timedelta(hours=1)).isoformat()
        + "Z"
    )

    def to_dict(self) -> Dict:
        """Serialize to dict."""
        d = asdict(self)
        d["status"] = self.status.value
        return d

    @property
    def is_expired(self) -> bool:
        """Check if approval request has expired."""
        expires = datetime.fromisoformat(self.expires_at.replace("Z", "+00:00"))
        return datetime.utcnow() > expires


@dataclass
class ApprovalPolicy:
    """Policy for auto-approval decisions."""

    name: str = ""
    max_severity: str = "warning"  # Auto-approve up to this severity
    action_types: List[str] = field(default_factory=list)  # Empty = all types
    target_services: List[str] = field(default_factory=list)  # Empty = all services
    auto_approve: bool = False
    max_auto_approve_duration_sec: int = 300
    requires_manager_approval: bool = False

    def matches(
        self, action_type: str, target_service: str, severity: str, duration_sec: int
    ) -> bool:
        """Check if request matches this policy."""
        # Check severity
        severity_order = {"info": 0, "warning": 1, "critical": 2}
        if severity_order.get(severity, 99) > severity_order.get(self.max_severity, 99):
            return False

        # Check action types
        if self.action_types and action_type not in self.action_types:
            return False

        # Check target services
        if self.target_services and target_service not in self.target_services:
            return False

        # Check duration
        if duration_sec > self.max_auto_approve_duration_sec:
            return False

        return True


class ApprovalManager:
    """
    Manages approval requests for remediation actions.

    Features:
    - Auto-approval based on policies
    - Manual approval workflow
    - Timeout handling
    - Escalation on rejection
    """

    def __init__(self):
        self._requests: Dict[str, ApprovalRequest] = {}
        self._policies: List[ApprovalPolicy] = []
        self._handlers: Dict[ApprovalStatus, List[Callable]] = {
            status: [] for status in ApprovalStatus
        }

        # Initialize default policies
        self._init_default_policies()

    def _init_default_policies(self) -> None:
        """Initialize default approval policies."""
        # Auto-approve low-risk info-level actions
        self.add_policy(
            ApprovalPolicy(
                name="auto_approve_info",
                max_severity="info",
                action_types=[],
                target_services=[],
                auto_approve=True,
                max_auto_approve_duration_sec=600,
            )
        )

        # Cache flush actions auto-approve (low risk)
        self.add_policy(
            ApprovalPolicy(
                name="auto_approve_cache_flush",
                max_severity="warning",
                action_types=["cache_flush"],
                target_services=[],
                auto_approve=True,
                max_auto_approve_duration_sec=60,
            )
        )

    def add_policy(self, policy: ApprovalPolicy) -> None:
        """Add approval policy."""
        self._policies.append(policy)

    def request_approval(
        self,
        action_id: str,
        plan_id: str,
        action_type: str,
        target_service: str,
        target_region: str,
        root_cause: str,
        severity: str,
        parameters: Dict,
        estimated_duration_sec: int = 0,
        approval_timeout_sec: int = 3600,
    ) -> ApprovalRequest:
        """
        Create approval request for action.

        Returns:
            ApprovalRequest, possibly already approved if matching policy
        """
        request = ApprovalRequest(
            action_id=action_id,
            plan_id=plan_id,
            action_type=action_type,
            target_service=target_service,
            target_region=target_region,
            root_cause=root_cause,
            severity=severity,
            parameters=parameters,
            estimated_duration_sec=estimated_duration_sec,
            expires_at=(
                datetime.utcnow() + timedelta(seconds=approval_timeout_sec)
            ).isoformat()
            + "Z",
        )

        # Check auto-approval policies
        for policy in self._policies:
            if policy.auto_approve and policy.matches(
                action_type, target_service, severity, estimated_duration_sec
            ):
                request.status = ApprovalStatus.AUTO_APPROVED
                request.approved_by = "auto_policy:" + policy.name
                request.approval_reason = f"Auto-approved by policy: {policy.name}"
                request.approved_at = datetime.utcnow().isoformat() + "Z"
                break
        else:
            # No auto-approval policy matched
            request.status = ApprovalStatus.PENDING

        # Store request
        self._requests[request.request_id] = request

        # Emit event
        self._emit_event(request)

        return request

    def approve(
        self, request_id: str, approved_by: str, reason: str = ""
    ) -> Optional[ApprovalRequest]:
        """Approve a request."""
        if request_id not in self._requests:
            return None

        request = self._requests[request_id]

        if request.status not in [ApprovalStatus.PENDING]:
            return None  # Cannot approve already decided requests

        request.status = ApprovalStatus.APPROVED
        request.approved_by = approved_by
        request.approval_reason = reason
        request.approved_at = datetime.utcnow().isoformat() + "Z"

        self._emit_event(request)
        return request

    def reject(
        self, request_id: str, rejected_by: str, reason: str = ""
    ) -> Optional[ApprovalRequest]:
        """Reject a request."""
        if request_id not in self._requests:
            return None

        request = self._requests[request_id]

        if request.status not in [ApprovalStatus.PENDING]:
            return None  # Cannot reject already decided requests

        request.status = ApprovalStatus.REJECTED
        request.approved_by = rejected_by
        request.rejection_reason = reason
        request.approved_at = datetime.utcnow().isoformat() + "Z"

        self._emit_event(request)
        return request

    def check_expiry(self) -> List[ApprovalRequest]:
        """
        Check for expired requests and mark them.

        Returns:
            List of expired requests
        """
        expired = []
        for request in self._requests.values():
            if request.status == ApprovalStatus.PENDING and request.is_expired:
                request.status = ApprovalStatus.EXPIRED
                self._emit_event(request)
                expired.append(request)

        return expired

    def is_approved(self, request_id: str) -> bool:
        """Check if request is approved."""
        if request_id not in self._requests:
            return False

        request = self._requests[request_id]
        return request.status in [ApprovalStatus.APPROVED, ApprovalStatus.AUTO_APPROVED]

    def get_request(self, request_id: str) -> Optional[ApprovalRequest]:
        """Get request by ID."""
        return self._requests.get(request_id)

    def get_pending_requests(self) -> List[ApprovalRequest]:
        """Get all pending approval requests."""
        return [
            r for r in self._requests.values() if r.status == ApprovalStatus.PENDING
        ]

    def get_requests_by_action(self, action_id: str) -> List[ApprovalRequest]:
        """Get all requests for a specific action."""
        return [r for r in self._requests.values() if r.action_id == action_id]

    def get_requests_by_status(self, status: ApprovalStatus) -> List[ApprovalRequest]:
        """Get all requests with specific status."""
        return [r for r in self._requests.values() if r.status == status]

    def register_status_handler(
        self, status: ApprovalStatus, handler: Callable
    ) -> None:
        """Register handler for approval status changes."""
        if status in self._handlers:
            self._handlers[status].append(handler)

    def _emit_event(self, request: ApprovalRequest) -> None:
        """Emit event for approval status change."""
        if request.status in self._handlers:
            for handler in self._handlers[request.status]:
                handler(request)

    def get_stats(self) -> Dict:
        """Get approval manager statistics."""
        return {
            "total_requests": len(self._requests),
            "pending_requests": len(self.get_pending_requests()),
            "approved_requests": len(
                self.get_requests_by_status(ApprovalStatus.APPROVED)
            ),
            "auto_approved_requests": len(
                self.get_requests_by_status(ApprovalStatus.AUTO_APPROVED)
            ),
            "rejected_requests": len(
                self.get_requests_by_status(ApprovalStatus.REJECTED)
            ),
            "expired_requests": len(
                self.get_requests_by_status(ApprovalStatus.EXPIRED)
            ),
            "policies": len(self._policies),
            "auto_approve_rate": self._calculate_auto_approve_rate(),
        }

    def _calculate_auto_approve_rate(self) -> float:
        """Calculate percentage of auto-approved requests."""
        if len(self._requests) == 0:
            return 0.0

        auto_approved = len(self.get_requests_by_status(ApprovalStatus.AUTO_APPROVED))
        return auto_approved / len(self._requests)


# Global singleton
_approval_instance: Optional[ApprovalManager] = None


def get_approval_manager() -> ApprovalManager:
    """Get or create global ApprovalManager instance."""
    global _approval_instance
    if _approval_instance is None:
        _approval_instance = ApprovalManager()
    return _approval_instance
