"""
Lane B Step-5 Unit Tests: policy.frontier.effect.v1 dry-run generation

These tests validate post-deployment impact measurement payload generation.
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


def test_policy_frontier_effect_payload_present():
    """Decision envelope should include policy.frontier.effect.v1 dry-run payload."""
    orchestrator = PolicyOrchestrator()
    task = TaskMetadata(
        complexity=TaskComplexity.MEDIUM,
        profile=RoutingProfile.ECONOMY_FIRST,
        task_id="lane-b-step5-test-001",
    )

    decision = orchestrator.decide(task)

    assert decision.policy_frontier_effect is not None
    effect = decision.policy_frontier_effect
    assert effect["schema_version"] == 1
    assert effect["effect_id"].startswith("pfe-")
    assert effect["decision_id"].startswith("pfnd-")
    assert effect["policy_domain"] == "routing_selection"
    impact = effect["observed_impact"]
    assert impact["status"] in ("positive", "neutral", "negative", "unknown")
    assert "confidence_score_delta" in impact
    assert isinstance(effect["incident_delta"], dict)
    assert "pre_deployment_rate" in effect["incident_delta"]
    assert "post_deployment_rate" in effect["incident_delta"]
    assert "delta" in effect["incident_delta"]
    assert isinstance(effect["latency_delta"], dict)
    assert "pre_deployment_ms" in effect["latency_delta"]
    assert "post_deployment_ms" in effect["latency_delta"]
    assert "delta_ms" in effect["latency_delta"]
    assert isinstance(effect["policy_regression_detected"], bool)
    assert isinstance(effect["rollback_recommended"], bool)
    assert isinstance(effect["supporting_evidence"], list)


def test_policy_frontier_effect_metrics_bounds():
    """Policy frontier effect metrics should remain within reasonable bounds."""
    orchestrator = PolicyOrchestrator()
    task = TaskMetadata(
        complexity=TaskComplexity.HARD,
        profile=RoutingProfile.QUALITY_FIRST,
        task_id="lane-b-step5-test-002",
    )

    decision = orchestrator.decide(task)
    effect = decision.policy_frontier_effect

    incident = effect["incident_delta"]
    assert 0.0 <= incident["pre_deployment_rate"] <= 1.0
    assert 0.0 <= incident["post_deployment_rate"] <= 1.0
    assert -1.0 <= incident["delta"] <= 1.0

    latency = effect["latency_delta"]
    assert latency["pre_deployment_ms"] > 0
    assert latency["post_deployment_ms"] > 0

    impact = effect["observed_impact"]
    assert -1.0 <= impact.get("confidence_score_delta", 0) <= 1.0


def test_policy_frontier_effect_serialization():
    """Policy frontier effect should be properly serialized in to_dict()."""
    orchestrator = PolicyOrchestrator()
    task = TaskMetadata(
        complexity=TaskComplexity.SIMPLE,
        profile=RoutingProfile.DEADLINE_FIRST,
        task_id="lane-b-step5-test-003",
    )

    decision = orchestrator.decide(task)
    payload = decision.to_dict()

    assert "policy_frontier_effect" in payload
    effect = payload["policy_frontier_effect"]
    assert effect["effect_id"].startswith("pfe-")
    assert effect["measurement_window_minutes"] == 120
    assert isinstance(effect["supporting_evidence"], list)
