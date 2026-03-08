"""
Incident Aggregator - Lane C Step-3

Aggregates incident patterns and generates root cause hypotheses with feedback recommendations.
Consumes incident.pattern.extract.v1 payloads and produces incident.aggregation.feedback.v1 payloads.

Core functionality:
- Pattern aggregation across time windows
- Root cause hypothesis generation
- Severity distribution analysis
- Policy adjustment recommendations
- Feedback loop for reliability improvement
"""

import hashlib
from datetime import datetime, timezone
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Dict, Optional, Tuple, Any
from collections import defaultdict
from statistics import mean, median


class AdjustmentType(Enum):
    """Types of policy adjustments."""
    CONFIDENCE_THRESHOLD_INCREASE = "confidence_threshold_increase"
    CONFIDENCE_THRESHOLD_DECREASE = "confidence_threshold_decrease"
    RISK_CEILING_ADJUSTMENT = "risk_ceiling_adjustment"
    COST_LIMIT_ADJUSTMENT = "cost_limit_adjustment"
    TIMEOUT_VALUE_ADJUSTMENT = "timeout_value_adjustment"
    RETRY_LIMIT_ADJUSTMENT = "retry_limit_adjustment"
    RESOURCE_ALLOCATION_ADJUSTMENT = "resource_allocation_adjustment"


class ExpectedImpact(Enum):
    """Expected impact of policy adjustments."""
    REDUCE_INCIDENTS = "reduce_incidents"
    IMPROVE_LATENCY = "improve_latency"
    REDUCE_COST = "reduce_cost"
    INCREASE_THROUGHPUT = "increase_throughput"
    BALANCE_TRADEOFF = "balance_tradeoff"


@dataclass
class RootCauseHypothesis:
    """Root cause hypothesis with evidence."""
    hypothesis_id: str
    hypothesis_text: str
    supporting_patterns: List[str] = field(default_factory=list)
    likelihood_score: float = 0.0
    evidence_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "hypothesis_id": self.hypothesis_id,
            "hypothesis_text": self.hypothesis_text,
            "supporting_patterns": self.supporting_patterns,
            "likelihood_score": round(self.likelihood_score, 3),
            "evidence_count": self.evidence_count,
        }


@dataclass
class PolicyAdjustment:
    """Recommended policy adjustment."""
    adjustment_id: str
    adjustment_type: str
    target_policy_field: str
    current_value: Any
    proposed_value: Any
    rationale: str
    expected_impact: str

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "adjustment_id": self.adjustment_id,
            "adjustment_type": self.adjustment_type,
            "target_policy_field": self.target_policy_field,
            "current_value": self.current_value,
            "proposed_value": self.proposed_value,
            "rationale": self.rationale,
            "expected_impact": self.expected_impact,
        }


@dataclass
class IncidentAggregationFeedback:
    """
    Aggregated incident feedback with recommendations.
    
    Schema: runtime.incident_aggregation_feedback.v1
    """
    schema_version: int = 1
    aggregation_id: str = ""
    aggregation_window_start: str = ""
    aggregation_window_end: str = ""
    incident_patterns: List[str] = field(default_factory=list)
    total_incident_count: int = 0
    severity_distribution: Dict[str, int] = field(default_factory=lambda: {"critical": 0, "high": 0, "medium": 0, "low": 0})
    root_cause_hypotheses: List[RootCauseHypothesis] = field(default_factory=list)
    feedback_severity: float = 0.0
    recommended_policy_adjustments: List[PolicyAdjustment] = field(default_factory=list)
    confidence_in_recommendations: float = 0.0
    requires_manual_review: bool = False
    aggregated_at_utc: str = ""
    linked_policy_decision_ids: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "schema_version": self.schema_version,
            "aggregation_id": self.aggregation_id,
            "aggregation_window_utc": {
                "start_time": self.aggregation_window_start,
                "end_time": self.aggregation_window_end,
            },
            "incident_patterns": self.incident_patterns,
            "total_incident_count": self.total_incident_count,
            "severity_distribution": self.severity_distribution,
            "root_cause_hypotheses": [h.to_dict() for h in self.root_cause_hypotheses],
            "feedback_severity": round(self.feedback_severity, 3),
            "recommended_policy_adjustments": [a.to_dict() for a in self.recommended_policy_adjustments],
            "confidence_in_recommendations": round(self.confidence_in_recommendations, 3),
            "requires_manual_review": self.requires_manual_review,
            "aggregated_at_utc": self.aggregated_at_utc,
            "linked_policy_decision_ids": self.linked_policy_decision_ids,
        }


class IncidentAggregator:
    """
    Aggregates incident patterns and generates feedback recommendations.
    
    Process:
    1. Aggregate patterns by time window
    2. Calculate severity distribution
    3. Generate root cause hypotheses
    4. Recommend policy adjustments
    5. Emit feedback for governance feedback loop
    """

    def __init__(self):
        """Initialize aggregator with empty state."""
        self.aggregations: List[IncidentAggregationFeedback] = []
        self.pattern_cache: Dict[str, Dict[str, Any]] = {}

    @staticmethod
    def _generate_aggregation_id(
        pattern_ids: List[str],
        window_end: str
    ) -> str:
        """Generate deterministic aggregation ID."""
        context = f"agg:{','.join(sorted(pattern_ids))}:{window_end}"
        hash_digest = hashlib.sha256(context.encode()).hexdigest()
        return f"agg-{hash_digest[:16]}"

    @staticmethod
    def _generate_hypothesis_id(
        hypothesis_text: str,
        timestamp: str
    ) -> str:
        """Generate deterministic hypothesis ID."""
        context = f"hyp:{hypothesis_text}:{timestamp}"
        hash_digest = hashlib.sha256(context.encode()).hexdigest()
        return f"hyp-{hash_digest[:16]}"

    @staticmethod
    def _generate_adjustment_id(
        adjustment_type: str,
        target_field: str,
        timestamp: str
    ) -> str:
        """Generate deterministic adjustment ID."""
        context = f"adj:{adjustment_type}:{target_field}:{timestamp}"
        hash_digest = hashlib.sha256(context.encode()).hexdigest()
        return f"adj-{hash_digest[:16]}"

    def _categorize_severity(self, severity_score: float) -> str:
        """Categorize severity score into bucket."""
        if severity_score >= 0.8:
            return "critical"
        elif severity_score >= 0.6:
            return "high"
        elif severity_score >= 0.4:
            return "medium"
        else:
            return "low"

    def _generate_root_cause_hypotheses(
        self,
        patterns: List[Dict[str, Any]],
        now: str
    ) -> List[RootCauseHypothesis]:
        """
        Generate root cause hypotheses from pattern analysis.
        
        Strategies:
        - Threshold breach + latency spike = policy threshold adjustment
        - Retry loop + cascading = resource exhaustion or queue buildup
        - Timeout spike + cascading = downstream dependency issue
        """
        hypotheses = []
        pattern_types = [p.get("pattern_type") for p in patterns]

        # Hypothesis 1: Policy threshold adjustment
        if "threshold_breach" in pattern_types:
            high_confidence = any(p.get("pattern_type") == "threshold_breach" and p.get("severity_score", 0) > 0.7 for p in patterns)
            if high_confidence:
                hyp = RootCauseHypothesis(
                    hypothesis_id=self._generate_hypothesis_id(
                        "Recent policy threshold adjustment caused routing delays and cascading effects",
                        now
                    ),
                    hypothesis_text="Recent policy frontier decision raised thresholds, causing routing delays that cascaded through queue layer",
                    supporting_patterns=[p.get("pattern_id") for p in patterns if p.get("pattern_type") in ["threshold_breach", "cascading_failure"]],
                    likelihood_score=0.85,
                    evidence_count=len(patterns),
                )
                hypotheses.append(hyp)

        # Hypothesis 2: Resource exhaustion
        if "timeout_spike" in pattern_types and "cascading_failure" in pattern_types:
            hyp = RootCauseHypothesis(
                hypothesis_id=self._generate_hypothesis_id(
                    "Resource exhaustion in downstream dependency caused timeout spike",
                    now
                ),
                hypothesis_text="Resource exhaustion in downstream dependency (cache layer, database) created timeout spike propagation",
                supporting_patterns=[p.get("pattern_id") for p in patterns if p.get("pattern_type") in ["timeout_spike", "cascading_failure"]],
                likelihood_score=0.72,
                evidence_count=sum(1 for p in patterns if p.get("pattern_type") in ["timeout_spike", "cascading_failure"]),
            )
            hypotheses.append(hyp)

        # Hypothesis 3: Retry loop causing cascade
        if "retry_loop" in pattern_types and "cascading_failure" in pattern_types:
            hyp = RootCauseHypothesis(
                hypothesis_id=self._generate_hypothesis_id(
                    "Retry loop amplification creating cascading failure",
                    now
                ),
                hypothesis_text="Excessive retry attempts on specific work packets amplified into cascading failures through dependent systems",
                supporting_patterns=[p.get("pattern_id") for p in patterns if p.get("pattern_type") in ["retry_loop", "cascading_failure"]],
                likelihood_score=0.68,
                evidence_count=sum(1 for p in patterns if p.get("pattern_type") in ["retry_loop", "cascading_failure"]),
            )
            hypotheses.append(hyp)

        # Sort by likelihood descending
        hypotheses.sort(key=lambda h: h.likelihood_score, reverse=True)
        return hypotheses[:5]  # Top 5 hypotheses

    def _generate_policy_adjustments(
        self,
        patterns: List[Dict[str, Any]],
        hypotheses: List[RootCauseHypothesis],
        now: str
    ) -> List[PolicyAdjustment]:
        """Generate recommended policy adjustments based on patterns and hypotheses."""
        adjustments = []

        # If threshold breach is top hypothesis, recommend threshold decrease
        if hypotheses and hypotheses[0].hypothesis_text.find("threshold") >= 0:
            adj = PolicyAdjustment(
                adjustment_id=self._generate_adjustment_id("confidence_threshold_decrease", "min_confidence", now),
                adjustment_type=AdjustmentType.CONFIDENCE_THRESHOLD_DECREASE.value,
                target_policy_field="min_confidence",
                current_value=0.75,
                proposed_value=0.70,
                rationale="Decrease threshold to prevent routing delays; recent policy frontier decision raised thresholds causing cascade",
                expected_impact=ExpectedImpact.REDUCE_INCIDENTS.value,
            )
            adjustments.append(adj)

        # If resource exhaustion is mentioned, recommend resource allocation
        if any("resource" in h.hypothesis_text.lower() for h in hypotheses):
            adj = PolicyAdjustment(
                adjustment_id=self._generate_adjustment_id("resource_allocation_adjustment", "cache_layer_capacity_mb", now),
                adjustment_type=AdjustmentType.RESOURCE_ALLOCATION_ADJUSTMENT.value,
                target_policy_field="cache_layer_capacity_mb",
                current_value=2048,
                proposed_value=4096,
                rationale="Double cache capacity to prevent resource exhaustion and timeout propagation during peak load",
                expected_impact=ExpectedImpact.IMPROVE_LATENCY.value,
            )
            adjustments.append(adj)

        # If timeout spike detected, recommend timeout adjustment
        if any(p.get("pattern_type") == "timeout_spike" for p in patterns):
            adj = PolicyAdjustment(
                adjustment_id=self._generate_adjustment_id("timeout_value_adjustment", "routing_timeout_ms", now),
                adjustment_type=AdjustmentType.TIMEOUT_VALUE_ADJUSTMENT.value,
                target_policy_field="routing_timeout_ms",
                current_value=5000,
                proposed_value=8000,
                rationale="Increase timeout to accommodate latency spike from resource constraints",
                expected_impact=ExpectedImpact.REDUCE_INCIDENTS.value,
            )
            adjustments.append(adj)

        return adjustments[:5]  # Top 5 adjustments

    def aggregate_patterns(
        self,
        patterns: List[Dict[str, Any]],
        window_start: str,
        window_end: str
    ) -> IncidentAggregationFeedback:
        """
        Aggregate incident patterns and generate feedback.
        
        Args:
            patterns: List of incident pattern dictionaries
            window_start: Aggregation window start (ISO 8601)
            window_end: Aggregation window end (ISO 8601)
        
        Returns:
            IncidentAggregationFeedback with recommendations
        """
        if not patterns:
            raise ValueError("At least one pattern required for aggregation")

        pattern_ids = [p.get("pattern_id") for p in patterns]
        now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

        # Calculate severity distribution
        severity_dist = {"critical": 0, "high": 0, "medium": 0, "low": 0}
        total_incidents = 0
        for pattern in patterns:
            severity = pattern.get("severity_score", 0.0)
            category = self._categorize_severity(severity)
            count = pattern.get("incident_count", 0)
            severity_dist[category] += count
            total_incidents += count

        # Generate root cause hypotheses
        hypotheses = self._generate_root_cause_hypotheses(patterns, now)

        # Generate policy adjustments
        adjustments = self._generate_policy_adjustments(patterns, hypotheses, now)

        # Calculate feedback severity (weighted by incident count and max pattern severity)
        max_pattern_severity = max((p.get("severity_score", 0.0) for p in patterns), default=0.0)
        incident_count_weight = min(1.0, total_incidents / 1000.0)
        feedback_severity = (max_pattern_severity * 0.6) + (incident_count_weight * 0.4)

        # Determine if manual review needed (critical or high count incidents)
        requires_review = severity_dist["critical"] > 0 or total_incidents > 500

        # Calculate confidence
        avg_hypothesis_confidence = mean([h.likelihood_score for h in hypotheses]) if hypotheses else 0.5
        confidence = (avg_hypothesis_confidence * 0.7) + (0.3 * (total_incidents / max(total_incidents, 100)))
        confidence = min(1.0, confidence)

        aggregation = IncidentAggregationFeedback(
            aggregation_id=self._generate_aggregation_id(pattern_ids, now),
            aggregation_window_start=window_start,
            aggregation_window_end=window_end,
            incident_patterns=pattern_ids,
            total_incident_count=total_incidents,
            severity_distribution=severity_dist,
            root_cause_hypotheses=hypotheses,
            feedback_severity=feedback_severity,
            recommended_policy_adjustments=adjustments,
            confidence_in_recommendations=confidence,
            requires_manual_review=requires_review,
            aggregated_at_utc=now,
        )

        self.aggregations.append(aggregation)
        return aggregation

    def get_aggregations_by_time_range(
        self,
        start: str,
        end: str
    ) -> List[IncidentAggregationFeedback]:
        """Get aggregations within time range."""
        result = []
        for agg in self.aggregations:
            agg_start = datetime.fromisoformat(agg.aggregation_window_start.replace("Z", "+00:00"))
            agg_end = datetime.fromisoformat(agg.aggregation_window_end.replace("Z", "+00:00"))
            range_start = datetime.fromisoformat(start.replace("Z", "+00:00"))
            range_end = datetime.fromisoformat(end.replace("Z", "+00:00"))

            if agg_start < range_end and agg_end > range_start:
                result.append(agg)

        return result


# Global singleton
_incident_aggregator: Optional[IncidentAggregator] = None


def get_incident_aggregator() -> IncidentAggregator:
    """Get or create global IncidentAggregator singleton."""
    global _incident_aggregator
    if _incident_aggregator is None:
        _incident_aggregator = IncidentAggregator()
    return _incident_aggregator
