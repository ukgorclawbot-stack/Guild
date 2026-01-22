"""Recursive validation engine for recursive improvements."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from statistics import mean
from typing import Any, Dict, List, Tuple

from ..core.base import BaseComponent
from .improvement_validator import ImprovementValidator
from .performance_delta_analyzer import PerformanceDeltaAnalyzer
from .validation_environment_manager import (
    ValidationEnvironment,
    ValidationEnvironmentManager,
)
from .recursive_improvement_tracker import RecursiveImprovementTracker


@dataclass
class ValidationConfiguration:
    """Configuration for recursive improvement validation."""

    validation_iterations: int = 100
    statistical_significance_threshold: float = 0.05
    improvement_threshold: float = 0.01
    validation_timeout: int = 300
    cross_validation_folds: int = 5
    bootstrap_samples: int = 200
    confidence_level: float = 0.95


@dataclass
class ImprovementValidationResult:
    """Results of recursive improvement validation."""

    improvement_id: str
    validation_timestamp: datetime
    baseline_performance: Dict[str, float]
    improved_performance: Dict[str, float]
    performance_delta: Dict[str, float]
    statistical_significance: Dict[str, float]
    confidence_intervals: Dict[str, Tuple[float, float]]
    validation_verdict: str
    validation_confidence: float
    validation_details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ValidationSummary:
    """Summary of validation results."""

    total_improvements: int
    passed: int
    failed: int
    average_score: float
    timestamp: datetime


class RecursiveValidationEngine(BaseComponent):
    """Validates recursive improvements and their impact."""

    def __init__(self, config: Dict[str, Any] | None = None):
        super().__init__("recursive_validation_engine", config)
        self.validation_config = ValidationConfiguration(
            **self.config.get("validation_config", {})
        )
        self.improvement_validator = ImprovementValidator(
            self.config.get("improvement_validator", {})
        )
        self.performance_analyzer = PerformanceDeltaAnalyzer(
            self.config.get("performance_analyzer", {})
        )
        self.environment_manager = ValidationEnvironmentManager(
            self.config.get("environment_manager", {})
        )
        self.improvement_tracker = RecursiveImprovementTracker(
            self.config.get("improvement_tracker", {})
        )

        self.validation_history: List[Dict[str, Any]] = []
        self.validation_metrics_tracking = {
            "total_validations": 0,
            "improvements_accepted": 0,
            "improvements_rejected": 0,
            "average_validation_confidence": 0.0,
        }

    def initialize(self) -> None:
        """Initialize validation engine."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for RecursiveValidationEngine")

        self.improvement_validator.initialize()
        self.performance_analyzer.initialize()
        self.environment_manager.initialize()
        self.improvement_tracker.initialize()
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate validation configuration."""
        if self.validation_config.validation_iterations < 1:
            self.logger.error("validation_iterations must be >= 1")
            return False
        if not (0.0 < self.validation_config.statistical_significance_threshold <= 1.0):
            self.logger.error(
                "statistical_significance_threshold must be between 0 and 1"
            )
            return False
        if not (0.0 <= self.validation_config.improvement_threshold <= 1.0):
            self.logger.error("improvement_threshold must be between 0 and 1")
            return False
        if not (0.0 < self.validation_config.confidence_level <= 1.0):
            self.logger.error("confidence_level must be between 0 and 1")
            return False
        return True

    async def validate_recursive_improvements(
        self, improvements: List[Dict[str, Any]], baseline_state: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Validate that recursive improvements improve performance."""
        results: List[Dict[str, Any]] = []
        for improvement in improvements:
            improvement_id = improvement.get("improvement_id", "unknown")
            environment = self.create_validation_environment(
                improvement, baseline_state
            )
            baseline_performance = self._extract_baseline_performance(
                improvement, baseline_state, environment
            )
            improved_performance = self._estimate_improved_performance(
                improvement, baseline_performance
            )
            performance_delta = self.performance_analyzer.analyze_delta(
                baseline_performance, improved_performance
            )
            significance = self.performance_analyzer.calculate_significance(
                performance_delta,
                self.validation_config.statistical_significance_threshold,
            )
            confidence_intervals = (
                self.performance_analyzer.estimate_confidence_intervals(
                    baseline_performance,
                    improved_performance,
                    self.validation_config.confidence_level,
                )
            )
            verdict = self.improvement_validator.validate_improvement(
                improvement, performance_delta, significance
            )

            validation_result = ImprovementValidationResult(
                improvement_id=improvement_id,
                validation_timestamp=datetime.now(),
                baseline_performance=baseline_performance,
                improved_performance=improved_performance,
                performance_delta=performance_delta,
                statistical_significance=significance,
                confidence_intervals=confidence_intervals,
                validation_verdict=verdict.verdict,
                validation_confidence=verdict.confidence,
                validation_details={
                    "reasons": verdict.reasons,
                    "environment_id": environment.environment_id,
                },
            )

            results.append(
                {
                    "improvement_id": improvement_id,
                    "validation_score": verdict.validation_score,
                    "passed": verdict.passed,
                    "impact": {
                        "performance_delta": performance_delta,
                        "confidence": verdict.confidence,
                        "verdict": verdict.verdict,
                    },
                }
            )

            self.improvement_tracker.record_improvement(
                improvement_id,
                {
                    "status": "validated",
                    "verdict": verdict.verdict,
                    "confidence": verdict.confidence,
                },
            )
            self.environment_manager.release_environment(environment.environment_id)
            self.validation_history.append(
                {
                    "result": validation_result,
                    "timestamp": validation_result.validation_timestamp,
                }
            )

            if verdict.passed:
                self.validation_metrics_tracking["improvements_accepted"] += 1
            else:
                self.validation_metrics_tracking["improvements_rejected"] += 1

        self.validation_metrics_tracking["total_validations"] += len(results)
        avg_confidence = (
            mean([entry["impact"]["confidence"] for entry in results])
            if results
            else 0.0
        )
        self.validation_metrics_tracking["average_validation_confidence"] = (
            avg_confidence
        )

        passed_count = sum(1 for result in results if result["passed"])
        average_score = (
            sum(result["validation_score"] for result in results) / len(results)
            if results
            else 0.0
        )
        summary = ValidationSummary(
            total_improvements=len(results),
            passed=passed_count,
            failed=len(results) - passed_count,
            average_score=average_score,
            timestamp=datetime.now(),
        )

        return {
            "summary": summary,
            "results": results,
            "validation_timestamp": summary.timestamp.isoformat(),
        }

    def create_validation_environment(
        self, improvement: Dict[str, Any], baseline_state: Dict[str, Any]
    ) -> ValidationEnvironment:
        """Create isolated environment for testing improvements."""
        environment_id = f"validation_{improvement.get('improvement_id', 'unknown')}_{len(self.validation_history)}"
        baseline_snapshot = improvement.get("baseline_state") or baseline_state or {}
        test_config = improvement.get("test_configuration", {})
        metrics = improvement.get("performance_metrics")
        tasks = improvement.get("validation_tasks")
        return self.environment_manager.create_environment(
            environment_id=environment_id,
            baseline_state=baseline_snapshot,
            test_configuration=test_config,
            performance_metrics=metrics,
            validation_tasks=tasks,
        )

    async def measure_improvement_impact(
        self, improvement: Dict[str, Any], validation_env: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Measure impact of recursive improvement."""
        baseline = validation_env.get("baseline_state", {})
        baseline_performance = self._extract_baseline_performance(
            improvement, baseline, None
        )
        improved_performance = self._estimate_improved_performance(
            improvement, baseline_performance
        )
        deltas = self.performance_analyzer.analyze_delta(
            baseline_performance, improved_performance
        )
        return {
            "baseline": baseline_performance,
            "improved": improved_performance,
            "performance_delta": deltas,
        }

    async def get_validation_statistics(self) -> Dict[str, Any]:
        """Return aggregated validation statistics."""
        return {
            "total_validations": self.validation_metrics_tracking["total_validations"],
            "accepted": self.validation_metrics_tracking["improvements_accepted"],
            "rejected": self.validation_metrics_tracking["improvements_rejected"],
            "average_confidence": self.validation_metrics_tracking[
                "average_validation_confidence"
            ],
        }

    def _extract_baseline_performance(
        self,
        improvement: Dict[str, Any],
        baseline_state: Dict[str, Any],
        environment: ValidationEnvironment | None,
    ) -> Dict[str, float]:
        if improvement.get("baseline_performance"):
            return {
                key: float(value)
                for key, value in improvement["baseline_performance"].items()
                if isinstance(value, (int, float))
            }

        metrics = (
            baseline_state.get("performance_metrics")
            if isinstance(baseline_state, dict)
            else None
        )
        if metrics:
            return {
                key: float(value)
                for key, value in metrics.items()
                if isinstance(value, (int, float))
            }

        current_effectiveness = 0.5
        if isinstance(baseline_state, dict):
            current_effectiveness = float(
                baseline_state.get("current_effectiveness", current_effectiveness)
            )
        return {"effectiveness": current_effectiveness, "stability": 0.8}

    def _estimate_improved_performance(
        self, improvement: Dict[str, Any], baseline: Dict[str, float]
    ) -> Dict[str, float]:
        if improvement.get("improved_performance"):
            return {
                key: float(value)
                for key, value in improvement["improved_performance"].items()
                if isinstance(value, (int, float))
            }

        expected_benefit = float(improvement.get("expected_benefit", 0.0))
        stability_impact = float(improvement.get("stability_impact", 0.0))
        improved = {}
        for metric, value in baseline.items():
            improved_value = float(value) + expected_benefit
            improved[metric] = max(0.0, min(1.0, improved_value))

        if "stability" in improved:
            improved["stability"] = max(
                0.0, min(1.0, improved["stability"] - abs(stability_impact))
            )

        return improved
