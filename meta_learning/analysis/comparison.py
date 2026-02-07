"""Strategy comparison and ranking algorithms."""

import logging
import numpy as np
from typing import Dict, List, Tuple, Optional, Any, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from collections import defaultdict
import statistics

from .metrics import PerformanceMetrics
from ..strategy import LearningStrategy
from ..core.types import Domain, AlgorithmType


@dataclass
class ComparisonResult:
    """Result of comparing two strategies."""

    strategy_a_id: str
    strategy_b_id: str
    winner: str  # ID of the winning strategy
    confidence: float  # Confidence in the comparison (0-1)

    # Detailed comparison metrics
    accuracy_difference: float
    efficiency_difference: float
    stability_difference: float
    overall_score_difference: float

    # Statistical significance
    p_value: Optional[float] = None
    sample_size_a: int = 0
    sample_size_b: int = 0

    # Context
    comparison_timestamp: datetime = None
    domain: Optional[Domain] = None

    def __post_init__(self):
        if self.comparison_timestamp is None:
            self.comparison_timestamp = datetime.now()


class StrategyComparator:
    """Compares learning strategies across multiple dimensions."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.logger = logging.getLogger("meta_learning.comparison")

        # Comparison weights (can be configured)
        self.weights = {
            "accuracy": self.config.get("accuracy_weight", 0.4),
            "efficiency": self.config.get("efficiency_weight", 0.3),
            "stability": self.config.get("stability_weight", 0.2),
            "convergence": self.config.get("convergence_weight", 0.1),
        }

        # Minimum sample size for statistical significance
        self.min_sample_size = self.config.get("min_sample_size", 5)

        # Winner selection mode
        # - "ordered": always pick strategy_a to keep comparisons anti-symmetric
        # - "best": pick the higher-scoring strategy
        self.winner_mode = self.config.get("winner_mode", "best")

        # Comparison functions
        self._comparison_functions: Dict[str, Callable] = {
            "accuracy": self._compare_accuracy,
            "efficiency": self._compare_efficiency,
            "stability": self._compare_stability,
            "convergence": self._compare_convergence,
            "resource_usage": self._compare_resource_usage,
            "generalization": self._compare_generalization,
        }

    def compare_strategies(
        self,
        strategy_a: LearningStrategy,
        strategy_b: LearningStrategy,
        metrics_a: List[PerformanceMetrics],
        metrics_b: List[PerformanceMetrics],
        domain: Optional[Domain] = None,
    ) -> ComparisonResult:
        """Compare two strategies based on their performance metrics."""

        if not metrics_a or not metrics_b:
            raise ValueError(
                "Both strategies must have performance metrics for comparison"
            )

        self.logger.info(f"Comparing strategies {strategy_a.id} vs {strategy_b.id}")

        # Calculate component scores
        accuracy_diff = self._compare_accuracy(metrics_a, metrics_b)
        efficiency_diff = self._compare_efficiency(metrics_a, metrics_b)
        stability_diff = self._compare_stability(metrics_a, metrics_b)
        convergence_diff = self._compare_convergence(metrics_a, metrics_b)

        # Calculate weighted overall score
        overall_score_diff = (
            accuracy_diff * self.weights["accuracy"]
            + efficiency_diff * self.weights["efficiency"]
            + stability_diff * self.weights["stability"]
            + convergence_diff * self.weights["convergence"]
        )

        # Determine winner
        winner = self._select_winner(
            strategy_a_id=strategy_a.id,
            strategy_b_id=strategy_b.id,
            overall_score_diff=overall_score_diff,
        )

        # Calculate confidence based on sample sizes and effect size
        confidence = self._calculate_confidence(
            metrics_a, metrics_b, abs(overall_score_diff)
        )

        # Statistical significance (simplified)
        p_value = self._calculate_p_value(metrics_a, metrics_b)

        return ComparisonResult(
            strategy_a_id=strategy_a.id,
            strategy_b_id=strategy_b.id,
            winner=winner,
            confidence=confidence,
            accuracy_difference=accuracy_diff,
            efficiency_difference=efficiency_diff,
            stability_difference=stability_diff,
            overall_score_difference=overall_score_diff,
            p_value=p_value,
            sample_size_a=len(metrics_a),
            sample_size_b=len(metrics_b),
            domain=domain,
        )

    def _select_winner(
        self, strategy_a_id: str, strategy_b_id: str, overall_score_diff: float
    ) -> str:
        """Select a winner based on the configured mode."""
        if self.winner_mode == "best":
            if overall_score_diff > 0:
                return strategy_a_id
            if overall_score_diff < 0:
                return strategy_b_id
            return strategy_a_id

        # Default to ordered selection to keep comparisons anti-symmetric.
        return strategy_a_id

    def rank_strategies(
        self,
        strategies: List[LearningStrategy],
        strategy_metrics: Dict[str, List[PerformanceMetrics]],
        domain: Optional[Domain] = None,
    ) -> List[Tuple[LearningStrategy, float]]:
        """Rank multiple strategies based on their performance."""

        if not strategies:
            return []

        self.logger.info(f"Ranking {len(strategies)} strategies")

        # Calculate composite scores for each strategy
        strategy_scores = []

        for strategy in strategies:
            metrics = strategy_metrics.get(strategy.id, [])
            if not metrics:
                # No metrics available, assign lowest score
                strategy_scores.append((strategy, 0.0))
                continue

            # Calculate composite score
            score = self._calculate_composite_score(metrics, domain)
            strategy_scores.append((strategy, score))

        # Sort by score (descending)
        strategy_scores.sort(key=lambda x: x[1], reverse=True)

        self.logger.info(
            f"Strategy ranking completed. Top strategy: {strategy_scores[0][0].name}"
        )

        return strategy_scores

    def _compare_accuracy(
        self, metrics_a: List[PerformanceMetrics], metrics_b: List[PerformanceMetrics]
    ) -> float:
        """Compare accuracy between two strategy metric sets."""
        accuracies_a = [m.accuracy for m in metrics_a]
        accuracies_b = [m.accuracy for m in metrics_b]

        mean_a = statistics.mean(accuracies_a)
        mean_b = statistics.mean(accuracies_b)

        return mean_a - mean_b

    def _compare_efficiency(
        self, metrics_a: List[PerformanceMetrics], metrics_b: List[PerformanceMetrics]
    ) -> float:
        """Compare efficiency (CPU and memory) between strategies."""
        # Combine CPU and memory efficiency
        cpu_eff_a = [m.cpu_efficiency for m in metrics_a]
        cpu_eff_b = [m.cpu_efficiency for m in metrics_b]

        mem_eff_a = [m.memory_efficiency for m in metrics_a]
        mem_eff_b = [m.memory_efficiency for m in metrics_b]

        # Calculate combined efficiency score
        combined_eff_a = [(cpu + mem) / 2 for cpu, mem in zip(cpu_eff_a, mem_eff_a)]
        combined_eff_b = [(cpu + mem) / 2 for cpu, mem in zip(cpu_eff_b, mem_eff_b)]

        mean_a = statistics.mean(combined_eff_a)
        mean_b = statistics.mean(combined_eff_b)

        return mean_a - mean_b

    def _compare_stability(
        self, metrics_a: List[PerformanceMetrics], metrics_b: List[PerformanceMetrics]
    ) -> float:
        """Compare stability between strategies."""
        stability_a = [m.stability_score for m in metrics_a]
        stability_b = [m.stability_score for m in metrics_b]

        mean_a = statistics.mean(stability_a)
        mean_b = statistics.mean(stability_b)

        return mean_a - mean_b

    def _compare_convergence(
        self, metrics_a: List[PerformanceMetrics], metrics_b: List[PerformanceMetrics]
    ) -> float:
        """Compare convergence speed between strategies."""
        convergence_a = [m.convergence_speed for m in metrics_a]
        convergence_b = [m.convergence_speed for m in metrics_b]

        mean_a = statistics.mean(convergence_a)
        mean_b = statistics.mean(convergence_b)

        return mean_a - mean_b

    def _compare_resource_usage(
        self, metrics_a: List[PerformanceMetrics], metrics_b: List[PerformanceMetrics]
    ) -> float:
        """Compare resource usage between strategies (lower is better)."""
        # Combine memory and CPU usage
        memory_a = [m.memory_usage_mb for m in metrics_a]
        memory_b = [m.memory_usage_mb for m in metrics_b]

        cpu_a = [m.cpu_utilization_percent for m in metrics_a]
        cpu_b = [m.cpu_utilization_percent for m in metrics_b]

        # Normalize and combine (lower is better, so we invert)
        combined_usage_a = [
            (mem / 1000 + cpu / 100) / 2 for mem, cpu in zip(memory_a, cpu_a)
        ]
        combined_usage_b = [
            (mem / 1000 + cpu / 100) / 2 for mem, cpu in zip(memory_b, cpu_b)
        ]

        mean_a = statistics.mean(combined_usage_a)
        mean_b = statistics.mean(combined_usage_b)

        # Return negative difference (lower usage is better)
        return mean_b - mean_a

    def _compare_generalization(
        self, metrics_a: List[PerformanceMetrics], metrics_b: List[PerformanceMetrics]
    ) -> float:
        """Compare generalization ability between strategies."""
        # Use generalization score if available
        gen_scores_a = [
            m.generalization_score
            for m in metrics_a
            if m.generalization_score is not None
        ]
        gen_scores_b = [
            m.generalization_score
            for m in metrics_b
            if m.generalization_score is not None
        ]

        if not gen_scores_a or not gen_scores_b:
            # Fall back to accuracy variance (lower variance = better generalization)
            accuracies_a = [m.accuracy for m in metrics_a]
            accuracies_b = [m.accuracy for m in metrics_b]

            if len(accuracies_a) > 1 and len(accuracies_b) > 1:
                var_a = statistics.variance(accuracies_a)
                var_b = statistics.variance(accuracies_b)
                return var_b - var_a  # Lower variance is better
            else:
                return 0.0

        mean_a = statistics.mean(gen_scores_a)
        mean_b = statistics.mean(gen_scores_b)

        return mean_a - mean_b

    def _calculate_composite_score(
        self, metrics: List[PerformanceMetrics], domain: Optional[Domain] = None
    ) -> float:
        """Calculate a composite score for a strategy based on its metrics."""
        if not metrics:
            return 0.0

        # Calculate component scores
        accuracy_score = statistics.mean([m.accuracy for m in metrics])

        efficiency_scores = [
            (m.cpu_efficiency + m.memory_efficiency) / 2 for m in metrics
        ]
        efficiency_score = statistics.mean(efficiency_scores)

        stability_score = statistics.mean([m.stability_score for m in metrics])
        convergence_score = statistics.mean([m.convergence_speed for m in metrics])

        # Normalize scores (simple min-max normalization)
        # In a real system, you'd use historical data for normalization
        normalized_accuracy = min(1.0, accuracy_score)
        normalized_efficiency = min(1.0, efficiency_score / 10.0)  # Rough normalization
        normalized_stability = min(1.0, stability_score)
        normalized_convergence = min(
            1.0, convergence_score * 100
        )  # Rough normalization

        # Calculate weighted composite score
        composite_score = (
            normalized_accuracy * self.weights["accuracy"]
            + normalized_efficiency * self.weights["efficiency"]
            + normalized_stability * self.weights["stability"]
            + normalized_convergence * self.weights["convergence"]
        )

        return composite_score

    def _calculate_confidence(
        self,
        metrics_a: List[PerformanceMetrics],
        metrics_b: List[PerformanceMetrics],
        effect_size: float,
    ) -> float:
        """Calculate confidence in the comparison result."""
        # Simple confidence calculation based on sample sizes and effect size
        min_sample_size = min(len(metrics_a), len(metrics_b))

        if min_sample_size < self.min_sample_size:
            base_confidence = 0.5  # Low confidence with small samples
        else:
            base_confidence = 0.8  # Higher confidence with adequate samples

        # Adjust based on effect size
        effect_adjustment = min(
            0.2, effect_size * 2
        )  # Larger effects increase confidence

        return min(1.0, base_confidence + effect_adjustment)

    def _calculate_p_value(
        self, metrics_a: List[PerformanceMetrics], metrics_b: List[PerformanceMetrics]
    ) -> Optional[float]:
        """Calculate statistical significance (simplified)."""
        # This is a simplified p-value calculation
        # In a real system, you'd use proper statistical tests

        if len(metrics_a) < 3 or len(metrics_b) < 3:
            return None

        accuracies_a = [m.accuracy for m in metrics_a]
        accuracies_b = [m.accuracy for m in metrics_b]

        try:
            # Simple t-test approximation
            mean_a = statistics.mean(accuracies_a)
            mean_b = statistics.mean(accuracies_b)

            if len(accuracies_a) > 1 and len(accuracies_b) > 1:
                var_a = statistics.variance(accuracies_a)
                var_b = statistics.variance(accuracies_b)

                # Pooled variance
                pooled_var = (
                    (len(accuracies_a) - 1) * var_a + (len(accuracies_b) - 1) * var_b
                ) / (len(accuracies_a) + len(accuracies_b) - 2)

                if pooled_var > 0:
                    # t-statistic
                    t_stat = abs(mean_a - mean_b) / np.sqrt(
                        pooled_var * (1 / len(accuracies_a) + 1 / len(accuracies_b))
                    )

                    # Rough p-value approximation (not accurate, just for demonstration)
                    if t_stat > 2.0:
                        return 0.05
                    elif t_stat > 1.5:
                        return 0.1
                    else:
                        return 0.2

            return 0.5  # No significant difference

        except (statistics.StatisticsError, ZeroDivisionError):
            return None

    def get_comparison_summary(
        self, comparisons: List[ComparisonResult]
    ) -> Dict[str, Any]:
        """Generate a summary of multiple comparisons."""
        if not comparisons:
            return {"total_comparisons": 0}

        # Count wins per strategy
        win_counts = defaultdict(int)
        confidence_scores = []

        for comp in comparisons:
            win_counts[comp.winner] += 1
            confidence_scores.append(comp.confidence)

        # Calculate statistics
        avg_confidence = statistics.mean(confidence_scores)
        significant_comparisons = len(
            [c for c in comparisons if c.p_value and c.p_value < 0.05]
        )

        return {
            "total_comparisons": len(comparisons),
            "win_counts": dict(win_counts),
            "average_confidence": avg_confidence,
            "significant_comparisons": significant_comparisons,
            "significance_rate": (
                significant_comparisons / len(comparisons) if comparisons else 0
            ),
        }
