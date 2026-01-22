"""Safety guardian for recursive optimization."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Deque, Dict, List, Optional
from collections import deque, defaultdict

from ..core.base import BaseComponent
from .stability_monitor import StabilityMonitor
from .safety_circuit_breaker import SafetyCircuitBreaker
from .human_oversight_interface import HumanOversightInterface


@dataclass
class SafetyConstraint:
    """Represents a safety constraint for recursive optimization."""

    constraint_id: str
    constraint_type: str
    description: str
    severity_level: str
    threshold: float
    parameters: Dict[str, Any] = field(default_factory=dict)
    violation_count: int = 0
    last_violation: Optional[datetime] = None
    active: bool = True


@dataclass
class SafetyViolation:
    """Represents a safety violation during recursive optimization."""

    violation_id: str
    constraint_id: str
    violation_type: str
    severity: str
    description: str
    context: Dict[str, Any]
    timestamp: datetime
    resolved: bool = False
    resolution_action: Optional[str] = None


@dataclass
class RecursionSafetyState:
    """Represents current safety state of recursive optimization."""

    safety_level: str
    active_constraints: List[SafetyConstraint]
    recent_violations: List[SafetyViolation]
    loop_detection_state: Dict[str, Any]
    stability_metrics: Dict[str, float]
    depth_safety_status: Dict[str, Any]
    human_oversight_required: bool = False


class RecursionSafetyGuardian(BaseComponent):
    """Safety guardian that enforces recursive optimization constraints."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("recursion_safety_guardian", config)

        self.max_recursion_depth = self.config.get("max_recursion_depth", 5)
        self.stability_threshold = self.config.get("stability_threshold", 0.8)
        self.loop_detection_sensitivity = self.config.get(
            "loop_detection_sensitivity", 0.9
        )
        self.human_oversight_threshold = self.config.get(
            "human_oversight_threshold", 0.7
        )
        self.circuit_breaker_threshold = self.config.get("circuit_breaker_threshold", 3)

        stability_config = dict(self.config.get("stability_monitor", {}))
        stability_config.setdefault("stability_threshold", self.stability_threshold)
        circuit_config = dict(self.config.get("circuit_breaker", {}))
        circuit_config.setdefault("failure_threshold", self.circuit_breaker_threshold)

        self.stability_monitor = StabilityMonitor(stability_config)
        self.circuit_breaker = SafetyCircuitBreaker(circuit_config)
        self.human_oversight_interface = HumanOversightInterface(
            self.config.get("human_oversight", {})
        )

        self.safety_state = RecursionSafetyState(
            safety_level="safe",
            active_constraints=[],
            recent_violations=[],
            loop_detection_state={},
            stability_metrics={},
            depth_safety_status={},
            human_oversight_required=False,
        )

        self.safety_constraints: Dict[str, SafetyConstraint] = {}
        self.constraint_validators: Dict[str, Callable[[Dict[str, Any]], bool]] = {}

        self.optimization_fingerprints: Deque[str] = deque(maxlen=1000)
        self.loop_detection_patterns: Dict[str, List[str]] = defaultdict(list)
        self.violation_history: Deque[SafetyViolation] = deque(maxlen=500)
        self.safety_metrics = {
            "total_safety_checks": 0,
            "violations_detected": 0,
            "loops_prevented": 0,
            "stability_maintained": True,
            "human_interventions": 0,
            "circuit_breaker_activations": 0,
        }

    def initialize(self) -> None:
        """Initialize safety constraints and state."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for RecursionSafetyGuardian")
        self.stability_monitor.initialize()
        self.circuit_breaker.initialize()
        self.human_oversight_interface.initialize()
        self._initialize_default_constraints()
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate safety guardian configuration."""
        if self.max_recursion_depth < 1:
            self.logger.error("max_recursion_depth must be >= 1")
            return False
        if not (0.0 <= self.stability_threshold <= 1.0):
            self.logger.error("stability_threshold must be between 0 and 1")
            return False
        if not (0.0 <= self.loop_detection_sensitivity <= 1.0):
            self.logger.error("loop_detection_sensitivity must be between 0 and 1")
            return False
        if not self.stability_monitor.validate_config():
            return False
        if not self.circuit_breaker.validate_config():
            return False
        if not self.human_oversight_interface.validate_config():
            return False
        return True

    async def validate_analysis_safety(
        self,
        analysis_result: Dict[str, Any],
        optimization_opportunities: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Validate safety for analysis stage."""
        safety_score = 1.0
        reason = "safe"

        system_health = analysis_result.get("performance_summary", {}).get(
            "system_health", 1.0
        )
        if system_health < self.stability_threshold:
            safety_score -= 0.3
            reason = "system_health_low"

        if len(optimization_opportunities) > 10:
            safety_score -= 0.2
            reason = "too_many_opportunities"

        safe_to_proceed = safety_score >= self.human_oversight_threshold
        return {
            "safe_to_proceed": safe_to_proceed,
            "safety_score": max(0.0, safety_score),
            "reason": reason,
        }

    async def validate_optimization_safety(
        self, optimizer_state: Dict[str, Any], optimization_state: Any
    ) -> Dict[str, Any]:
        """Validate that recursive optimization is safe to proceed."""
        self.safety_metrics["total_safety_checks"] += 1

        recursion_depth = getattr(optimization_state, "recursion_depth", 0)
        performance_metrics = optimizer_state.get("performance_metrics", {})
        stability_report = self.stability_monitor.evaluate_stability(
            performance_metrics
        )
        stability_score = float(
            optimizer_state.get("stability_score", stability_report["stability_score"])
        )
        loop_risk = self._estimate_loop_risk(
            optimizer_state.get("optimization_history", [])
        )

        depth_safe = recursion_depth <= self.max_recursion_depth
        stability_safe = stability_report["stable"]
        loop_safe = loop_risk < (1.0 - self.loop_detection_sensitivity)
        breaker_allows = self.circuit_breaker.can_proceed()

        safety_score = (
            sum([1.0 if depth_safe else 0.0, stability_score, 1.0 - loop_risk]) / 3.0
        )

        if not depth_safe:
            reason = "recursion_depth_exceeded"
        elif not stability_safe:
            reason = "stability_below_threshold"
        elif not loop_safe:
            reason = "loop_risk_high"
        elif not breaker_allows:
            reason = "circuit_breaker_open"
        else:
            reason = "safe"

        safe_to_proceed = depth_safe and stability_safe and loop_safe and breaker_allows
        recommendation = "proceed" if safe_to_proceed else "halt_optimization"
        if safe_to_proceed and safety_score < self.human_oversight_threshold:
            recommendation = "proceed_with_caution"

        breaker_status = self.circuit_breaker.evaluate(safe_to_proceed, reason)
        if breaker_status["state"].is_open:
            self.safety_metrics["circuit_breaker_activations"] += 1

        oversight_request = None
        if safety_score < self.human_oversight_threshold or not safe_to_proceed:
            oversight_request = self.human_oversight_interface.request_review(
                {
                    "reason": reason,
                    "recursion_depth": recursion_depth,
                    "safety_score": safety_score,
                    "stability_score": stability_score,
                },
                severity="high" if not safe_to_proceed else "medium",
                safety_score=safety_score,
            )
            self.safety_state.human_oversight_required = (
                oversight_request.status == "pending"
            )
        else:
            self.safety_state.human_oversight_required = False

        self.safety_state.stability_metrics = {
            "stability_score": stability_report["stability_score"],
            "volatility": stability_report["volatility"],
        }

        return {
            "safe_to_proceed": safe_to_proceed,
            "reason": reason,
            "recommendation": recommendation,
            "safety_score": max(0.0, min(1.0, safety_score)),
            "stability_report": stability_report,
            "circuit_breaker": breaker_status,
            "oversight_request": (
                {
                    "request_id": oversight_request.request_id,
                    "status": oversight_request.status,
                    "decision": oversight_request.decision,
                }
                if oversight_request
                else None
            ),
        }

    async def detect_optimization_loops(
        self, optimization_chain: List[Dict[str, Any]], history: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Detect loops in optimization chains."""
        types = [
            step.get("optimization_type", "unknown") for step in optimization_chain
        ]
        repetition_ratio = 1.0 - (len(set(types)) / max(1, len(types)))
        loops_detected = sum(
            1 for i in range(1, len(types)) if types[i] == types[i - 1]
        )

        loop_patterns = []
        for i in range(len(types) - 2):
            if types[i] == types[i + 2]:
                loop_patterns.append([types[i], types[i + 1], types[i + 2]])

        loop_risk_score = max(
            0.0, min(1.0, repetition_ratio + loops_detected / max(1, len(types)))
        )
        if loop_patterns:
            loop_risk_score = min(1.0, loop_risk_score + 0.2)

        self.safety_state.loop_detection_state = {
            "loops_detected": loops_detected,
            "loop_risk_score": loop_risk_score,
            "loop_patterns": loop_patterns,
        }

        return {
            "loops_detected": loops_detected,
            "loop_risk_score": loop_risk_score,
            "loop_patterns": loop_patterns,
        }

    async def enforce_stability_constraints(self, improvement: Any) -> Dict[str, Any]:
        """Enforce stability constraints on an improvement."""
        stability_impact = getattr(improvement, "stability_impact", 0.0)
        stability_risk = max(0.0, -float(stability_impact))
        stability_maintained = stability_risk < (1.0 - self.stability_threshold)
        stability_window = self.stability_monitor.detect_instability()

        return {
            "stability_maintained": stability_maintained,
            "stability_risk_score": stability_risk,
            "stability_window": stability_window,
            "enforcement_decision": {
                "recommendation": "approve" if stability_maintained else "reject",
            },
        }

    async def get_safety_status(self) -> Dict[str, Any]:
        """Return current safety status."""
        return {
            "safety_state": {
                "safety_level": self.safety_state.safety_level,
                "active_constraints": len(self.safety_constraints),
                "recent_violations": len(self.violation_history),
                "human_oversight_required": self.safety_state.human_oversight_required,
                "stability_metrics": self.safety_state.stability_metrics,
            },
            "safety_metrics": self.safety_metrics,
            "circuit_breaker": self.circuit_breaker.get_status(),
            "oversight": self.human_oversight_interface.get_status(),
        }

    def _initialize_default_constraints(self) -> None:
        self.safety_constraints = {
            "depth_limit": SafetyConstraint(
                constraint_id="depth_limit",
                constraint_type="recursion_depth",
                description="Maximum recursion depth",
                severity_level="critical",
                threshold=float(self.max_recursion_depth),
            ),
            "stability": SafetyConstraint(
                constraint_id="stability",
                constraint_type="stability",
                description="Minimum stability threshold",
                severity_level="high",
                threshold=float(self.stability_threshold),
            ),
        }

    def _estimate_loop_risk(self, history: List[Dict[str, Any]]) -> float:
        if not history:
            return 0.0
        types = [step.get("optimization_type", "unknown") for step in history]
        repetition_ratio = 1.0 - (len(set(types)) / max(1, len(types)))
        return max(0.0, min(1.0, repetition_ratio))

    def _hash_state(self, state: Dict[str, Any]) -> str:
        state_repr = repr(sorted(state.items()))
        return hashlib.sha256(state_repr.encode("utf-8")).hexdigest()[:12]
