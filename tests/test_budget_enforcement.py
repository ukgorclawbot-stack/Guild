"""
Unit tests for Budget Enforcement (Phase 2)

Tests allocate/commit/rollback pattern with TenantManager integration.

Author: GitHub Copilot
Date: 2026-03-07
"""

import pytest

from uaf.multi_tenancy import (
    TenantManager,
    TenantQuota,
    TenantMetrics,
    TenantStatus,
)
from uaf.policy_orchestrator import (
    PolicyOrchestrator,
    TaskMetadata,
    TaskComplexity,
    RoutingProfile,
    EscalationError,
    BudgetEnforcer,
)


class TestTenantManagerBudgetExtensions:
    """Test budget enforcement extensions to TenantManager."""

    def test_allocate_budget_success(self):
        """Successful budget allocation should reserve budget."""
        manager = TenantManager()
        tenant = manager.create_tenant("test-tenant", "owner-001")

        allocation_id = manager.allocate_budget(tenant.tenant_id, 1.50, "task-001")

        assert allocation_id is not None
        assert "alloc_" in allocation_id

        metrics = manager.get_tenant_metrics(tenant.tenant_id)
        assert metrics.budget_reserved == 1.50
        assert metrics.budget_spent_today == 0.0

    def test_allocate_budget_insufficient(self):
        """Allocation exceeding daily budget should fail."""
        manager = TenantManager()
        tenant = manager.create_tenant("test-tenant", "owner-001")

        # Set low daily budget
        tenant.quota.max_budget_per_day = 5.0

        # Try to allocate more than available
        allocation_id = manager.allocate_budget(tenant.tenant_id, 10.0, "task-001")

        assert allocation_id is None

        metrics = manager.get_tenant_metrics(tenant.tenant_id)
        assert metrics.budget_reserved == 0.0

    def test_allocate_budget_exceeds_per_run_limit(self):
        """Allocation exceeding per-run limit should fail."""
        manager = TenantManager()
        tenant = manager.create_tenant("test-tenant", "owner-001")

        # Set per-run limit
        tenant.quota.max_budget_per_run = 2.0

        # Try to allocate more than per-run limit
        allocation_id = manager.allocate_budget(tenant.tenant_id, 3.0, "task-001")

        assert allocation_id is None

    def test_commit_budget_with_exact_cost(self):
        """Committing with exact cost should deduct from spent."""
        manager = TenantManager()
        tenant = manager.create_tenant("test-tenant", "owner-001")

        allocation_id = manager.allocate_budget(tenant.tenant_id, 1.50, "task-001")
        assert allocation_id is not None

        success = manager.commit_budget(allocation_id)
        assert success is True

        metrics = manager.get_tenant_metrics(tenant.tenant_id)
        assert metrics.budget_reserved == 0.0
        assert metrics.budget_spent_today == 1.50

    def test_commit_budget_with_actual_cost(self):
        """Committing with different actual cost should use actual."""
        manager = TenantManager()
        tenant = manager.create_tenant("test-tenant", "owner-001")

        allocation_id = manager.allocate_budget(tenant.tenant_id, 1.50, "task-001")
        success = manager.commit_budget(allocation_id, actual_cost=1.20)

        assert success is True

        metrics = manager.get_tenant_metrics(tenant.tenant_id)
        assert metrics.budget_reserved == 0.0
        assert metrics.budget_spent_today == 1.20

    def test_rollback_budget(self):
        """Rolling back should release reservation without deduction."""
        manager = TenantManager()
        tenant = manager.create_tenant("test-tenant", "owner-001")

        allocation_id = manager.allocate_budget(tenant.tenant_id, 1.50, "task-001")
        success = manager.rollback_budget(allocation_id, "execution_failed")

        assert success is True

        metrics = manager.get_tenant_metrics(tenant.tenant_id)
        assert metrics.budget_reserved == 0.0
        assert metrics.budget_spent_today == 0.0

    def test_multiple_allocations(self):
        """Multiple concurrent allocations should track reserved budget."""
        manager = TenantManager()
        tenant = manager.create_tenant("test-tenant", "owner-001")

        alloc1 = manager.allocate_budget(tenant.tenant_id, 1.0, "task-001")
        alloc2 = manager.allocate_budget(tenant.tenant_id, 2.0, "task-002")
        alloc3 = manager.allocate_budget(tenant.tenant_id, 1.5, "task-003")

        assert alloc1 is not None
        assert alloc2 is not None
        assert alloc3 is not None

        metrics = manager.get_tenant_metrics(tenant.tenant_id)
        assert metrics.budget_reserved == 4.5

        # Commit first, rollback second, commit third
        manager.commit_budget(alloc1)
        manager.rollback_budget(alloc2, "canceled")
        manager.commit_budget(alloc3, actual_cost=1.3)

        metrics = manager.get_tenant_metrics(tenant.tenant_id)
        assert metrics.budget_reserved == 0.0
        assert metrics.budget_spent_today == 2.3  # 1.0 + 1.3

    def test_get_budget_status(self):
        """Budget status should reflect current state."""
        manager = TenantManager()
        tenant = manager.create_tenant("test-tenant", "owner-001")
        tenant.quota.max_budget_per_day = 10.0

        # Allocate 3.0, spend 2.0 directly
        manager.allocate_budget(tenant.tenant_id, 3.0, "task-001")
        metrics = manager.get_tenant_metrics(tenant.tenant_id)
        metrics.budget_spent_today = 2.0

        status = manager.get_budget_status(tenant.tenant_id)

        assert status is not None
        assert status["max_budget_per_day"] == 10.0
        assert status["budget_spent_today"] == 2.0
        assert status["budget_reserved"] == 3.0
        assert status["remaining_daily"] == 5.0  # 10 - 2 - 3
        assert status["utilization_percent"] == 50.0  # (2 + 3) / 10 * 100

    def test_reset_daily_budgets(self):
        """Daily reset should clear spent but not reserved."""
        manager = TenantManager()
        tenant1 = manager.create_tenant("test-tenant-1", "owner-001")
        tenant2 = manager.create_tenant("test-tenant-2", "owner-002")

        # Tenant 1: allocate and commit
        alloc1 = manager.allocate_budget(tenant1.tenant_id, 1.0, "task-001")
        manager.commit_budget(alloc1)

        # Tenant 2: allocate but don't commit (reserved)
        manager.allocate_budget(tenant2.tenant_id, 2.0, "task-002")

        # Reset
        count = manager.reset_daily_budgets()
        assert count == 1  # Only tenant1 had spent_today > 0

        metrics1 = manager.get_tenant_metrics(tenant1.tenant_id)
        metrics2 = manager.get_tenant_metrics(tenant2.tenant_id)

        assert metrics1.budget_spent_today == 0.0
        assert metrics1.budget_reserved == 0.0

        assert metrics2.budget_spent_today == 0.0
        assert metrics2.budget_reserved == 2.0  # NOT reset


class TestBudgetEnforcerIntegration:
    """Test BudgetEnforcer integration with TenantManager."""

    def test_budget_enforcer_with_manager(self):
        """BudgetEnforcer with TenantManager should use real enforcement."""
        manager = TenantManager()
        tenant = manager.create_tenant("test-tenant", "owner-001")
        tenant.quota.max_budget_per_day = 10.0

        enforcer = BudgetEnforcer(tenant_manager=manager)

        # Check budget (allocate)
        allocation_id = enforcer.check_budget(tenant.tenant_id, 2.5, "task-001")
        assert allocation_id is not None

        # Commit
        success = enforcer.commit(allocation_id, actual_cost=2.3)
        assert success is True

        metrics = manager.get_tenant_metrics(tenant.tenant_id)
        assert metrics.budget_spent_today == 2.3

    def test_budget_enforcer_without_manager(self):
        """BudgetEnforcer without TenantManager should use fallback."""
        enforcer = BudgetEnforcer(tenant_manager=None)

        # Should always approve (Phase 1 fallback)
        allocation_id = enforcer.check_budget("tenant-001", 100.0, "task-001")
        assert allocation_id is not None

        # Commit and rollback should always succeed
        assert enforcer.commit(allocation_id) is True
        assert enforcer.rollback(allocation_id) is True

    def test_budget_status(self):
        """BudgetEnforcer should return budget status."""
        manager = TenantManager()
        tenant = manager.create_tenant("test-tenant", "owner-001")

        enforcer = BudgetEnforcer(tenant_manager=manager)
        status = enforcer.get_budget_status(tenant.tenant_id)

        assert status is not None
        assert "remaining_daily" in status
        assert "utilization_percent" in status


class TestPolicyOrchestratorPhase2:
    """Test PolicyOrchestrator with Phase 2 budget enforcement."""

    def test_orchestrator_with_real_budget(self):
        """PolicyOrchestrator with TenantManager should enforce budgets."""
        manager = TenantManager()
        tenant = manager.create_tenant("test-tenant", "owner-001")
        tenant.quota.max_budget_per_day = 10.0

        orchestrator = PolicyOrchestrator(tenant_manager=manager)

        task = TaskMetadata(
            complexity=TaskComplexity.MEDIUM,
            profile=RoutingProfile.ECONOMY_FIRST,
            repo_type="python",
            budget_ceiling=5.0,
            tenant_id=tenant.tenant_id,
            task_id="task-001",
        )

        decision = orchestrator.decide(task)

        assert decision.model == "gemini-2.0-flash"
        assert decision.budget_allocation_id is not None

        # Verify allocation was reserved
        metrics = manager.get_tenant_metrics(tenant.tenant_id)
        assert metrics.budget_reserved == decision.estimated_cost

    def test_orchestrator_budget_exhausted(self):
        """PolicyOrchestrator should escalate when budget exhausted."""
        manager = TenantManager()
        tenant = manager.create_tenant("test-tenant", "owner-001")
        tenant.quota.max_budget_per_day = 0.50  # Very low (less than estimated cost)

        orchestrator = PolicyOrchestrator(tenant_manager=manager)

        task = TaskMetadata(
            complexity=TaskComplexity.HARD,
            profile=RoutingProfile.QUALITY_FIRST,
            repo_type="python",
            budget_ceiling=5.0,
            tenant_id=tenant.tenant_id,
            task_id="task-001",
        )

        # This should fail because estimated cost (0.6) > daily budget (0.5)
        with pytest.raises(EscalationError) as exc_info:
            orchestrator.decide(task)

        assert exc_info.value.escalation_type == "budget_exhausted"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
