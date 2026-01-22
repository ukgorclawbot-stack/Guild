"""Validation logic for recursive improvements."""

from __future__ import annotations

from dataclasses import dataclass
from statistics import mean
from typing import Any, Dict, List, Optional

from ..core.base import BaseComponent


@dataclass
class ImprovementVerdict:
    """Result of validating a recursive improvement."""

    verdict: str
    passed: bool
    validation_score: float
    confidence: float
    reasons: List[str]


class ImprovementValidator(BaseComponent):
    """Validates whether performance deltas justify accepting improvements."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("improvement_validator", config)
        self.improvement_threshold = self.config.get("improvement_threshold", 0.01)
        self.significance_threshold = self.config.get("significance_threshold", 0.05)
        self.stability_weight = self.config.get("stability_weight", 0.2)

    def initialize(self) -> None:
        """Initialize improvement validator."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for ImprovementValidator")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate validator configuration."""
        if not (0.0 <= self.improvement_threshold <= 1.0):
            self.logger.error("improvement_threshold must be between 0 and 1")
            return False
        if not (0.0 < self.significance_threshold <= 1.0):
            self.logger.error("significance_threshold must be between 0 and 1")
            return False
        if not (0.0 <= self.stability_weight <= 1.0):
            self.logger.error("stability_weight must be between 0 and 1")
            return False
        return True

    def validate_improvement(
        self,
        improvement: Dict[str, Any],
        performance_delta: Dict[str, float],
        significance: Optional[Dict[str, float]] = None,
    ) -> ImprovementVerdict:
        """Validate an improvement based on delta and significance."""
        significance = significance or {}
        deltas = [
            value
            for value in performance_delta.values()
            if isinstance(value, (int, float))
        ]
        avg_delta = mean(deltas) if deltas else 0.0

        stability_delta = performance_delta.get("stability", 0.0)
        weighted_delta = avg_delta + (stability_delta * self.stability_weight)

        p_values = [
            value for value in significance.values() if isinstance(value, (int, float))
        ]
        significant = (
            any(p <= self.significance_threshold for p in p_values)
            if p_values
            else True
        )

        passed = weighted_delta >= self.improvement_threshold and significant
        verdict = "accept" if passed else "reject"
        confidence = max(0.0, min(1.0, 0.5 + weighted_delta))

        reasons = []
        if weighted_delta < self.improvement_threshold:
            reasons.append("delta_below_threshold")
        if not significant:
            reasons.append("insufficient_significance")
        if not reasons:
            reasons.append("validated")

        return ImprovementVerdict(
            verdict=verdict,
            passed=passed,
            validation_score=max(0.0, min(1.0, weighted_delta)),
            confidence=confidence,
            reasons=reasons,
        )
