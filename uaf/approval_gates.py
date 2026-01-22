"""
Phase 5.5: Approval Gates (Human-in-Loop)
Workflow approval and human decision gates
"""

import logging
from typing import Any, Dict, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import threading

logger = logging.getLogger(__name__)


class ApprovalStatus(Enum):
    """Status of approval request"""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class ApprovalPriority(Enum):
    """Priority levels for approval"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class ApprovalRequest:
    """Request for human approval"""
    request_id: str
    workflow_id: str
    task_id: str
    title: str
    description: str
    required_approvers: List[str]
    created_at: datetime
    created_by: str
    priority: ApprovalPriority
    context: Dict[str, Any] = field(default_factory=dict)
    status: ApprovalStatus = ApprovalStatus.PENDING
    approvals: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    expiration_seconds: int = 3600
    
    def is_approved(self) -> bool:
        """Check if all required approvers have approved"""
        approvals_received = len(self.approvals)
        required_count = len(self.required_approvers)
        
        # Check if all required approvers approved
        for approver in self.required_approvers:
            if approver not in self.approvals:
                return False
            if self.approvals[approver].get("status") != ApprovalStatus.APPROVED.value:
                return False
        
        return True
    
    def is_expired(self) -> bool:
        """Check if approval request has expired"""
        elapsed = (datetime.now() - self.created_at).total_seconds()
        return elapsed > self.expiration_seconds
    
    def get_status_summary(self) -> Dict[str, Any]:
        """Get approval status summary"""
        approved = sum(1 for a in self.approvals.values() 
                      if a.get("status") == ApprovalStatus.APPROVED.value)
        rejected = sum(1 for a in self.approvals.values() 
                      if a.get("status") == ApprovalStatus.REJECTED.value)
        pending = len(self.required_approvers) - len(self.approvals)
        
        return {
            "request_id": self.request_id,
            "status": self.status.value,
            "approved": approved,
            "rejected": rejected,
            "pending": pending,
            "required": len(self.required_approvers),
            "is_fully_approved": self.is_approved(),
            "is_expired": self.is_expired()
        }


class ApprovalGate:
    """Approval gate for workflow execution"""
    
    def __init__(self, gate_id: str):
        self.gate_id = gate_id
        self.pending_requests: Dict[str, ApprovalRequest] = {}
        self.completed_requests: Dict[str, ApprovalRequest] = {}
        self.subscribers: List[Callable[[ApprovalRequest], None]] = []
        self._lock = threading.Lock()
    
    def create_request(
        self,
        workflow_id: str,
        task_id: str,
        title: str,
        description: str,
        required_approvers: List[str],
        created_by: str,
        priority: ApprovalPriority = ApprovalPriority.MEDIUM,
        context: Dict[str, Any] = None
    ) -> ApprovalRequest:
        """Create approval request"""
        import uuid
        request_id = f"approval_{uuid.uuid4().hex[:12]}"
        
        request = ApprovalRequest(
            request_id=request_id,
            workflow_id=workflow_id,
            task_id=task_id,
            title=title,
            description=description,
            required_approvers=required_approvers,
            created_at=datetime.now(),
            created_by=created_by,
            priority=priority,
            context=context or {}
        )
        
        with self._lock:
            self.pending_requests[request_id] = request
        
        logger.info(f"Created approval request {request_id}")
        return request
    
    def approve(
        self,
        request_id: str,
        approver: str,
        notes: str = ""
    ) -> bool:
        """Approve request"""
        with self._lock:
            request = self.pending_requests.get(request_id)
            if not request:
                logger.error(f"Approval request {request_id} not found")
                return False
            
            if approver not in request.required_approvers:
                logger.error(f"Approver {approver} not required for {request_id}")
                return False
            
            request.approvals[approver] = {
                "status": ApprovalStatus.APPROVED.value,
                "approved_at": datetime.now().isoformat(),
                "notes": notes
            }
            
            # Check if fully approved
            if request.is_approved():
                request.status = ApprovalStatus.APPROVED
                self.completed_requests[request_id] = request
                del self.pending_requests[request_id]
                self._notify_subscribers(request)
                logger.info(f"Approval request {request_id} fully approved")
            
            return True
    
    def reject(
        self,
        request_id: str,
        rejector: str,
        reason: str = ""
    ) -> bool:
        """Reject request"""
        with self._lock:
            request = self.pending_requests.get(request_id)
            if not request:
                return False
            
            if rejector not in request.required_approvers:
                return False
            
            request.approvals[rejector] = {
                "status": ApprovalStatus.REJECTED.value,
                "rejected_at": datetime.now().isoformat(),
                "reason": reason
            }
            
            request.status = ApprovalStatus.REJECTED
            self.completed_requests[request_id] = request
            del self.pending_requests[request_id]
            self._notify_subscribers(request)
            
            logger.info(f"Approval request {request_id} rejected")
            return True
    
    def cancel(self, request_id: str) -> bool:
        """Cancel approval request"""
        with self._lock:
            request = self.pending_requests.get(request_id)
            if not request:
                return False
            
            request.status = ApprovalStatus.CANCELLED
            self.completed_requests[request_id] = request
            del self.pending_requests[request_id]
            
            logger.info(f"Cancelled approval request {request_id}")
            return True
    
    def get_request(self, request_id: str) -> Optional[ApprovalRequest]:
        """Get approval request"""
        with self._lock:
            return self.pending_requests.get(request_id) or self.completed_requests.get(request_id)
    
    def get_pending_for_approver(self, approver: str) -> List[ApprovalRequest]:
        """Get pending requests for approver"""
        with self._lock:
            return [
                req for req in self.pending_requests.values()
                if approver in req.required_approvers and approver not in req.approvals
            ]
    
    def get_pending_requests(self) -> List[ApprovalRequest]:
        """Get all pending requests"""
        with self._lock:
            return list(self.pending_requests.values())
    
    def subscribe(self, callback: Callable[[ApprovalRequest], None]) -> None:
        """Subscribe to approval updates"""
        with self._lock:
            self.subscribers.append(callback)
    
    def _notify_subscribers(self, request: ApprovalRequest) -> None:
        """Notify subscribers of status change"""
        for callback in self.subscribers:
            try:
                callback(request)
            except Exception as e:
                logger.error(f"Error in approval callback: {e}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get gate statistics"""
        with self._lock:
            pending = len(self.pending_requests)
            approved = sum(1 for r in self.completed_requests.values() 
                          if r.status == ApprovalStatus.APPROVED)
            rejected = sum(1 for r in self.completed_requests.values() 
                          if r.status == ApprovalStatus.REJECTED)
            cancelled = sum(1 for r in self.completed_requests.values() 
                           if r.status == ApprovalStatus.CANCELLED)
            
            return {
                "gate_id": self.gate_id,
                "pending": pending,
                "approved": approved,
                "rejected": rejected,
                "cancelled": cancelled,
                "total": len(self.completed_requests) + pending
            }


class ApprovalGateManager:
    """Manage multiple approval gates"""
    
    def __init__(self):
        self.gates: Dict[str, ApprovalGate] = {}
        self._lock = threading.Lock()
    
    def create_gate(self, gate_id: str) -> ApprovalGate:
        """Create new approval gate"""
        with self._lock:
            gate = ApprovalGate(gate_id)
            self.gates[gate_id] = gate
            logger.info(f"Created approval gate: {gate_id}")
            return gate
    
    def get_gate(self, gate_id: str) -> Optional[ApprovalGate]:
        """Get approval gate"""
        return self.gates.get(gate_id)
    
    def get_all_gates(self) -> Dict[str, ApprovalGate]:
        """Get all gates"""
        return self.gates.copy()
    
    def create_request(
        self,
        gate_id: str,
        workflow_id: str,
        task_id: str,
        title: str,
        description: str,
        required_approvers: List[str],
        created_by: str,
        priority: ApprovalPriority = ApprovalPriority.MEDIUM
    ) -> Optional[ApprovalRequest]:
        """Create approval request in gate"""
        gate = self.get_gate(gate_id)
        if not gate:
            return None
        
        return gate.create_request(
            workflow_id, task_id, title, description,
            required_approvers, created_by, priority
        )
    
    def get_global_statistics(self) -> Dict[str, Any]:
        """Get statistics across all gates"""
        total_pending = 0
        total_approved = 0
        total_rejected = 0
        total_cancelled = 0
        
        for gate in self.gates.values():
            stats = gate.get_statistics()
            total_pending += stats["pending"]
            total_approved += stats["approved"]
            total_rejected += stats["rejected"]
            total_cancelled += stats["cancelled"]
        
        return {
            "total_gates": len(self.gates),
            "total_pending": total_pending,
            "total_approved": total_approved,
            "total_rejected": total_rejected,
            "total_cancelled": total_cancelled,
            "total_requests": total_pending + total_approved + total_rejected + total_cancelled
        }
