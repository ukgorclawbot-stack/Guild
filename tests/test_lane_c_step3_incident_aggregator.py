"""
Lane C Step-3 Tests: Incident Aggregation and Feedback

Tests for incident pattern aggregation and feedback generation.
Validates:
- Pattern aggregation across time windows
- Severity distribution calculation
- Root cause hypothesis generation
- Policy adjustment recommendations
- Feedback severity scoring
- Manual review decision logic
"""

import pytest
from datetime import datetime, timezone, timedelta
from uaf.incident_aggregator import (
    IncidentAggregator,
    IncidentAggregationFeedback,
    RootCauseHypothesis,
    PolicyAdjustment,
    get_incident_aggregator,
)


class TestRootCauseHypothesis:
    """Tests for RootCauseHypothesis dataclass."""

    def test_hypothesis_to_dict(self):
        """Validate hypothesis serialization."""
        hyp = RootCauseHypothesis(
            hypothesis_id="hyp-abc123",
            hypothesis_text="Test hypothesis text",
            supporting_patterns=["pat-001", "pat-002"],
            likelihood_score=0.892,
            evidence_count=5,
        )

        result = hyp.to_dict()
        assert result["hypothesis_id"] == "hyp-abc123"
        assert result["hypothesis_text"] == "Test hypothesis text"
        assert result["supporting_patterns"] == ["pat-001", "pat-002"]
        assert result["likelihood_score"] == 0.892
        assert result["evidence_count"] == 5


class TestPolicyAdjustment:
    """Tests for PolicyAdjustment dataclass."""

    def test_adjustment_to_dict(self):
        """Validate adjustment serialization."""
        adj = PolicyAdjustment(
            adjustment_id="adj-def456",
            adjustment_type="confidence_threshold_decrease",
            target_policy_field="min_confidence",
            current_value=0.75,
            proposed_value=0.70,
            rationale="Decrease to prevent routing delays",
            expected_impact="reduce_incidents",
        )

        result = adj.to_dict()
        assert result["adjustment_id"] == "adj-def456"
        assert result["adjustment_type"] == "confidence_threshold_decrease"
        assert result["current_value"] == 0.75
        assert result["proposed_value"] == 0.70
        assert result["expected_impact"] == "reduce_incidents"


class TestIncidentAggregationFeedback:
    """Tests for IncidentAggregationFeedback dataclass."""

    def test_feedback_to_dict_complete(self):
        """Validate feedback serialization with all fields."""
        feedback = IncidentAggregationFeedback(
            schema_version=1,
            aggregation_id="agg-test123",
            aggregation_window_start="2026-03-07T08:00:00Z",
            aggregation_window_end="2026-03-07T16:00:00Z",
            incident_patterns=["pat-001"],
            total_incident_count=100,
            severity_distribution={"critical": 20, "high": 40, "medium": 30, "low": 10},
            root_cause_hypotheses=[
                RootCauseHypothesis(
                    hypothesis_id="hyp-001",
                    hypothesis_text="Root cause test",
                    supporting_patterns=["pat-001"],
                    likelihood_score=0.85,
                    evidence_count=3,
                )
            ],
            feedback_severity=0.72,
            recommended_policy_adjustments=[],
            confidence_in_recommendations=0.80,
            requires_manual_review=True,
            aggregated_at_utc="2026-03-07T16:30:00Z",
            linked_policy_decision_ids=["dec-001"],
        )

        result = feedback.to_dict()
        assert result["schema_version"] == 1
        assert result["aggregation_id"] == "agg-test123"
        assert result["total_incident_count"] == 100
        assert result["requires_manual_review"] is True
        assert len(result["root_cause_hypotheses"]) == 1


class TestSeverityCategorization:
    """Tests for severity categorization."""

    def test_categorize_severity_critical(self):
        """Validate critical severity categorization."""
        aggregator = IncidentAggregator()
        assert aggregator._categorize_severity(0.95) == "critical"
        assert aggregator._categorize_severity(0.80) == "critical"

    def test_categorize_severity_high(self):
        """Validate high severity categorization."""
        aggregator = IncidentAggregator()
        assert aggregator._categorize_severity(0.78) == "high"
        assert aggregator._categorize_severity(0.60) == "high"

    def test_categorize_severity_medium(self):
        """Validate medium severity categorization."""
        aggregator = IncidentAggregator()
        assert aggregator._categorize_severity(0.58) == "medium"
        assert aggregator._categorize_severity(0.40) == "medium"

    def test_categorize_severity_low(self):
        """Validate low severity categorization."""
        aggregator = IncidentAggregator()
        assert aggregator._categorize_severity(0.38) == "low"
        assert aggregator._categorize_severity(0.05) == "low"


class TestRootCauseGeneration:
    """Tests for root cause hypothesis generation."""

    def test_generate_hypotheses_threshold_breach(self):
        """Validate hypothesis generation for threshold breach pattern."""
        aggregator = IncidentAggregator()
        now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

        patterns = [
            {
                "pattern_id": "pat-001",
                "pattern_type": "threshold_breach",
                "severity_score": 0.85,
                "incident_count": 100,
            },
            {
                "pattern_id": "pat-002",
                "pattern_type": "cascading_failure",
                "severity_score": 0.72,
                "incident_count": 80,
            },
        ]

        hypotheses = aggregator._generate_root_cause_hypotheses(patterns, now)

        assert len(hypotheses) > 0
        assert any("threshold" in h.hypothesis_text.lower() for h in hypotheses)

    def test_generate_hypotheses_resource_exhaustion(self):
        """Validate hypothesis generation for resource exhaustion."""
        aggregator = IncidentAggregator()
        now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

        patterns = [
            {
                "pattern_id": "pat-001",
                "pattern_type": "timeout_spike",
                "severity_score": 0.78,
                "incident_count": 45,
            },
            {
                "pattern_id": "pat-002",
                "pattern_type": "cascading_failure",
                "severity_score": 0.82,
                "incident_count": 60,
            },
        ]

        hypotheses = aggregator._generate_root_cause_hypotheses(patterns, now)

        assert len(hypotheses) > 0
        assert any("resource" in h.hypothesis_text.lower() for h in hypotheses)

    def test_generate_hypotheses_retry_amplification(self):
        """Validate hypothesis generation for retry amplification."""
        aggregator = IncidentAggregator()
        now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

        patterns = [
            {
                "pattern_id": "pat-001",
                "pattern_type": "retry_loop",
                "severity_score": 0.65,
                "incident_count": 50,
            },
            {
                "pattern_id": "pat-002",
                "pattern_type": "cascading_failure",
                "severity_score": 0.80,
                "incident_count": 75,
            },
        ]

        hypotheses = aggregator._generate_root_cause_hypotheses(patterns, now)

        assert len(hypotheses) > 0
        assert any("retry" in h.hypothesis_text.lower() for h in hypotheses)

    def test_hypotheses_sorted_by_likelihood(self):
        """Validate hypotheses are sorted by likelihood (descending)."""
        aggregator = IncidentAggregator()
        now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

        patterns = [
            {
                "pattern_id": "pat-001",
                "pattern_type": "threshold_breach",
                "severity_score": 0.85,
                "incident_count": 100,
            },
            {
                "pattern_id": "pat-002",
                "pattern_type": "timeout_spike",
                "severity_score": 0.78,
                "incident_count": 45,
            },
            {
                "pattern_id": "pat-003",
                "pattern_type": "cascading_failure",
                "severity_score": 0.72,
                "incident_count": 30,
            },
        ]

        hypotheses = aggregator._generate_root_cause_hypotheses(patterns, now)

        for i in range(len(hypotheses) - 1):
            assert hypotheses[i].likelihood_score >= hypotheses[i + 1].likelihood_score


class TestPolicyAdjustmentGeneration:
    """Tests for policy adjustment recommendations."""

    def test_generate_adjustments_threshold_decrease(self):
        """Validate threshold decrease adjustment recommendation."""
        aggregator = IncidentAggregator()
        now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

        patterns = [
            {
                "pattern_id": "pat-001",
                "pattern_type": "threshold_breach",
                "severity_score": 0.85,
            }
        ]

        hypotheses = aggregator._generate_root_cause_hypotheses(patterns, now)
        adjustments = aggregator._generate_policy_adjustments(patterns, hypotheses, now)

        assert len(adjustments) > 0
        assert any(a.adjustment_type == "confidence_threshold_decrease" for a in adjustments)

    def test_generate_adjustments_resource_allocation(self):
        """Validate resource allocation adjustment recommendation."""
        aggregator = IncidentAggregator()
        now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

        # Need timeout_spike + cascading to trigger resource exhaustion hypothesis
        patterns = [
            {
                "pattern_id": "pat-001",
                "pattern_type": "timeout_spike",
                "severity_score": 0.78,
            },
            {
                "pattern_id": "pat-002",
                "pattern_type": "cascading_failure",
                "severity_score": 0.82,
            }
        ]

        hypotheses = aggregator._generate_root_cause_hypotheses(patterns, now)
        adjustments = aggregator._generate_policy_adjustments(patterns, hypotheses, now)

        assert len(adjustments) > 0
        assert any(a.adjustment_type == "resource_allocation_adjustment" for a in adjustments)

    def test_generate_adjustments_timeout_increase(self):
        """Validate timeout increase adjustment recommendation."""
        aggregator = IncidentAggregator()
        now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

        patterns = [
            {
                "pattern_id": "pat-001",
                "pattern_type": "timeout_spike",
                "severity_score": 0.78,
            }
        ]

        hypotheses = aggregator._generate_root_cause_hypotheses(patterns, now)
        adjustments = aggregator._generate_policy_adjustments(patterns, hypotheses, now)

        assert len(adjustments) > 0
        assert any(a.adjustment_type == "timeout_value_adjustment" for a in adjustments)


class TestPatternAggregation:
    """Tests for pattern aggregation."""

    def test_aggregate_patterns_basic(self):
        """Validate basic pattern aggregation."""
        aggregator = IncidentAggregator()

        patterns = [
            {
                "pattern_id": "pat-001",
                "pattern_type": "threshold_breach",
                "severity_score": 0.85,
                "incident_count": 100,
            }
        ]

        window_start = "2026-03-07T08:00:00Z"
        window_end = "2026-03-07T16:00:00Z"

        feedback = aggregator.aggregate_patterns(patterns, window_start, window_end)

        assert feedback.aggregation_id.startswith("agg-")
        assert feedback.total_incident_count == 100
        assert feedback.aggregation_window_start == window_start
        assert feedback.aggregation_window_end == window_end

    def test_aggregate_patterns_severity_distribution(self):
        """Validate severity distribution calculation."""
        aggregator = IncidentAggregator()

        patterns = [
            {
                "pattern_id": "pat-001",
                "pattern_type": "threshold_breach",
                "severity_score": 0.95,  # critical
                "incident_count": 30,
            },
            {
                "pattern_id": "pat-002",
                "pattern_type": "retry_loop",
                "severity_score": 0.65,  # high
                "incident_count": 50,
            },
            {
                "pattern_id": "pat-003",
                "pattern_type": "timeout_spike",
                "severity_score": 0.35,  # low
                "incident_count": 20,
            },
        ]

        feedback = aggregator.aggregate_patterns(
            patterns,
            "2026-03-07T08:00:00Z",
            "2026-03-07T16:00:00Z",
        )

        assert feedback.total_incident_count == 100
        assert feedback.severity_distribution["critical"] == 30
        assert feedback.severity_distribution["high"] == 50
        assert feedback.severity_distribution["low"] == 20
        assert feedback.severity_distribution["medium"] == 0

    def test_aggregate_patterns_manual_review_decision_critical(self):
        """Validate manual review flag with critical incidents."""
        aggregator = IncidentAggregator()

        patterns = [
            {
                "pattern_id": "pat-001",
                "pattern_type": "threshold_breach",
                "severity_score": 0.95,  # critical
                "incident_count": 10,
            }
        ]

        feedback = aggregator.aggregate_patterns(
            patterns,
            "2026-03-07T08:00:00Z",
            "2026-03-07T16:00:00Z",
        )

        assert feedback.requires_manual_review is True

    def test_aggregate_patterns_manual_review_decision_high_count(self):
        """Validate manual review flag with high incident count."""
        aggregator = IncidentAggregator()

        patterns = [
            {
                "pattern_id": "pat-001",
                "pattern_type": "threshold_breach",
                "severity_score": 0.65,  # high, not critical
                "incident_count": 550,  # > 500
            }
        ]

        feedback = aggregator.aggregate_patterns(
            patterns,
            "2026-03-07T08:00:00Z",
            "2026-03-07T16:00:00Z",
        )

        assert feedback.requires_manual_review is True

    def test_aggregate_patterns_no_manual_review(self):
        """Validate manual review not required for low severity."""
        aggregator = IncidentAggregator()

        patterns = [
            {
                "pattern_id": "pat-001",
                "pattern_type": "timeout_spike",
                "severity_score": 0.35,  # low
                "incident_count": 20,  # < 500
            }
        ]

        feedback = aggregator.aggregate_patterns(
            patterns,
            "2026-03-07T08:00:00Z",
            "2026-03-07T16:00:00Z",
        )

        assert feedback.requires_manual_review is False

    def test_aggregate_patterns_includes_hypotheses_and_adjustments(self):
        """Validate aggregation includes generated hypotheses and adjustments."""
        aggregator = IncidentAggregator()

        patterns = [
            {
                "pattern_id": "pat-001",
                "pattern_type": "threshold_breach",
                "severity_score": 0.85,
                "incident_count": 100,
            },
            {
                "pattern_id": "pat-002",
                "pattern_type": "cascading_failure",
                "severity_score": 0.72,
                "incident_count": 80,
            },
        ]

        feedback = aggregator.aggregate_patterns(
            patterns,
            "2026-03-07T08:00:00Z",
            "2026-03-07T16:00:00Z",
        )

        assert len(feedback.root_cause_hypotheses) > 0
        assert len(feedback.recommended_policy_adjustments) > 0
        assert feedback.feedback_severity > 0
        assert feedback.confidence_in_recommendations > 0

    def test_aggregate_patterns_feedback_to_dict(self):
        """Validate feedback serialization."""
        aggregator = IncidentAggregator()

        patterns = [
            {
                "pattern_id": "pat-001",
                "pattern_type": "threshold_breach",
                "severity_score": 0.85,
                "incident_count": 100,
            }
        ]

        feedback = aggregator.aggregate_patterns(
            patterns,
            "2026-03-07T08:00:00Z",
            "2026-03-07T16:00:00Z",
        )

        result = feedback.to_dict()
        assert result["schema_version"] == 1
        assert result["total_incident_count"] == 100
        assert result["aggregation_window_utc"]["start_time"] == "2026-03-07T08:00:00Z"
        assert "root_cause_hypotheses" in result
        assert "recommended_policy_adjustments" in result

    def test_aggregate_patterns_raises_on_empty(self):
        """Validate aggregation raises error on empty pattern list."""
        aggregator = IncidentAggregator()

        with pytest.raises(ValueError):
            aggregator.aggregate_patterns(
                [],
                "2026-03-07T08:00:00Z",
                "2026-03-07T16:00:00Z",
            )


class TestTimeRangeRetrieval:
    """Tests for aggregation time range retrieval."""

    def test_get_aggregations_by_time_range_overlap(self):
        """Validate retrieval of aggregations within time range."""
        aggregator = IncidentAggregator()

        # Add aggregation from 08:00 to 16:00
        patterns = [
            {
                "pattern_id": "pat-001",
                "pattern_type": "threshold_breach",
                "severity_score": 0.85,
                "incident_count": 100,
            }
        ]
        aggregator.aggregate_patterns(
            patterns,
            "2026-03-07T08:00:00Z",
            "2026-03-07T16:00:00Z",
        )

        # Query range 12:00 to 18:00 (overlaps with 08:00-16:00)
        result = aggregator.get_aggregations_by_time_range(
            "2026-03-07T12:00:00Z",
            "2026-03-07T18:00:00Z",
        )

        assert len(result) == 1

    def test_get_aggregations_by_time_range_no_overlap(self):
        """Validate no retrieval when no time range overlap."""
        aggregator = IncidentAggregator()

        patterns = [
            {
                "pattern_id": "pat-001",
                "pattern_type": "threshold_breach",
                "severity_score": 0.85,
                "incident_count": 100,
            }
        ]
        aggregator.aggregate_patterns(
            patterns,
            "2026-03-07T08:00:00Z",
            "2026-03-07T10:00:00Z",
        )

        # Query range 12:00 to 18:00 (no overlap with 08:00-10:00)
        result = aggregator.get_aggregations_by_time_range(
            "2026-03-07T12:00:00Z",
            "2026-03-07T18:00:00Z",
        )

        assert len(result) == 0


class TestIncidentAggregatorSingleton:
    """Tests for IncidentAggregator singleton pattern."""

    def test_get_aggregator_returns_singleton(self):
        """Validate get_incident_aggregator returns same instance."""
        agg1 = get_incident_aggregator()
        agg2 = get_incident_aggregator()
        assert agg1 is agg2
