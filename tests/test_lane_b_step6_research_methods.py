"""
Lane B Step-6 Unit Tests: research.method.recommendation.v1 and research.method.outcome.v1

These tests validate research methodology recommendation and outcome payload generation.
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


def test_research_method_recommendation_payload_present():
    """Decision envelope should include research.method.recommendation.v1 payload."""
    orchestrator = PolicyOrchestrator()
    task = TaskMetadata(
        complexity=TaskComplexity.MEDIUM,
        profile=RoutingProfile.ECONOMY_FIRST,
        task_id="lane-b-step6-test-001",
    )

    decision = orchestrator.decide(task)

    assert decision.research_method_recommendation is not None
    rec = decision.research_method_recommendation
    assert rec["schema_version"] == 1
    assert rec["recommendation_id"].startswith("mreq-")
    assert rec["policy_domain"] == "routing_selection"
    assert rec["hypothesis_type"] in (
        "confidence_improvement",
        "cost_optimization",
        "latency_reduction",
        "incident_prevention",
        "policy_validation",
        "comparative_analysis",
    )
    assert "recommended_method" in rec
    assert 0.0 <= rec["expected_signal_quality"] <= 1.0
    assert 0.0 <= rec["confidence"] <= 1.0
    assert isinstance(rec["supporting_evidence_packets"], list)
    assert rec["supporting_evidence_packets"][0].startswith("pkt-")


def test_research_method_outcome_payload_present():
    """Decision envelope should include research.method.outcome.v1 payload."""
    orchestrator = PolicyOrchestrator()
    task = TaskMetadata(
        complexity=TaskComplexity.HARD,
        profile=RoutingProfile.QUALITY_FIRST,
        task_id="lane-b-step6-test-002",
    )

    decision = orchestrator.decide(task)

    assert decision.research_method_outcome is not None
    outcome = decision.research_method_outcome
    assert outcome["schema_version"] == 1
    assert outcome["outcome_id"].startswith("mout-")
    assert outcome["recommendation_id"].startswith("mreq-")
    assert outcome["policy_domain"] == "routing_selection"
    assert outcome["method_used"] == "A/B Testing with Holdout Bucket Control"
    assert outcome["actual_sample_size"] == 52100
    assert outcome["actual_duration_minutes"] == 127
    assert 0.0 <= outcome["signal_quality_observed"] <= 1.0
    assert -1.0 <= outcome["signal_quality_delta"] <= 1.0
    assert outcome["evidence_acceptance_result"] in ("accepted", "partial", "rejected", "inconclusive")
    assert 0.0 <= outcome["evidence_quality_score"] <= 1.0
    assert isinstance(outcome["key_findings"], list)
    assert isinstance(outcome["limitations_encountered"], list)
    assert 0.0 <= outcome["error_rate"] <= 1.0


def test_research_method_recommendation_outcome_linked():
    """Research method outcome should reference its recommendation."""
    orchestrator = PolicyOrchestrator()
    task = TaskMetadata(
        complexity=TaskComplexity.SIMPLE,
        profile=RoutingProfile.DEADLINE_FIRST,
        task_id="lane-b-step6-test-003",
    )

    decision = orchestrator.decide(task)
    rec = decision.research_method_recommendation
    outcome = decision.research_method_outcome

    assert outcome["recommendation_id"] == rec["recommendation_id"]
    assert outcome["policy_domain"] == rec["policy_domain"]


def test_research_method_serialization():
    """Research method payloads should be properly serialized in to_dict()."""
    orchestrator = PolicyOrchestrator()
    task = TaskMetadata(
        complexity=TaskComplexity.MEDIUM,
        profile=RoutingProfile.QUALITY_FIRST,
        task_id="lane-b-step6-test-004",
    )

    decision = orchestrator.decide(task)
    payload = decision.to_dict()

    assert "research_method_recommendation" in payload
    assert "research_method_outcome" in payload
    assert payload["research_method_recommendation"]["recommendation_id"].startswith("mreq-")
    assert payload["research_method_outcome"]["outcome_id"].startswith("mout-")
