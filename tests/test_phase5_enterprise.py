"""
Tests for Phase 5.5: Enterprise Features
Versioning, Approval Gates, and Audit Logging
"""

import pytest
from datetime import datetime, timedelta
from uaf.versioning import WorkflowVersionManager, VersionStatus, WorkflowVersion
from uaf.approval_gates import ApprovalGateManager, ApprovalPriority, ApprovalStatus
from uaf.audit_logging import AuditLogger, AuditEventType, AuditSeverity


class TestWorkflowVersioning:
    """Test workflow versioning system"""
    
    def test_create_version(self):
        """Test creating workflow version"""
        manager = WorkflowVersionManager()
        
        definition = {"tasks": ["task1", "task2"]}
        version = manager.create_version(
            "wf1", definition, "user1", "Initial version"
        )
        
        assert version.workflow_id == "wf1"
        assert version.version_number == 1
        assert version.status == VersionStatus.DRAFT
        assert version.definition == definition
    
    def test_publish_version(self):
        """Test publishing version"""
        manager = WorkflowVersionManager()
        
        version = manager.create_version("wf1", {"tasks": ["t1"]}, "user1")
        assert manager.publish_version("wf1", 1, "admin")
        
        current = manager.get_current_version("wf1")
        assert current is not None
        assert current.version_number == 1
        assert current.status == VersionStatus.PUBLISHED
    
    def test_rollback(self):
        """Test version rollback"""
        manager = WorkflowVersionManager()
        
        # Create and publish v1
        manager.create_version("wf1", {"tasks": ["t1"]}, "user1")
        manager.publish_version("wf1", 1, "admin")
        
        # Create and publish v2
        manager.create_version("wf1", {"tasks": ["t1", "t2"]}, "user1")
        manager.publish_version("wf1", 2, "admin")
        
        # Rollback to v1
        assert manager.rollback("wf1", 1, "admin", "Bug in v2")
        
        current = manager.get_current_version("wf1")
        assert current.version_number == 1
    
    def test_version_history(self):
        """Test version history tracking"""
        manager = WorkflowVersionManager()
        
        for i in range(3):
            manager.create_version("wf1", {"tasks": [f"t{i}"]}, "user1")
        
        history = manager.get_version_history("wf1")
        assert len(history) == 3
        
        for i, item in enumerate(history):
            assert item["version"] == i + 1
    
    def test_version_comparison(self):
        """Test comparing versions"""
        manager = WorkflowVersionManager()
        
        manager.create_version("wf1", {"tasks": ["t1"]}, "user1")
        manager.create_version("wf1", {"tasks": ["t1", "t2"]}, "user1")
        
        comparison = manager.compare_versions("wf1", 1, 2)
        
        assert comparison["version1"] == 1
        assert comparison["version2"] == 2
        assert not comparison["identical"]
    
    def test_version_statistics(self):
        """Test version statistics"""
        manager = WorkflowVersionManager()
        
        manager.create_version("wf1", {"tasks": ["t1"]}, "user1")
        manager.create_version("wf1", {"tasks": ["t1", "t2"]}, "user1")
        manager.publish_version("wf1", 2, "admin")
        
        stats = manager.get_statistics("wf1")
        
        assert stats["total_versions"] == 2
        assert stats["current_version"] == 2


class TestApprovalGates:
    """Test approval gate system"""
    
    def test_create_request(self):
        """Test creating approval request"""
        manager = ApprovalGateManager()
        gate = manager.create_gate("gate1")
        
        request = gate.create_request(
            "wf1", "task1", "Deploy to prod",
            "Please review deployment",
            ["user1", "user2"], "requester"
        )
        
        assert request is not None
        assert request.status == ApprovalStatus.PENDING
        assert len(request.required_approvers) == 2
    
    def test_approve_request(self):
        """Test approving request"""
        manager = ApprovalGateManager()
        gate = manager.create_gate("gate1")
        
        request = gate.create_request(
            "wf1", "task1", "Deploy",
            "Deploy to prod", ["user1", "user2"],
            "requester"
        )
        
        # First approval - should still be pending
        assert gate.approve(request.request_id, "user1", "Looks good")
        request = gate.get_request(request.request_id)
        assert request.status == ApprovalStatus.PENDING
        
        # Second approval - should be fully approved
        assert gate.approve(request.request_id, "user2")
        request = gate.get_request(request.request_id)
        assert request.status == ApprovalStatus.APPROVED
    
    def test_reject_request(self):
        """Test rejecting request"""
        manager = ApprovalGateManager()
        gate = manager.create_gate("gate1")
        
        request = gate.create_request(
            "wf1", "task1", "Deploy",
            "Deploy to prod", ["user1", "user2"],
            "requester"
        )
        
        assert gate.reject(request.request_id, "user1", "Not ready")
        request = gate.get_request(request.request_id)
        assert request.status == ApprovalStatus.REJECTED
    
    def test_pending_for_approver(self):
        """Test getting pending requests for approver"""
        manager = ApprovalGateManager()
        gate = manager.create_gate("gate1")
        
        # Create multiple requests
        for i in range(3):
            gate.create_request(
                f"wf{i}", f"task{i}", "Task",
                "Description", ["user1"], "requester"
            )
        
        pending = gate.get_pending_for_approver("user1")
        assert len(pending) == 3
    
    def test_gate_statistics(self):
        """Test gate statistics"""
        manager = ApprovalGateManager()
        gate = manager.create_gate("gate1")
        
        req1 = gate.create_request(
            "wf1", "task1", "Deploy",
            "Deploy to prod", ["user1"], "requester"
        )
        gate.approve(req1.request_id, "user1")
        
        req2 = gate.create_request(
            "wf2", "task2", "Deploy",
            "Deploy to prod", ["user1"], "requester"
        )
        gate.reject(req2.request_id, "user1")
        
        stats = gate.get_statistics()
        assert stats["approved"] == 1
        assert stats["rejected"] == 1


class TestAuditLogging:
    """Test audit logging system"""
    
    def test_log_event(self):
        """Test logging audit event"""
        logger = AuditLogger()
        
        event = logger.log_event(
            AuditEventType.WORKFLOW_EXECUTED,
            "user1",
            "wf1",
            "workflow",
            "execute",
            "success"
        )
        
        assert event is not None
        assert event.actor == "user1"
        assert event.resource_id == "wf1"
    
    def test_log_workflow_execution(self):
        """Test logging workflow execution"""
        logger = AuditLogger()
        
        event = logger.log_workflow_execution(
            "wf1", "user1", "completed", 1500.0
        )
        
        assert event.event_type == AuditEventType.WORKFLOW_EXECUTED
        assert event.details["duration_ms"] == 1500.0
    
    def test_log_version_change(self):
        """Test logging version change"""
        logger = AuditLogger()
        
        event = logger.log_version_change(
            "wf1", 2, 1, "user1", "Bug in v2"
        )
        
        assert event.event_type == AuditEventType.VERSION_ROLLBACK
        assert event.details["from_version"] == 2
        assert event.details["to_version"] == 1
    
    def test_log_approval_action(self):
        """Test logging approval action"""
        logger = AuditLogger()
        
        event = logger.log_approval_action(
            "req1", "approver1", "approved", "Looks good"
        )
        
        assert event.event_type == AuditEventType.APPROVAL_GRANTED
    
    def test_log_permission_check(self):
        """Test logging permission check"""
        logger = AuditLogger()
        
        allowed = logger.log_permission_check(
            "user1", "wf1", "workflow", True
        )
        
        assert allowed.event_type == AuditEventType.PERMISSION_GRANTED
        
        denied = logger.log_permission_check(
            "user2", "wf1", "workflow", False
        )
        
        assert denied.event_type == AuditEventType.PERMISSION_DENIED
    
    def test_query_events(self):
        """Test querying audit events"""
        logger = AuditLogger()
        
        # Log multiple events
        for i in range(5):
            logger.log_workflow_execution(f"wf{i}", "user1", "completed", 1000.0)
        
        logger.log_workflow_execution("wf5", "user2", "failed", 500.0)
        
        # Query by actor
        user1_events = logger.get_events(actor="user1")
        assert len(user1_events) == 5
        
        # Query by resource
        wf5_events = logger.get_events(resource_id="wf5")
        assert len(wf5_events) == 1
    
    def test_actor_history(self):
        """Test getting actor history"""
        logger = AuditLogger()
        
        for i in range(3):
            logger.log_workflow_execution("wf1", "admin", "completed", 1000.0)
        
        history = logger.get_actor_history("admin")
        assert len(history) == 3
    
    def test_resource_history(self):
        """Test getting resource history"""
        logger = AuditLogger()
        
        for i in range(3):
            logger.log_workflow_execution("wf1", f"user{i}", "completed", 1000.0)
        
        history = logger.get_resource_history("wf1")
        assert len(history) == 3
    
    def test_audit_statistics(self):
        """Test audit statistics"""
        logger = AuditLogger()
        
        logger.log_workflow_execution("wf1", "user1", "completed", 1000.0)
        logger.log_workflow_execution("wf2", "user1", "failed", 500.0)
        logger.log_permission_check("user1", "wf1", "workflow", True)
        
        stats = logger.get_statistics()
        
        assert stats["total_events"] == 3
        assert "event_types" in stats
        assert "severity_breakdown" in stats


class TestEnterpriseIntegration:
    """Integration tests for enterprise features"""
    
    def test_versioning_with_approval(self):
        """Test workflow versioning with approval gates"""
        version_mgr = WorkflowVersionManager()
        approval_mgr = ApprovalGateManager()
        audit = AuditLogger()
        
        gate = approval_mgr.create_gate("gate1")
        
        # Create version
        version = version_mgr.create_version("wf1", {"tasks": ["t1"]}, "dev1")
        
        # Create approval request for publishing
        request = gate.create_request(
            "wf1", "publish", "Publish version",
            "Approve publishing", ["reviewer1"], "dev1"
        )
        
        # Log approval grant
        gate.approve(request.request_id, "reviewer1")
        audit.log_approval_action(request.request_id, "reviewer1", "approved")
        
        # Publish version
        version_mgr.publish_version("wf1", version.version_number, "reviewer1")
        audit.log_event(
            AuditEventType.VERSION_PUBLISHED,
            "reviewer1", "wf1", "workflow",
            "publish", "success"
        )
        
        # Verify
        current = version_mgr.get_current_version("wf1")
        assert current is not None
        
        events = audit.get_resource_history("wf1")
        assert len(events) >= 1
    
    def test_audit_trail_completeness(self):
        """Test complete audit trail"""
        logger = AuditLogger()
        
        # Simulate workflow lifecycle
        logger.log_event(
            AuditEventType.WORKFLOW_CREATED,
            "user1", "wf1", "workflow",
            "create", "success"
        )
        
        logger.log_workflow_execution("wf1", "user1", "completed", 1000.0)
        
        logger.log_version_change("wf1", 2, 1, "user1")
        
        logger.log_approval_action("req1", "admin", "approved")
        
        logger.log_permission_check("user2", "wf1", "workflow", False)
        
        logger.log_error("system", "wf1", "workflow", "Execution timeout")
        
        # Verify complete history
        history = logger.get_resource_history("wf1")
        assert len(history) >= 4
        
        stats = logger.get_statistics()
        assert stats["total_events"] >= 6
