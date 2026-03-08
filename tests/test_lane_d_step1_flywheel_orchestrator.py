"""
Lane D Step-1 Tests: Reliability Flywheel Closure

Tests for flywheel cycle orchestration and impact measurement.
Validates:
- Policy adjustment application
- Impact metrics calculation
- Cycle effectiveness scoring
- Next cycle recommendations
- Governance approval decision logic
"""

import pytest
from datetime import datetime, timezone
from uaf.flywheel_orchestrator import (
    FlywheelOrchestrator,
    ReliabilityFlywheelClosure,
    PolicyUpdate,
    IncidentFeedbackApplied,
    UpdateImpactMetrics,
    NextCycleRecommendation,
    get_flywheel_orchestrator,
    RecommendationType,
    DeferralReason,
)


class TestPolicyUpdate:
    """Tests for PolicyUpdate dataclass."""

    def test_policy_update_to_dict(self):
        """Validate policy update serialization."""
        update = PolicyUpdate(
            policy_field="min_confidence",
            old_value=0.75,
            new_value=0.70,
            adjustment_id="adj-abc123",
            updated_at_utc="2026-03-07T16:35:00Z",
        )

        result = update.to_dict()
        assert result["policy_field"] == "min_confidence"
        assert result["old_value"] == 0.75
        assert result["new_value"] == 0.70


class TestIncidentFeedbackApplied:
    """Tests for IncidentFeedbackApplied dataclass."""

    def test_feedback_applied_to_dict_with_deferral(self):
        """Validate serialization with deferrals."""
        feedback = IncidentFeedbackApplied(
            adjustments_applied_count=2,
            adjustments_deferred_count=1,
            applied_adjustment_ids=["adj-001", "adj-002"],
            deferral_reason=DeferralReason.MANUAL_REVIEW_REQUIRED.value,
        )

        result = feedback.to_dict()
        assert result["adjustments_applied_count"] == 2
        assert result["adjustments_deferred_count"] == 1
        assert result["deferral_reason"] == "manual_review_required"

    def test_feedback_applied_excludes_none_deferral_reason(self):
        """Validate None deferral reason excluded from serialization."""
        feedback = IncidentFeedbackApplied(
            adjustments_applied_count=3,
            adjustments_deferred_count=0,
            applied_adjustment_ids=["adj-001", "adj-002", "adj-003"],
        )

        result = feedback.to_dict()
        assert "deferral_reason" not in result


class TestUpdateImpactMetrics:
    """Tests for UpdateImpactMetrics dataclass."""

    def test_metrics_to_dict(self):
        """Validate metrics serialization."""
        metrics = UpdateImpactMetrics(
            baseline_incident_rate=0.085,
            post_update_incident_rate=0.042,
            incident_reduction_percent=50.6,
            latency_improvement_percent=34.2,
            throughput_improvement_percent=28.5,
            measurement_window_minutes=60,
        )

        result = metrics.to_dict()
        assert result["baseline_incident_rate"] == 0.085
        assert result["post_update_incident_rate"] == 0.042
        assert result["incident_reduction_percent"] == 50.6


class TestIncidentReductionCalculation:
    """Tests for incident reduction percentage calculation."""

    def test_calculate_incident_reduction_50_percent(self):
        """Validate 50% reduction calculation."""
        orchestrator = FlywheelOrchestrator()
        reduction = orchestrator._calculate_incident_reduction(0.10, 0.05)
        assert reduction == 50.0

    def test_calculate_incident_reduction_zero_baseline(self):
        """Validate zero reduction when baseline is zero."""
        orchestrator = FlywheelOrchestrator()
        reduction = orchestrator._calculate_incident_reduction(0.0, 0.0)
        assert reduction == 0.0

    def test_calculate_incident_reduction_negative(self):
        """Validate negative reduction when incident rate increases."""
        orchestrator = FlywheelOrchestrator()
        reduction = orchestrator._calculate_incident_reduction(0.05, 0.10)
        assert reduction == -100.0

    def test_calculate_incident_reduction_partial(self):
        """Validate partial reduction calculation."""
        orchestrator = FlywheelOrchestrator()
        reduction = orchestrator._calculate_incident_reduction(0.20, 0.15)
        assert abs(reduction - 25.0) < 0.01  # Allow small floating point error


class TestCycleEffectivenessCalculation:
    """Tests for cycle effectiveness scoring."""

    def test_effectiveness_high_reduction_multiple_adjustments(self):
        """Validate high effectiveness with good reduction and adjustments."""
        orchestrator = FlywheelOrchestrator()
        effectiveness = orchestrator._determine_cycle_effectiveness(
            incident_reduction=60.0,  # 60% reduction
            adjustments_applied=3
        )
        assert effectiveness > 0.8

    def test_effectiveness_moderate_reduction(self):
        """Validate moderate effectiveness."""
        orchestrator = FlywheelOrchestrator()
        effectiveness = orchestrator._determine_cycle_effectiveness(
            incident_reduction=30.0,  # 30% reduction
            adjustments_applied=2
        )
        assert 0.5 < effectiveness < 0.8

    def test_effectiveness_low_reduction(self):
        """Validate low effectiveness with minimal reduction."""
        orchestrator = FlywheelOrchestrator()
        effectiveness = orchestrator._determine_cycle_effectiveness(
            incident_reduction=5.0,  # 5% reduction
            adjustments_applied=1
        )
        assert effectiveness < 0.5

    def test_effectiveness_capped_at_one(self):
        """Validate effectiveness capped at 1.0."""
        orchestrator = FlywheelOrchestrator()
        effectiveness = orchestrator._determine_cycle_effectiveness(
            incident_reduction=100.0,  # 100% reduction
            adjustments_applied=10
        )
        assert effectiveness <= 1.0


class TestNextCycleRecommendation:
    """Tests for next cycle recommendation generation."""

    def test_recommend_continue_high_effectiveness(self):
        """Validate continue recommendation for high effectiveness."""
        orchestrator = FlywheelOrchestrator()
        recommendation = orchestrator._generate_next_recommendation(
            effectiveness=0.85,
            incident_reduction=60.0,
            adjustments_deferred=0
        )
        assert recommendation.recommendation_type == RecommendationType.CONTINUE_CYCLE.value

    def test_recommend_moderate_effectiveness(self):
        """Validate continue recommendation for moderate effectiveness."""
        orchestrator = FlywheelOrchestrator()
        recommendation = orchestrator._generate_next_recommendation(
            effectiveness=0.65,
            incident_reduction=35.0,
            adjustments_deferred=0
        )
        assert recommendation.recommendation_type == RecommendationType.CONTINUE_CYCLE.value

    def test_recommend_decrease_aggressiveness(self):
        """Validate decrease aggressiveness recommendation."""
        orchestrator = FlywheelOrchestrator()
        recommendation = orchestrator._generate_next_recommendation(
            effectiveness=0.45,
            incident_reduction=10.0,
            adjustments_deferred=0
        )
        assert recommendation.recommendation_type == RecommendationType.DECREASE_ADJUSTMENT_AGGRESSIVENESS.value

    def test_recommend_pause_investigation(self):
        """Validate pause and investigate recommendation."""
        orchestrator = FlywheelOrchestrator()
        recommendation = orchestrator._generate_next_recommendation(
            effectiveness=0.15,
            incident_reduction=2.0,
            adjustments_deferred=0
        )
        assert recommendation.recommendation_type == RecommendationType.PAUSE_AND_INVESTIGATE.value

    def test_recommend_rollback(self):
        """Validate rollback recommendation for negative impact."""
        orchestrator = FlywheelOrchestrator()
        recommendation = orchestrator._generate_next_recommendation(
            effectiveness=0.05,
            incident_reduction=-15.0,
            adjustments_deferred=0
        )
        assert recommendation.recommendation_type == RecommendationType.ROLLBACK_LAST_UPDATE.value


class TestFlywheelCycleClosure:
    """Tests for complete flywheel cycle closure."""

    def test_apply_feedback_and_close_cycle_basic(self):
        """Validate basic cycle closure with policy application."""
        orchestrator = FlywheelOrchestrator()

        adjustments = [
            {
                "adjustment_id": "adj-001",
                "target_policy_field": "min_confidence",
                "current_value": 0.75,
                "proposed_value": 0.70,
            }
        ]

        cycle = orchestrator.apply_feedback_and_close_cycle(
            aggregation_id="agg-test123",
            adjustments_to_apply=adjustments,
            baseline_incident_rate=0.10,
            post_update_incident_rate=0.05,
        )

        assert cycle.flywheel_id.startswith("fly-")
        assert cycle.cycle_number == 1
        assert len(cycle.policies_updated) == 1
        assert cycle.incident_feedback_applied.adjustments_applied_count == 1
        assert cycle.cycle_effectiveness > 0

    def test_apply_feedback_with_deferred_adjustments(self):
        """Validate cycle closure with deferred adjustments."""
        orchestrator = FlywheelOrchestrator()

        adjustments = [
            {
                "adjustment_id": "adj-001",
                "target_policy_field": "min_confidence",
                "current_value": 0.75,
                "proposed_value": 0.70,
            }
        ]

        deferred = [
            {
                "adjustment_id": "adj-002",
                "target_policy_field": "cache_layer_capacity_mb",
                "current_value": 2048,
                "proposed_value": 4096,
            }
        ]

        cycle = orchestrator.apply_feedback_and_close_cycle(
            aggregation_id="agg-test123",
            adjustments_to_apply=adjustments,
            baseline_incident_rate=0.10,
            post_update_incident_rate=0.05,
            deferred_adjustments=deferred,
        )

        assert cycle.incident_feedback_applied.adjustments_deferred_count == 1
        assert cycle.incident_feedback_applied.deferral_reason == "manual_review_required"

    def test_apply_feedback_governance_approval_low_effectiveness(self):
        """Validate governance approval flag for low effectiveness."""
        orchestrator = FlywheelOrchestrator()

        adjustments = [
            {
                "adjustment_id": "adj-001",
                "target_policy_field": "min_confidence",
                "current_value": 0.75,
                "proposed_value": 0.70,
            }
        ]

        cycle = orchestrator.apply_feedback_and_close_cycle(
            aggregation_id="agg-test123",
            adjustments_to_apply=adjustments,
            baseline_incident_rate=0.10,
            post_update_incident_rate=0.095,  # Minimal reduction
        )

        assert cycle.governance_approval_required is True

    def test_apply_feedback_governance_approval_negative_impact(self):
        """Validate governance approval flag for negative impact."""
        orchestrator = FlywheelOrchestrator()

        adjustments = [
            {
                "adjustment_id": "adj-001",
                "target_policy_field": "min_confidence",
                "current_value": 0.75,
                "proposed_value": 0.70,
            }
        ]

        cycle = orchestrator.apply_feedback_and_close_cycle(
            aggregation_id="agg-test123",
            adjustments_to_apply=adjustments,
            baseline_incident_rate=0.10,
            post_update_incident_rate=0.12,  # Negative impact
        )

        assert cycle.governance_approval_required is True

    def test_apply_feedback_updates_policy_store(self):
        """Validate policy store is updated with new values."""
        orchestrator = FlywheelOrchestrator()

        adjustments = [
            {
                "adjustment_id": "adj-001",
                "target_policy_field": "min_confidence",
                "current_value": 0.75,
                "proposed_value": 0.70,
            },
            {
                "adjustment_id": "adj-002",
                "target_policy_field": "timeout_ms",
                "current_value": 5000,
                "proposed_value": 8000,
            }
        ]

        cycle = orchestrator.apply_feedback_and_close_cycle(
            aggregation_id="agg-test123",
            adjustments_to_apply=adjustments,
            baseline_incident_rate=0.10,
            post_update_incident_rate=0.05,
        )

        assert orchestrator.policy_store.get("min_confidence") == 0.70
        assert orchestrator.policy_store.get("timeout_ms") == 8000

    def test_flywheel_cycle_to_dict(self):
        """Validate cycle serialization."""
        orchestrator = FlywheelOrchestrator()

        adjustments = [
            {
                "adjustment_id": "adj-001",
                "target_policy_field": "min_confidence",
                "current_value": 0.75,
                "proposed_value": 0.70,
            }
        ]

        cycle = orchestrator.apply_feedback_and_close_cycle(
            aggregation_id="agg-test123",
            adjustments_to_apply=adjustments,
            baseline_incident_rate=0.10,
            post_update_incident_rate=0.05,
        )

        result = cycle.to_dict()
        assert result["schema_version"] == 1
        assert result["cycle_number"] == 1
        assert len(result["policies_updated"]) == 1
        assert "next_cycle_recommendation" in result

    def test_multiple_cycles_independent(self):
        """Validate multiple cycles are independent."""
        orchestrator = FlywheelOrchestrator()

        for i in range(3):
            adjustments = [
                {
                    "adjustment_id": f"adj-{i}",
                    "target_policy_field": "test_field",
                    "current_value": i,
                    "proposed_value": i + 1,
                }
            ]

            cycle = orchestrator.apply_feedback_and_close_cycle(
                aggregation_id=f"agg-test{i}",
                adjustments_to_apply=adjustments,
                baseline_incident_rate=0.10,
                post_update_incident_rate=0.05,
            )

            assert cycle.cycle_number == i + 1

        assert len(orchestrator.cycles) == 3


class TestCycleRetrieval:
    """Tests for cycle retrieval operations."""

    def test_get_cycle_by_number(self):
        """Validate retrieval of specific cycle."""
        orchestrator = FlywheelOrchestrator()

        for i in range(2):
            adjustments = [
                {
                    "adjustment_id": f"adj-{i}",
                    "target_policy_field": "test",
                    "current_value": 0,
                    "proposed_value": 1,
                }
            ]
            orchestrator.apply_feedback_and_close_cycle(
                aggregation_id=f"agg-{i}",
                adjustments_to_apply=adjustments,
                baseline_incident_rate=0.10,
                post_update_incident_rate=0.05,
            )

        cycle1 = orchestrator.get_cycle_by_number(1)
        assert cycle1 is not None
        assert cycle1.cycle_number == 1

        cycle2 = orchestrator.get_cycle_by_number(2)
        assert cycle2 is not None
        assert cycle2.cycle_number == 2

    def test_get_all_cycles(self):
        """Validate retrieval of all cycles."""
        orchestrator = FlywheelOrchestrator()

        for i in range(3):
            adjustments = [
                {
                    "adjustment_id": f"adj-{i}",
                    "target_policy_field": "test",
                    "current_value": 0,
                    "proposed_value": 1,
                }
            ]
            orchestrator.apply_feedback_and_close_cycle(
                aggregation_id=f"agg-{i}",
                adjustments_to_apply=adjustments,
                baseline_incident_rate=0.10,
                post_update_incident_rate=0.05,
            )

        all_cycles = orchestrator.get_all_cycles()
        assert len(all_cycles) == 3

    def test_get_effectiveness_trend(self):
        """Validate effectiveness trend retrieval."""
        orchestrator = FlywheelOrchestrator()

        reductions = [50.0, 35.0, 20.0]
        for i, reduction in enumerate(reductions):
            adjustments = [
                {
                    "adjustment_id": f"adj-{i}",
                    "target_policy_field": "test",
                    "current_value": 0,
                    "proposed_value": 1,
                }
            ]
            post_rate = 0.10 * (1.0 - reduction / 100.0)
            orchestrator.apply_feedback_and_close_cycle(
                aggregation_id=f"agg-{i}",
                adjustments_to_apply=adjustments,
                baseline_incident_rate=0.10,
                post_update_incident_rate=post_rate,
            )

        trend = orchestrator.get_effectiveness_trend()
        assert len(trend) == 3
        # First cycle should be most effective (highest reduction)
        assert trend[0][1] > trend[2][1]


class TestFlywheelOrchestratorSingleton:
    """Tests for FlywheelOrchestrator singleton pattern."""

    def test_get_orchestrator_returns_singleton(self):
        """Validate get_flywheel_orchestrator returns same instance."""
        orch1 = get_flywheel_orchestrator()
        orch2 = get_flywheel_orchestrator()
        assert orch1 is orch2
