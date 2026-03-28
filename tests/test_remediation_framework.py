"""
Tests for Track 3: Remediation Framework

Tests for:
- PatternHandler: Pattern receipt and action plan generation
- ActionExecutor: Action execution with retries and rollback
- ApprovalManager: Approval workflow and auto-approval policies
"""

import pytest
from datetime import datetime
from core.events.pattern_handler import (
    PatternHandler,
    RemediationAction,
    ActionPlan,
    PatternHandlerEvent,
    PatternStatus,
    ExecutionStrategy,
    get_handler,
)
from core.events.action_executor import (
    ActionExecutor,
    ActionExecution,
    ExecutionResult,
    ExecutionMetrics,
    get_executor,
)
from core.events.approval_manager import (
    ApprovalManager,
    ApprovalRequest,
    ApprovalPolicy,
    ApprovalStatus,
    get_approval_manager,
)


class TestRemediationAction:
    """Test RemediationAction data class."""

    def test_action_creation(self):
        """Test creating a remediation action."""
        action = RemediationAction(
            action_type="scale",
            target_service="api",
            target_region="us-west",
            parameters={"scale_factor": 1.5},
            severity="critical",
            priority=9,
        )

        assert action.action_type == "scale"
        assert action.target_service == "api"
        assert action.target_region == "us-west"
        assert action.parameters["scale_factor"] == 1.5
        assert action.severity == "critical"
        assert action.priority == 9

    def test_action_serialization(self):
        """Test action serialization to dict."""
        action = RemediationAction(
            action_type="cache_flush", target_service="cache", target_region="us-east"
        )

        d = action.to_dict()
        assert d["action_type"] == "cache_flush"
        assert d["target_service"] == "cache"
        assert d["target_region"] == "us-east"


class TestActionPlan:
    """Test ActionPlan generation from patterns."""

    def test_action_plan_from_resource_exhaustion(self):
        """Test action plan generation for resource exhaustion."""
        pattern_data = {
            "pattern_id": "pat-123",
            "root_cause": "Memory exhaustion on API service",
            "root_cause_type": "RESOURCE_EXHAUSTION",
            "incident_ids": ["inc-1", "inc-2"],
            "service": "api",
            "region": "us-west",
            "affected_components": ["pod-1", "pod-2"],
            "cascade_path": [],
            "severity": "critical",
        }

        plan = ActionPlan.from_pattern(pattern_data)

        assert plan.pattern_id == "pat-123"
        assert plan.root_cause == "Memory exhaustion on API service"
        assert len(plan.actions) > 0
        assert plan.actions[0].action_type == "scale"
        assert plan.strategy == ExecutionStrategy.APPROVAL

    def test_action_plan_from_cascading_failure(self):
        """Test action plan generation for cascading failure."""
        pattern_data = {
            "pattern_id": "pat-456",
            "root_cause": "Service A caused Service B failure",
            "root_cause_type": "CASCADING_FAILURE",
            "incident_ids": ["inc-3", "inc-4"],
            "service": "gateway",
            "region": "us-east",
            "affected_components": ["gateway", "api"],
            "cascade_path": ["gateway", "api"],
            "severity": "critical",
        }

        plan = ActionPlan.from_pattern(pattern_data)

        assert plan.pattern_id == "pat-456"
        assert len(plan.actions) > 0
        assert plan.actions[0].action_type == "isolate"
        assert plan.strategy == ExecutionStrategy.APPROVAL

    def test_action_plan_serialization(self):
        """Test action plan serialization."""
        plan = ActionPlan(
            pattern_id="pat-789",
            root_cause="Test cause",
            strategy=ExecutionStrategy.MANUAL,
            estimated_recovery_time_sec=300,
        )
        plan.actions.append(
            RemediationAction(action_type="test", target_service="test-service")
        )

        d = plan.to_dict()
        assert d["pattern_id"] == "pat-789"
        assert d["root_cause"] == "Test cause"
        assert d["strategy"] == "manual"
        assert len(d["actions"]) == 1


class TestPatternHandler:
    """Test PatternHandler pattern receipt and processing."""

    def test_handler_initialization(self):
        """Test handler initialization."""
        handler = PatternHandler()

        stats = handler.get_stats()
        assert stats["total_patterns"] == 0
        assert stats["total_action_plans"] == 0

    def test_receive_valid_pattern(self):
        """Test receiving a valid remediation pattern."""
        handler = PatternHandler()

        pattern_data = {
            "pattern_id": "pat-001",
            "incident_ids": ["inc-1", "inc-2"],
            "service": "api",
            "region": "us-west",
            "root_cause": "High CPU usage",
            "root_cause_type": "RESOURCE_EXHAUSTION",
            "affected_components": ["cpu", "memory"],
            "cascade_path": [],
            "severity": "warning",
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }

        plan = handler.receive_pattern(pattern_data)

        assert plan.pattern_id == "pat-001"
        assert len(plan.actions) > 0

    def test_receive_pattern_invalid_missing_field(self):
        """Test pattern validation rejects missing required fields."""
        handler = PatternHandler()

        pattern_data = {
            "pattern_id": "pat-002",
            # Missing incident_ids
            "service": "api",
            "region": "us-west",
            "root_cause": "Test",
            "affected_components": [],
            "cascade_path": [],
            "severity": "warning",
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }

        with pytest.raises(ValueError, match="incident_ids"):
            handler.receive_pattern(pattern_data)

    def test_receive_pattern_invalid_severity(self):
        """Test pattern validation rejects invalid severity."""
        handler = PatternHandler()

        pattern_data = {
            "pattern_id": "pat-003",
            "incident_ids": ["inc-1"],
            "service": "api",
            "region": "us-west",
            "root_cause": "Test",
            "affected_components": [],
            "cascade_path": [],
            "severity": "invalid",  # Invalid
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }

        with pytest.raises(ValueError, match="severity"):
            handler.receive_pattern(pattern_data)

    def test_pattern_handler_stats(self):
        """Test handler statistics tracking."""
        handler = PatternHandler()

        pattern_data = {
            "pattern_id": "pat-004",
            "incident_ids": ["inc-1"],
            "service": "api",
            "region": "us-west",
            "root_cause": "Test",
            "affected_components": [],
            "cascade_path": [],
            "severity": "info",
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }

        handler.receive_pattern(pattern_data)

        stats = handler.get_stats()
        assert stats["total_patterns"] == 1
        assert stats["total_action_plans"] == 1
        assert stats["events_by_status"]["received"] == 1
        assert stats["events_by_status"]["approved"] == 1


class TestActionExecutor:
    """Test ActionExecutor action execution."""

    def test_executor_initialization(self):
        """Test executor initialization."""
        executor = ActionExecutor()

        stats = executor.get_stats()
        assert stats["total_executions"] == 0
        assert stats["registered_handlers"] == 0

    def test_register_action_handler(self):
        """Test registering action handler."""
        executor = ActionExecutor()

        def handler(params):
            return {"success": True, "result": "scaled"}

        executor.register_action_handler("scale", handler)

        stats = executor.get_stats()
        assert stats["registered_handlers"] == 1

    def test_execute_action_success(self):
        """Test successful action execution."""
        executor = ActionExecutor()

        def scale_handler(params):
            return {"success": True, "result": "scaled to 1.5x"}

        executor.register_action_handler("scale", scale_handler)

        execution = executor.execute_action(
            action_id="act-001",
            action_type="scale",
            target_service="api",
            target_region="us-west",
            parameters={"scale_factor": 1.5},
        )

        assert execution.result == ExecutionResult.SUCCESS
        assert execution.attempts == 1

    def test_execute_action_with_retries(self):
        """Test action execution with retries on retriable error."""
        executor = ActionExecutor()

        call_count = 0

        def flaky_handler(params):
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                return {"success": False, "error": "Timeout", "retriable": True}
            return {"success": True, "result": "succeeded"}

        executor.register_action_handler("flaky", flaky_handler)

        execution = executor.execute_action(
            action_id="act-002",
            action_type="flaky",
            target_service="api",
            target_region="us-west",
            parameters={},
        )

        assert execution.result == ExecutionResult.SUCCESS
        assert execution.attempts == 2

    def test_execute_action_failure(self):
        """Test action execution failure."""
        executor = ActionExecutor()

        def failing_handler(params):
            return {
                "success": False,
                "error": "Service unavailable",
                "retriable": False,
            }

        executor.register_action_handler("failing", failing_handler)

        execution = executor.execute_action(
            action_id="act-003",
            action_type="failing",
            target_service="api",
            target_region="us-west",
            parameters={},
        )

        assert execution.result == ExecutionResult.FAILED
        assert execution.error_message == "Service unavailable"

    def test_executor_metrics(self):
        """Test executor metrics calculation."""
        executor = ActionExecutor()

        def success_handler(params):
            return {"success": True}

        executor.register_action_handler("success", success_handler)

        for i in range(3):
            executor.execute_action(
                action_id=f"act-{i}",
                action_type="success",
                target_service="api",
                target_region="us-west",
                parameters={},
            )

        stats = executor.get_stats()
        assert stats["total_executions"] == 3
        assert stats["successful"] == 3
        assert stats["success_rate"] == 1.0


class TestApprovalManager:
    """Test ApprovalManager approval workflow."""

    def test_approval_manager_initialization(self):
        """Test approval manager initialization."""
        manager = ApprovalManager()

        stats = manager.get_stats()
        assert stats["total_requests"] == 0
        assert stats["policies"] == 2  # Default policies

    def test_request_manual_approval(self):
        """Test requesting manual approval."""
        manager = ApprovalManager()

        request = manager.request_approval(
            action_id="act-001",
            plan_id="plan-001",
            action_type="scale",
            target_service="api",
            target_region="us-west",
            root_cause="High CPU",
            severity="critical",
            parameters={"scale_factor": 1.5},
            estimated_duration_sec=300,
        )

        assert request.status == ApprovalStatus.PENDING
        assert request.action_id == "act-001"

    def test_auto_approve_info_level(self):
        """Test auto-approval for info-level actions."""
        manager = ApprovalManager()

        request = manager.request_approval(
            action_id="act-002",
            plan_id="plan-002",
            action_type="monitor",
            target_service="api",
            target_region="us-west",
            root_cause="Monitor event",
            severity="info",
            parameters={},
            estimated_duration_sec=60,
        )

        assert request.status == ApprovalStatus.AUTO_APPROVED
        assert request.approved_by.startswith("auto_policy:")

    def test_auto_approve_cache_flush(self):
        """Test auto-approval for cache_flush actions."""
        manager = ApprovalManager()

        request = manager.request_approval(
            action_id="act-003",
            plan_id="plan-003",
            action_type="cache_flush",
            target_service="cache",
            target_region="us-west",
            root_cause="Stale cache",
            severity="warning",
            parameters={},
            estimated_duration_sec=30,
        )

        assert request.status == ApprovalStatus.AUTO_APPROVED
        assert "cache_flush" in request.approved_by

    def test_approve_request(self):
        """Test manual approval of request."""
        manager = ApprovalManager()

        request = manager.request_approval(
            action_id="act-004",
            plan_id="plan-004",
            action_type="scale",
            target_service="api",
            target_region="us-west",
            root_cause="High CPU",
            severity="critical",
            parameters={},
            estimated_duration_sec=300,
        )

        approved = manager.approve(
            request.request_id,
            approved_by="admin@example.com",
            reason="Confirmed CPU spike",
        )

        assert approved.status == ApprovalStatus.APPROVED
        assert approved.approved_by == "admin@example.com"

    def test_reject_request(self):
        """Test rejection of request."""
        manager = ApprovalManager()

        request = manager.request_approval(
            action_id="act-005",
            plan_id="plan-005",
            action_type="isolate",
            target_service="api",
            target_region="us-west",
            root_cause="Cascading failure",
            severity="critical",
            parameters={},
            estimated_duration_sec=300,
        )

        rejected = manager.reject(
            request.request_id,
            rejected_by="ops@example.com",
            reason="False positive, investigate first",
        )

        assert rejected.status == ApprovalStatus.REJECTED
        assert rejected.rejection_reason == "False positive, investigate first"

    def test_pending_requests(self):
        """Test querying pending requests."""
        manager = ApprovalManager()

        # Create one pending request (critical needs approval)
        req1 = manager.request_approval(
            action_id="act-006",
            plan_id="plan-006",
            action_type="scale",
            target_service="api",
            target_region="us-west",
            root_cause="Test",
            severity="critical",
            parameters={},
            estimated_duration_sec=300,
        )

        # Create one auto-approved request (info level)
        req2 = manager.request_approval(
            action_id="act-007",
            plan_id="plan-007",
            action_type="monitor",
            target_service="api",
            target_region="us-west",
            root_cause="Test",
            severity="info",
            parameters={},
            estimated_duration_sec=60,
        )

        pending = manager.get_pending_requests()
        assert len(pending) == 1
        assert pending[0].request_id == req1.request_id

    def test_is_approved(self):
        """Test checking if request is approved."""
        manager = ApprovalManager()

        request = manager.request_approval(
            action_id="act-008",
            plan_id="plan-008",
            action_type="cache_flush",  # Auto-approved
            target_service="cache",
            target_region="us-west",
            root_cause="Test",
            severity="warning",
            parameters={},
            estimated_duration_sec=30,
        )

        assert manager.is_approved(request.request_id) is True

    def test_approval_manager_stats(self):
        """Test approval manager statistics."""
        manager = ApprovalManager()

        # Create some requests
        for i in range(3):
            manager.request_approval(
                action_id=f"act-{i}",
                plan_id=f"plan-{i}",
                action_type="cache_flush" if i < 2 else "scale",
                target_service="service",
                target_region="region",
                root_cause="Test",
                severity="warning" if i < 2 else "critical",
                parameters={},
                estimated_duration_sec=30 if i < 2 else 300,
            )

        stats = manager.get_stats()
        assert stats["total_requests"] == 3
        assert stats["auto_approved_requests"] == 2
        assert stats["pending_requests"] == 1


class TestGlobalSingletons:
    """Test global singleton instances."""

    def test_pattern_handler_singleton(self):
        """Test PatternHandler singleton."""
        handler1 = get_handler()
        handler2 = get_handler()

        assert handler1 is handler2

    def test_action_executor_singleton(self):
        """Test ActionExecutor singleton."""
        executor1 = get_executor()
        executor2 = get_executor()

        assert executor1 is executor2

    def test_approval_manager_singleton(self):
        """Test ApprovalManager singleton."""
        manager1 = get_approval_manager()
        manager2 = get_approval_manager()

        assert manager1 is manager2
