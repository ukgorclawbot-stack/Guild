"""
Phase 5.5: Comprehensive Audit Logging
Enterprise-grade audit trail for compliance
"""

import logging
import json
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from functools import wraps
import threading

logger = logging.getLogger(__name__)


class AuditEventType(Enum):
    """Types of audit events"""
    WORKFLOW_CREATED = "workflow_created"
    WORKFLOW_EXECUTED = "workflow_executed"
    WORKFLOW_COMPLETED = "workflow_completed"
    WORKFLOW_FAILED = "workflow_failed"
    VERSION_CREATED = "version_created"
    VERSION_PUBLISHED = "version_published"
    VERSION_ROLLBACK = "version_rollback"
    APPROVAL_REQUESTED = "approval_requested"
    APPROVAL_GRANTED = "approval_granted"
    APPROVAL_REJECTED = "approval_rejected"
    CACHE_HIT = "cache_hit"
    CACHE_MISS = "cache_miss"
    CACHE_INVALIDATED = "cache_invalidated"
    PERMISSION_GRANTED = "permission_granted"
    PERMISSION_DENIED = "permission_denied"
    CONFIGURATION_CHANGED = "configuration_changed"
    SYSTEM_ERROR = "system_error"
    USER_CREATED = "user_created"
    USER_UPDATED = "user_updated"
    USER_DELETED = "user_deleted"
    ROLE_CREATED = "role_created"
    ROLE_UPDATED = "role_updated"
    ROLE_DELETED = "role_deleted"
    ROLE_ASSIGNED = "role_assigned"
    ROLE_REMOVED = "role_removed"
    AUDIT_READ = "audit_read"
    AUDIT_DELETE = "audit_delete"
    AUDIT_EXPORT = "audit_export"


class AuditSeverity(Enum):
    """Severity level of audit event"""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class AuditEvent:
    """Single audit event"""
    event_id: str
    event_type: AuditEventType
    timestamp: datetime
    actor: str  # User/system that performed action
    resource_id: str  # What was affected
    resource_type: str
    action: str
    status: str  # Success/failure
    severity: AuditSeverity
    details: Dict[str, Any] = field(default_factory=dict)
    ip_address: Optional[str] = None
    session_id: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict"""
        return {
            "event_id": self.event_id,
            "event_type": self.event_type.value,
            "timestamp": self.timestamp.isoformat(),
            "actor": self.actor,
            "resource_id": self.resource_id,
            "resource_type": self.resource_type,
            "action": self.action,
            "status": self.status,
            "severity": self.severity.value,
            "details": self.details,
            "ip_address": self.ip_address,
            "session_id": self.session_id
        }
    
    def to_json(self) -> str:
        """Convert to JSON"""
        return json.dumps(self.to_dict(), default=str)


class AuditLogger:
    """Comprehensive audit logging system"""
    
    def __init__(self, retention_days: int = 90):
        self.events: List[AuditEvent] = []
        self.retention_days = retention_days
        self._lock = threading.Lock()
        self.subscribers: List[callable] = []
    
    def log_event(
        self,
        event_type: AuditEventType,
        actor: str,
        resource_id: str,
        resource_type: str,
        action: str,
        status: str,
        severity: AuditSeverity = AuditSeverity.INFO,
        details: Dict[str, Any] = None,
        ip_address: str = None,
        session_id: str = None
    ) -> AuditEvent:
        """Log audit event"""
        import uuid
        event_id = f"audit_{uuid.uuid4().hex[:12]}"
        
        event = AuditEvent(
            event_id=event_id,
            event_type=event_type,
            timestamp=datetime.now(),
            actor=actor,
            resource_id=resource_id,
            resource_type=resource_type,
            action=action,
            status=status,
            severity=severity,
            details=details or {},
            ip_address=ip_address,
            session_id=session_id
        )
        
        with self._lock:
            self.events.append(event)
            self._prune_old_events()
        
        # Notify subscribers
        for callback in self.subscribers:
            try:
                callback(event)
            except Exception as e:
                logger.error(f"Error in audit subscriber: {e}")
        
        logger.debug(f"Logged audit event: {event_id}")
        return event
    
    def log_workflow_execution(
        self,
        workflow_id: str,
        actor: str,
        status: str,
        duration_ms: float,
        details: Dict[str, Any] = None
    ) -> AuditEvent:
        """Log workflow execution"""
        severity = AuditSeverity.INFO if status == "completed" else AuditSeverity.ERROR
        
        return self.log_event(
            event_type=AuditEventType.WORKFLOW_EXECUTED,
            actor=actor,
            resource_id=workflow_id,
            resource_type="workflow",
            action="execute",
            status=status,
            severity=severity,
            details={
                "duration_ms": duration_ms,
                **(details or {})
            }
        )
    
    def log_version_change(
        self,
        workflow_id: str,
        from_version: int,
        to_version: int,
        actor: str,
        reason: str = ""
    ) -> AuditEvent:
        """Log workflow version change"""
        return self.log_event(
            event_type=AuditEventType.VERSION_ROLLBACK,
            actor=actor,
            resource_id=workflow_id,
            resource_type="workflow_version",
            action="rollback",
            status="success",
            details={
                "from_version": from_version,
                "to_version": to_version,
                "reason": reason
            }
        )
    
    def log_approval_action(
        self,
        request_id: str,
        approver: str,
        action: str,  # approved/rejected
        reason: str = ""
    ) -> AuditEvent:
        """Log approval action"""
        event_type = (
            AuditEventType.APPROVAL_GRANTED
            if action == "approved"
            else AuditEventType.APPROVAL_REJECTED
        )
        
        return self.log_event(
            event_type=event_type,
            actor=approver,
            resource_id=request_id,
            resource_type="approval_request",
            action=action,
            status="success",
            details={"reason": reason}
        )
    
    def log_permission_check(
        self,
        actor: str,
        resource_id: str,
        resource_type: str,
        allowed: bool,
        reason: str = ""
    ) -> AuditEvent:
        """Log permission check"""
        event_type = (
            AuditEventType.PERMISSION_GRANTED
            if allowed
            else AuditEventType.PERMISSION_DENIED
        )
        
        severity = AuditSeverity.WARNING if not allowed else AuditSeverity.INFO
        
        return self.log_event(
            event_type=event_type,
            actor=actor,
            resource_id=resource_id,
            resource_type=resource_type,
            action="access_check",
            status="success",
            severity=severity,
            details={"reason": reason}
        )
    
    def log_error(
        self,
        actor: str,
        resource_id: str,
        resource_type: str,
        error_message: str,
        details: Dict[str, Any] = None
    ) -> AuditEvent:
        """Log system error"""
        return self.log_event(
            event_type=AuditEventType.SYSTEM_ERROR,
            actor=actor,
            resource_id=resource_id,
            resource_type=resource_type,
            action="error_occurred",
            status="error",
            severity=AuditSeverity.ERROR,
            details={
                "error_message": error_message,
                **(details or {})
            }
        )
    
    def get_events(
        self,
        resource_id: Optional[str] = None,
        actor: Optional[str] = None,
        event_type: Optional[AuditEventType] = None,
        limit: int = 1000
    ) -> List[AuditEvent]:
        """Query audit events"""
        with self._lock:
            filtered = self.events
            
            if resource_id:
                filtered = [e for e in filtered if e.resource_id == resource_id]
            
            if actor:
                filtered = [e for e in filtered if e.actor == actor]
            
            if event_type:
                filtered = [e for e in filtered if e.event_type == event_type]
            
            return filtered[-limit:]
    
    def get_actor_history(self, actor: str, limit: int = 100) -> List[AuditEvent]:
        """Get actions by actor"""
        return self.get_events(actor=actor, limit=limit)
    
    def get_resource_history(self, resource_id: str, limit: int = 100) -> List[AuditEvent]:
        """Get history of resource"""
        return self.get_events(resource_id=resource_id, limit=limit)
    
    def export_audit_trail(
        self,
        filepath: str,
        days: Optional[int] = None
    ) -> bool:
        """Export audit trail to file"""
        try:
            with self._lock:
                events_to_export = self.events
                
                if days:
                    cutoff = datetime.now().timestamp() - (days * 86400)
                    events_to_export = [
                        e for e in events_to_export
                        if e.timestamp.timestamp() >= cutoff
                    ]
            
            with open(filepath, 'w') as f:
                for event in events_to_export:
                    f.write(event.to_json() + '\n')
            
            logger.info(f"Exported {len(events_to_export)} audit events to {filepath}")
            return True
        except Exception as e:
            logger.error(f"Error exporting audit trail: {e}")
            return False
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get audit statistics"""
        with self._lock:
            if not self.events:
                return {"total_events": 0}
            
            event_types = {}
            severity_counts = {}
            actor_counts = {}
            
            for event in self.events:
                event_types[event.event_type.value] = event_types.get(event.event_type.value, 0) + 1
                severity_counts[event.severity.value] = severity_counts.get(event.severity.value, 0) + 1
                actor_counts[event.actor] = actor_counts.get(event.actor, 0) + 1
            
            return {
                "total_events": len(self.events),
                "event_types": event_types,
                "severity_breakdown": severity_counts,
                "actors": len(actor_counts),
                "oldest_event": self.events[0].timestamp.isoformat(),
                "newest_event": self.events[-1].timestamp.isoformat()
            }
    
    def subscribe(self, callback: callable) -> None:
        """Subscribe to audit events"""
        self.subscribers.append(callback)
    
    def _prune_old_events(self) -> None:
        """Remove events older than retention period"""
        cutoff = datetime.now().timestamp() - (self.retention_days * 86400)
        self.events = [
            e for e in self.events
            if e.timestamp.timestamp() >= cutoff
        ]
    
    def clear_events(self) -> int:
        """Clear all events"""
        with self._lock:
            count = len(self.events)
            self.events = []
            return count


# Decorator for automatic audit logging
def audit_log(
    event_type: AuditEventType,
    resource_type: str,
    actor_param: str = "actor",
    resource_id_param: str = "resource_id"
):
    """Decorator for automatic audit logging"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            try:
                result = func(*args, **kwargs)
                
                actor = kwargs.get(actor_param, "system")
                resource_id = kwargs.get(resource_id_param, "unknown")
                
                # Log success
                logger.info(f"Audit: {event_type.value} for {resource_id} by {actor}")
                
                return result
            except Exception as e:
                logger.error(f"Error in audited function: {e}")
                raise
        
        return wrapper
    return decorator
