"""
Lane B Unit Tests: routing.confidence.profile.v1 dry-run generation

These tests validate dry-run confidence profile payload generation without
altering routing enforcement behavior.
"""

import sys
from pathlib import Path

# Add UAF to path
sys.path.insert(0, str(Path(__file__).parent.parent / "uaf"))

from policy_orchestrator import (  # noqa: E402
    PolicyOrchestrator,
    RoutingProfile,
    TaskComplexity,
    TaskMetadata,
)


def test_policy_decision_includes_routing_confidence_profile():
    """Decision envelope should include Lane B dry-run confidence profile."""
    orchestrator = PolicyOrchestrator()
    task = TaskMetadata(
        complexity=TaskComplexity.MEDIUM,
        profile=RoutingProfile.ECONOMY_FIRST,
        task_id="lane-b-test-001",
        budget_ceiling=1.0,
        capability_id="uaf.policy_orchestration",
    )

    decision = orchestrator.decide(task)

    assert decision.routing_confidence_profile is not None
    payload = decision.routing_confidence_profile
    assert payload["schema_version"] == 1
    assert payload["profile_id"].startswith("rcp-")
    assert payload["capability_id"] == "uaf.policy_orchestration"
    assert payload["routing_profile"] == "economy-first"
    assert payload["complexity"] == "medium"


def test_routing_confidence_profile_scores_are_normalized():
    """Generated confidence/cost/risk scores must remain within [0, 1]."""
    orchestrator = PolicyOrchestrator()
    task = TaskMetadata(
        complexity=TaskComplexity.HARD,
        profile=RoutingProfile.QUALITY_FIRST,
        task_id="lane-b-test-002",
        budget_ceiling=0.75,
    )

    payload = orchestrator.decide(task).routing_confidence_profile

    assert 0.0 <= payload["confidence_score"] <= 1.0
    assert 0.0 <= payload["cost_score"] <= 1.0
    assert 0.0 <= payload["risk_score"] <= 1.0
    assert payload["fallback_tier"] in {
        "tier-0-primary",
        "tier-1-fallback",
        "tier-2-safe",
    }
    assert payload["holdout_bucket"] in {"primary", "holdout"}


def test_routing_confidence_profile_exposed_in_to_dict():
    """Serialized decision payload should contain routing confidence profile."""
    orchestrator = PolicyOrchestrator()
    task = TaskMetadata(
        complexity=TaskComplexity.SIMPLE,
        profile=RoutingProfile.DEADLINE_FIRST,
        task_id="lane-b-test-003",
    )

    payload = orchestrator.decide(task).to_dict()

    assert "routing_confidence_profile" in payload
    assert payload["routing_confidence_profile"]["routing_profile"] == "deadline-first"
    assert payload["routing_confidence_profile"]["complexity"] == "simple"


def test_routing_decision_explained_payload_present():
    """Decision envelope should include routing.decision.explained.v1 dry-run payload."""
    orchestrator = PolicyOrchestrator()
    task = TaskMetadata(
        complexity=TaskComplexity.MEDIUM,
        profile=RoutingProfile.QUALITY_FIRST,
        task_id="lane-b-test-004",
    )

    decision = orchestrator.decide(task)

    assert decision.routing_decision_explained is not None
    explained = decision.routing_decision_explained
    assert explained["schema_version"] == 1
    assert explained["decision_id"].startswith("rde-")
    assert explained["request_id"] == "lane-b-test-004"
    assert explained["selected_route"] == decision.model
    assert isinstance(explained["candidate_routes"], list)
    assert len(explained["candidate_routes"]) >= 1
    scoring = explained["scoring_breakdown"]
    assert 0 <= scoring["confidence_weight"] <= 1
    assert 0 <= scoring["cost_weight"] <= 1
    assert 0 <= scoring["risk_weight"] <= 1


def test_policy_frontier_proposal_payload_present():
    """Decision envelope should include policy.frontier.proposal.v1 dry-run payload."""
    orchestrator = PolicyOrchestrator()
    task = TaskMetadata(
        complexity=TaskComplexity.MEDIUM,
        profile=RoutingProfile.ECONOMY_FIRST,
        task_id="lane-b-test-005",
    )

    decision = orchestrator.decide(task)

    assert decision.policy_frontier_proposal is not None
    proposal = decision.policy_frontier_proposal
    assert proposal["schema_version"] == 1
    assert proposal["proposal_id"].startswith("prop-")
    assert proposal["policy_domain"] == "routing_selection"
    assert "current_boundary" in proposal
    assert "proposed_boundary" in proposal
    assert isinstance(proposal["supporting_evidence_packets"], list)
    assert proposal["supporting_evidence_packets"][0].startswith("pkt-")
    assert proposal["routing_profile"] == "economy-first"
    assert proposal["complexity"] == "medium"

def test_policy_frontier_decision_payload_present():
    """Decision envelope should include policy.frontier.decision.v1 dry-run payload."""
    orchestrator = PolicyOrchestrator()
    task = TaskMetadata(
        complexity=TaskComplexity.HARD,
        profile=RoutingProfile.QUALITY_FIRST,
        task_id="lane-b-test-006",
    )

    decision = orchestrator.decide(task)

    assert decision.policy_frontier_decision is not None
    decision_payload = decision.policy_frontier_decision
    assert decision_payload["schema_version"] == 1
    assert decision_payload["decision_id"].startswith("pfnd-")
    assert decision_payload["proposal_id"].startswith("prop-")
    assert decision_payload["decision"] in ("approved", "deferred", "rejected")
    assert isinstance(decision_payload["conditions"], list)
    assert len(decision_payload["conditions"]) >= 1
    assert isinstance(decision_payload["rationale"], str)
    assert len(decision_payload["rationale"]) >= 10
    assert decision_payload["decided_by"] == "governance-authority-lane-b"
    assert "decided_at_utc" in decision_payload
    assert "effective_date" in decision_payload
    assert 0 <= decision_payload["approval_score"] <= 1


def test_policy_frontier_decision_default_is_deferred():
    """Policy frontier decision should default to 'deferred' in Lane B."""
    orchestrator = PolicyOrchestrator()
    task = TaskMetadata(
        complexity=TaskComplexity.SIMPLE,
        profile=RoutingProfile.DEADLINE_FIRST,
        task_id="lane-b-test-007",
    )

    decision = orchestrator.decide(task)
    decision_payload = decision.policy_frontier_decision

    assert decision_payload["decision"] == "deferred"
    assert "awaiting_governance_review" in decision_payload["conditions"]
    assert "governance-authority-lane-b" in decision_payload["decided_by"]