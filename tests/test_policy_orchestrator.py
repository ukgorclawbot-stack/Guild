"""
Unit tests for Policy Orchestrator (Phase 1)

Tests routing policy, budget estimation, and gate registry.

Author: GitHub Copilot
Date: 2026-03-07
"""

import pytest
from pathlib import Path

from uaf.policy_orchestrator import (
    PolicyOrchestrator,
    TaskMetadata,
    TaskComplexity,
    RoutingProfile,
    Deadline,
    EscalationError,
    MerlinRoutingContractReader,
    BudgetEnforcer,
    QualityGateRegistry,
)


class TestMerlinRoutingContractReader:
    """Test Merlin routing contract reader."""

    def test_economy_first_simple(self):
        """Economy-first profile should prefer cheapest models for simple tasks."""
        reader = MerlinRoutingContractReader()
        model, fallback = reader.get_model_selection(
            RoutingProfile.ECONOMY_FIRST, TaskComplexity.SIMPLE
        )
        assert model == "gemini-2.0-flash"
        assert "gemini-2.0-flash" in fallback
        assert len(fallback) >= 2

    def test_quality_first_hard(self):
        """Quality-first profile should prefer best models for hard tasks."""
        reader = MerlinRoutingContractReader()
        model, fallback = reader.get_model_selection(
            RoutingProfile.QUALITY_FIRST, TaskComplexity.HARD
        )
        assert model in ["claude-3.5-sonnet", "o1-mini"]
        assert len(fallback) >= 2

    def test_deadline_first_medium(self):
        """Deadline-first profile should prefer fastest models."""
        reader = MerlinRoutingContractReader()
        model, fallback = reader.get_model_selection(
            RoutingProfile.DEADLINE_FIRST, TaskComplexity.MEDIUM
        )
        assert model == "gemini-2.0-flash"  # Fastest
        assert len(fallback) >= 2


class TestBudgetEnforcer:
    """Test budget enforcement logic."""

    def test_estimate_cost_simple_task(self):
        """Simple tasks with cheap models should have low cost."""
        enforcer = BudgetEnforcer()
        cost = enforcer.estimate_cost("gemini-2.0-flash", TaskComplexity.SIMPLE)
        assert cost < 0.05  # Should be very cheap

    def test_estimate_cost_hard_task(self):
        """Hard tasks with expensive models should have higher cost."""
        enforcer = BudgetEnforcer()
        cost = enforcer.estimate_cost("claude-3.5-sonnet", TaskComplexity.HARD)
        assert cost > 0.10  # Should be more expensive

    def test_check_budget_always_approves_phase1(self):
        """Phase 1: Budget check should always approve."""
        enforcer = BudgetEnforcer()
        allocation_id = enforcer.check_budget("tenant-001", 0.50)
        assert allocation_id is not None
        assert "alloc" in allocation_id


class TestQualityGateRegistry:
    """Test quality gate registry."""

    def test_python_gates(self):
        """Python repos should have lint, type, test gates."""
        registry = QualityGateRegistry()
        gates = registry.get_mandatory_gates("python")
        assert "lint:pylint" in gates
        assert "type:pyright" in gates
        assert "test:pytest" in gates

    def test_typescript_gates(self):
        """TypeScript repos should have eslint, tsc, jest gates."""
        registry = QualityGateRegistry()
        gates = registry.get_mandatory_gates("typescript")
        assert "lint:eslint" in gates
        assert "type:tsc" in gates
        assert "test:jest" in gates

    def test_federation_contract_gates(self):
        """Federation contract changes should add contract validation gate."""
        registry = QualityGateRegistry()
        gates = registry.get_mandatory_gates("python", has_contract_changes=True)
        assert "validate:discovery_contracts" in gates


class TestPolicyOrchestrator:
    """Test unified policy orchestrator."""

    def test_decide_economy_first_simple(self):
        """Economy-first + simple should select cheap model."""
        orchestrator = PolicyOrchestrator()
        task = TaskMetadata(
            complexity=TaskComplexity.SIMPLE,
            profile=RoutingProfile.ECONOMY_FIRST,
            repo_type="python",
            budget_ceiling=1.0,
        )
        decision = orchestrator.decide(task)
        
        assert decision.model == "gemini-2.0-flash"
        assert len(decision.fallback_chain) >= 2
        assert decision.estimated_cost < 0.05
        assert "lint:pylint" in decision.gate_bundle

    def test_decide_quality_first_hard(self):
        """Quality-first + hard should select best model."""
        orchestrator = PolicyOrchestrator()
        task = TaskMetadata(
            complexity=TaskComplexity.HARD,
            profile=RoutingProfile.QUALITY_FIRST,
            repo_type="python",
            budget_ceiling=1.0,
        )
        decision = orchestrator.decide(task)
        
        assert decision.model in ["claude-3.5-sonnet", "o1-mini"]
        assert len(decision.fallback_chain) >= 2
        assert decision.estimated_cost > 0.10

    def test_decide_budget_exceeded_escalates(self):
        """Budget ceiling exceeded should raise escalation."""
        orchestrator = PolicyOrchestrator()
        task = TaskMetadata(
            complexity=TaskComplexity.HARD,
            profile=RoutingProfile.QUALITY_FIRST,
            repo_type="python",
            budget_ceiling=0.01,  # Very low ceiling
        )
        
        with pytest.raises(EscalationError) as exc_info:
            orchestrator.decide(task)
        
        assert exc_info.value.escalation_type == "budget_exceeded"
        assert "ceiling" in exc_info.value.reason.lower()

    def test_decide_with_federation_changes(self):
        """Federation contract changes should add validation gate."""
        orchestrator = PolicyOrchestrator()
        task = TaskMetadata(
            complexity=TaskComplexity.MEDIUM,
            profile=RoutingProfile.ECONOMY_FIRST,
            repo_type="python",
            budget_ceiling=1.0,
            has_federation_contract_changes=True,
        )
        decision = orchestrator.decide(task)
        
        assert "validate:discovery_contracts" in decision.gate_bundle

    def test_approve_or_escalate_always_approves_phase1(self):
        """Phase 1: approve_or_escalate should always approve."""
        orchestrator = PolicyOrchestrator()
        task = TaskMetadata(
            complexity=TaskComplexity.MEDIUM,
            profile=RoutingProfile.ECONOMY_FIRST,
        )
        decision = orchestrator.decide(task)
        
        approved = orchestrator.approve_or_escalate(decision)
        assert approved is True

    def test_decision_to_dict(self):
        """Decision should be serializable to dict."""
        orchestrator = PolicyOrchestrator()
        task = TaskMetadata(
            complexity=TaskComplexity.MEDIUM,
            profile=RoutingProfile.ECONOMY_FIRST,
        )
        decision = orchestrator.decide(task)
        
        decision_dict = decision.to_dict()
        assert "model" in decision_dict
        assert "fallback_chain" in decision_dict
        assert "estimated_cost" in decision_dict
        assert "gate_bundle" in decision_dict


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
