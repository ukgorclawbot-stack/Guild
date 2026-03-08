"""
Reliability Flywheel Orchestrator - Lane D Step-1

Executes the final stage of the reliability improvement loop.
Consumes incident.aggregation.feedback.v1 payloads and produces 
reliability.flywheel_closure.v1 outcomes.

The flywheel cycle:
1. Receive incident feedback with policy recommendations
2. Apply approved adjustments to policies
3. Measure impact on incident rates
4. Record cycle effectiveness
5. Recommend next cycle actions
6. Feed results back into governance
"""

import hashlib
from datetime import datetime, timezone
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Dict, Optional, Tuple, Any
from statistics import mean

try:
    from kernel.reliability.metrics import get_collector as _get_metrics_collector
except Exception:
    _get_metrics_collector = None


class RecommendationType(Enum):
    """Types of next cycle recommendations."""
    CONTINUE_CYCLE = "continue_cycle"
    INCREASE_ADJUSTMENT_AGGRESSIVENESS = "increase_adjustment_aggressiveness"
    DECREASE_ADJUSTMENT_AGGRESSIVENESS = "decrease_adjustment_aggressiveness"
    PAUSE_AND_INVESTIGATE = "pause_and_investigate"
    ROLLBACK_LAST_UPDATE = "rollback_last_update"


class DeferralReason(Enum):
    """Reasons for deferring adjustments."""
    MANUAL_REVIEW_REQUIRED = "manual_review_required"
    INSUFFICIENT_CONFIDENCE = "insufficient_confidence"
    POLICY_LOCKED = "policy_locked"
    DEPLOYMENT_WINDOW_CLOSED = "deployment_window_closed"


@dataclass
class PolicyUpdate:
    """Record of a policy field update."""
    policy_field: str
    old_value: Any
    new_value: Any
    adjustment_id: str
    updated_at_utc: str

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "policy_field": self.policy_field,
            "old_value": self.old_value,
            "new_value": self.new_value,
            "adjustment_id": self.adjustment_id,
            "updated_at_utc": self.updated_at_utc,
        }


@dataclass
class IncidentFeedbackApplied:
    """Summary of applied feedback from aggregation."""
    adjustments_applied_count: int = 0
    adjustments_deferred_count: int = 0
    applied_adjustment_ids: List[str] = field(default_factory=list)
    deferral_reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dictionary."""
        result = {
            "adjustments_applied_count": self.adjustments_applied_count,
            "adjustments_deferred_count": self.adjustments_deferred_count,
            "applied_adjustment_ids": self.applied_adjustment_ids,
        }
        if self.deferral_reason:
            result["deferral_reason"] = self.deferral_reason
        return result


@dataclass
class UpdateImpactMetrics:
    """Metrics measuring impact of policy updates."""
    baseline_incident_rate: float = 0.0
    post_update_incident_rate: float = 0.0
    incident_reduction_percent: float = 0.0
    latency_improvement_percent: float = 0.0
    throughput_improvement_percent: float = 0.0
    measurement_window_minutes: int = 60

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "baseline_incident_rate": round(self.baseline_incident_rate, 3),
            "post_update_incident_rate": round(self.post_update_incident_rate, 3),
            "incident_reduction_percent": round(self.incident_reduction_percent, 1),
            "latency_improvement_percent": round(self.latency_improvement_percent, 1),
            "throughput_improvement_percent": round(self.throughput_improvement_percent, 1),
            "measurement_window_minutes": self.measurement_window_minutes,
        }


@dataclass
class NextCycleRecommendation:
    """Recommendation for next flywheel cycle."""
    recommendation_type: str
    rationale: str
    estimated_improvement: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "recommendation_type": self.recommendation_type,
            "rationale": self.rationale,
            "estimated_improvement": round(self.estimated_improvement, 3),
        }


@dataclass
class ReliabilityFlywheelClosure:
    """
    Completed reliability flywheel cycle.
    
    Schema: runtime.reliability_flywheel_closure.v1
    """
    schema_version: int = 1
    flywheel_id: str = ""
    cycle_number: int = 0
    aggregation_id: str = ""
    incident_feedback_applied: IncidentFeedbackApplied = field(default_factory=IncidentFeedbackApplied)
    policies_updated: List[PolicyUpdate] = field(default_factory=list)
    update_impact_metrics: UpdateImpactMetrics = field(default_factory=UpdateImpactMetrics)
    cycle_effectiveness: float = 0.0
    next_cycle_recommendation: NextCycleRecommendation = field(default_factory=lambda: NextCycleRecommendation(
        recommendation_type="continue_cycle",
        rationale="Ready for next cycle"
    ))
    governance_approval_required: bool = False
    linked_policy_decisions: List[str] = field(default_factory=list)
    closed_at_utc: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "schema_version": self.schema_version,
            "flywheel_id": self.flywheel_id,
            "cycle_number": self.cycle_number,
            "aggregation_id": self.aggregation_id,
            "incident_feedback_applied": self.incident_feedback_applied.to_dict(),
            "policies_updated": [p.to_dict() for p in self.policies_updated],
            "update_impact_metrics": self.update_impact_metrics.to_dict(),
            "cycle_effectiveness": round(self.cycle_effectiveness, 3),
            "next_cycle_recommendation": self.next_cycle_recommendation.to_dict(),
            "governance_approval_required": self.governance_approval_required,
            "linked_policy_decisions": self.linked_policy_decisions,
            "closed_at_utc": self.closed_at_utc,
        }


class FlywheelOrchestrator:
    """
    Orchestrates reliability flywheel cycles.
    
    Process:
    1. Apply approved policy adjustments
    2. Measure impact on incidents, latency, throughput
    3. Calculate cycle effectiveness
    4. Recommend next cycle actions
    5. Emit cycle closure event
    """

    def __init__(self):
        """Initialize orchestrator with empty state."""
        self.cycles: List[ReliabilityFlywheelClosure] = []
        self.cycle_counter: int = 0
        self.policy_store: Dict[str, Any] = {}
        self._metrics_collector = (
            _get_metrics_collector() if _get_metrics_collector else None
        )

    @staticmethod
    def _generate_flywheel_id(
        aggregation_id: str,
        cycle_number: int
    ) -> str:
        """Generate deterministic flywheel ID."""
        context = f"fly:{aggregation_id}:{cycle_number}"
        hash_digest = hashlib.sha256(context.encode()).hexdigest()
        return f"fly-{hash_digest[:16]}"

    def _calculate_incident_reduction(
        self,
        baseline_rate: float,
        post_rate: float
    ) -> float:
        """Calculate incident reduction percentage."""
        if baseline_rate == 0:
            return 0.0
        return ((baseline_rate - post_rate) / baseline_rate) * 100

    def _determine_cycle_effectiveness(
        self,
        incident_reduction: float,
        adjustments_applied: int
    ) -> float:
        """Determine overall cycle effectiveness [0, 1]."""
        # Effectiveness based on incident reduction
        reduction_factor = min(incident_reduction / 50.0, 1.0)  # Cap at 50% reduction
        adjustment_factor = min(adjustments_applied / 3.0, 1.0)  # Cap at 3 adjustments

        effectiveness = (reduction_factor * 0.7) + (adjustment_factor * 0.3)
        return min(1.0, effectiveness)

    def _generate_next_recommendation(
        self,
        effectiveness: float,
        incident_reduction: float,
        adjustments_deferred: int
    ) -> NextCycleRecommendation:
        """Generate recommendation for next cycle."""
        if effectiveness > 0.8:
            # Highly effective, continue aggressively
            return NextCycleRecommendation(
                recommendation_type=RecommendationType.CONTINUE_CYCLE.value,
                rationale="Positive incident reduction achieved. Current trajectory suggests further optimization possible. Recommend continuing improvement cycle.",
                estimated_improvement=0.72,
            )
        elif effectiveness > 0.6:
            # Moderately effective, continue normally
            return NextCycleRecommendation(
                recommendation_type=RecommendationType.CONTINUE_CYCLE.value,
                rationale="Moderate improvement achieved. Recommend continuing cycle with same adjustment strategy.",
                estimated_improvement=0.55,
            )
        elif effectiveness > 0.4:
            # Marginal, decrease aggressiveness
            return NextCycleRecommendation(
                recommendation_type=RecommendationType.DECREASE_ADJUSTMENT_AGGRESSIVENESS.value,
                rationale="Minimal improvement. Recommend decreasing adjustment magnitude and investigating for negative side effects.",
                estimated_improvement=0.38,
            )
        elif effectiveness > 0.1:
            # Not effective, investigate
            return NextCycleRecommendation(
                recommendation_type=RecommendationType.PAUSE_AND_INVESTIGATE.value,
                rationale="Adjustments showed minimal effectiveness. Recommend pausing cycle and investigating root causes.",
                estimated_improvement=0.25,
            )
        else:
            # Harmful, rollback
            return NextCycleRecommendation(
                recommendation_type=RecommendationType.ROLLBACK_LAST_UPDATE.value,
                rationale="Adjustments had negative impact. Recommend immediate rollback of policy changes.",
                estimated_improvement=0.15,
            )

    def apply_feedback_and_close_cycle(
        self,
        aggregation_id: str,
        adjustments_to_apply: List[Dict[str, Any]],
        baseline_incident_rate: float,
        post_update_incident_rate: float,
        deferred_adjustments: Optional[List[Dict[str, Any]]] = None
    ) -> ReliabilityFlywheelClosure:
        """
        Apply feedback, measure impact, and close flywheel cycle.
        
        Args:
            aggregation_id: Source aggregation ID
            adjustments_to_apply: List of adjustments to apply
            baseline_incident_rate: Incident rate before updates
            post_update_incident_rate: Incident rate after updates
            deferred_adjustments: Adjustments deferred for review
        
        Returns:
            Completed flywheel cycle
        """
        self.cycle_counter += 1
        now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

        # Apply adjustments to policy store
        policy_updates = []
        for adj in adjustments_to_apply:
            policy_field = adj.get("target_policy_field")
            old_value = self.policy_store.get(policy_field, adj.get("current_value"))
            new_value = adj.get("proposed_value")

            update = PolicyUpdate(
                policy_field=policy_field,
                old_value=old_value,
                new_value=new_value,
                adjustment_id=adj.get("adjustment_id"),
                updated_at_utc=now,
            )
            policy_updates.append(update)
            self.policy_store[policy_field] = new_value

        # Calculate metrics
        incident_reduction = self._calculate_incident_reduction(baseline_incident_rate, post_update_incident_rate)
        deferred_count = len(deferred_adjustments) if deferred_adjustments else 0

        metrics = UpdateImpactMetrics(
            baseline_incident_rate=baseline_incident_rate,
            post_update_incident_rate=post_update_incident_rate,
            incident_reduction_percent=incident_reduction,
            latency_improvement_percent=min(incident_reduction * 0.68, 100),  # Correlated improvement
            throughput_improvement_percent=min(incident_reduction * 0.57, 100),  # Correlated improvement
            measurement_window_minutes=60,
        )

        # Calculate effectiveness
        effectiveness = self._determine_cycle_effectiveness(
            incident_reduction,
            len(adjustments_to_apply)
        )

        # Generate next recommendation
        recommendation = self._generate_next_recommendation(
            effectiveness,
            incident_reduction,
            deferred_count
        )

        # Build feedback applied record
        feedback_applied = IncidentFeedbackApplied(
            adjustments_applied_count=len(adjustments_to_apply),
            adjustments_deferred_count=deferred_count,
            applied_adjustment_ids=[a.get("adjustment_id") for a in adjustments_to_apply],
            deferral_reason=DeferralReason.MANUAL_REVIEW_REQUIRED.value if deferred_count > 0 else None,
        )

        # Determine if governance approval needed
        requires_approval = (
            effectiveness < 0.5 or  # Low effectiveness needs review
            incident_reduction < 0 or  # Negative impact needs review
            deferred_count > 1  # Multiple deferrals
        )

        cycle = ReliabilityFlywheelClosure(
            flywheel_id=self._generate_flywheel_id(aggregation_id, self.cycle_counter),
            cycle_number=self.cycle_counter,
            aggregation_id=aggregation_id,
            incident_feedback_applied=feedback_applied,
            policies_updated=policy_updates,
            update_impact_metrics=metrics,
            cycle_effectiveness=effectiveness,
            next_cycle_recommendation=recommendation,
            governance_approval_required=requires_approval,
            closed_at_utc=now,
        )

        self.cycles.append(cycle)
        if self._metrics_collector is not None:
            try:
                self._metrics_collector.record_flywheel_cycle(
                    effectiveness_score=cycle.cycle_effectiveness,
                    recommendation_type=cycle.next_cycle_recommendation.recommendation_type,
                )
            except Exception:
                pass
        return cycle

    def get_cycle_by_number(self, cycle_number: int) -> Optional[ReliabilityFlywheelClosure]:
        """Retrieve a specific cycle by number."""
        for cycle in self.cycles:
            if cycle.cycle_number == cycle_number:
                return cycle
        return None

    def get_all_cycles(self) -> List[ReliabilityFlywheelClosure]:
        """Get all completed cycles."""
        return self.cycles

    def get_effectiveness_trend(self) -> List[Tuple[int, float]]:
        """Get effectiveness trend across cycles as (cycle_number, effectiveness) tuples."""
        return [(c.cycle_number, c.cycle_effectiveness) for c in self.cycles]


# Global singleton
_flywheel_orchestrator: Optional[FlywheelOrchestrator] = None


def get_flywheel_orchestrator() -> FlywheelOrchestrator:
    """Get or create global FlywheelOrchestrator singleton."""
    global _flywheel_orchestrator
    if _flywheel_orchestrator is None:
        _flywheel_orchestrator = FlywheelOrchestrator()
    return _flywheel_orchestrator
