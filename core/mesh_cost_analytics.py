"""Cost analytics and ML-based optimization for mesh providers.

Provides:
- Historical cost tracking per provider
- Cost trend analysis and forecasting
- Machine learning-based provider selection
- Cost optimization recommendations
- SLA-based provider health scoring
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from collections import deque

from loguru import logger


@dataclass
class CostMetric:
    """Single cost measurement for a provider."""

    provider_key: str
    cost_per_unit: float  # Cost per invocation or per MB
    timestamp: float
    metric_type: str = "cpu"  # cpu, memory, bandwidth, storage
    quantity: float = 1.0
    total_cost: float = 0.0

    def __post_init__(self):
        """Calculate total cost."""
        self.total_cost = self.cost_per_unit * self.quantity

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "providerKey": self.provider_key,
            "costPerUnit": self.cost_per_unit,
            "timestamp": self.timestamp,
            "metricType": self.metric_type,
            "quantity": self.quantity,
            "totalCost": self.total_cost,
        }


@dataclass
class SLAMetric:
    """SLA performance metric for a provider."""

    provider_key: str
    response_time_ms: float
    availability_percent: float  # 0-100
    error_rate_percent: float  # 0-100
    timestamp: float

    def is_compliant(
        self,
        target_latency_ms: float = 200.0,
        target_availability: float = 99.5,
        target_error_rate: float = 0.1,
    ) -> bool:
        """Check if provider meets SLA targets.

        Args:
            target_latency_ms: Target response time.
            target_availability: Target availability percentage.
            target_error_rate: Target error rate percentage.

        Returns:
            True if all targets met.
        """
        return (
            self.response_time_ms <= target_latency_ms
            and self.availability_percent >= target_availability
            and self.error_rate_percent <= target_error_rate
        )

    def get_health_score(self) -> float:
        """Calculate composite health score (0.0-1.0).

        Returns:
            Health score.
        """
        # Normalize metrics to 0-1 scale
        latency_score = max(0.0, 1.0 - (self.response_time_ms / 1000.0))
        availability_score = self.availability_percent / 100.0
        error_score = max(0.0, 1.0 - (self.error_rate_percent / 10.0))

        # Weighted average
        return latency_score * 0.3 + availability_score * 0.5 + error_score * 0.2

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "providerKey": self.provider_key,
            "responseTimeMs": self.response_time_ms,
            "availabilityPercent": self.availability_percent,
            "errorRatePercent": self.error_rate_percent,
            "timestamp": self.timestamp,
        }


@dataclass
class ProviderCostAnalysis:
    """Cost analysis for a single provider."""

    provider_key: str
    metrics: deque = field(
        default_factory=lambda: deque(maxlen=1000)
    )  # Last 1000 metrics
    total_cost: float = 0.0
    min_cost: float = float("inf")
    max_cost: float = 0.0
    avg_cost: float = 0.0
    cost_trend: float = 0.0  # Positive = increasing, negative = decreasing
    sla_metrics: deque = field(default_factory=lambda: deque(maxlen=100))
    avg_health_score: float = 0.5

    def add_metric(self, metric: CostMetric) -> None:
        """Add cost metric.

        Args:
            metric: Cost metric to add.
        """
        self.metrics.append(metric)
        self.total_cost += metric.total_cost
        self.min_cost = min(self.min_cost, metric.total_cost)
        self.max_cost = max(self.max_cost, metric.total_cost)
        self._recalculate()

    def add_sla_metric(self, sla: SLAMetric) -> None:
        """Add SLA metric.

        Args:
            sla: SLA metric to add.
        """
        self.sla_metrics.append(sla)
        self._recalculate_sla()

    def _recalculate(self) -> None:
        """Recalculate cost statistics."""
        if not self.metrics:
            self.avg_cost = 0.0
            self.cost_trend = 0.0
            return

        # Calculate average
        self.avg_cost = sum(m.total_cost for m in self.metrics) / len(self.metrics)

        # Calculate trend (simple: compare recent vs older)
        if len(self.metrics) >= 2:
            recent = list(self.metrics)[-10:]
            older = (
                list(self.metrics)[-20:-10] if len(self.metrics) >= 20 else recent[:-1]
            )

            if older:
                recent_avg = sum(m.total_cost for m in recent) / len(recent)
                older_avg = sum(m.total_cost for m in older) / len(older)
                self.cost_trend = recent_avg - older_avg  # Positive = increasing

    def _recalculate_sla(self) -> None:
        """Recalculate SLA health scores."""
        if not self.sla_metrics:
            self.avg_health_score = 0.5
            return

        scores = [sla.get_health_score() for sla in self.sla_metrics]
        self.avg_health_score = sum(scores) / len(scores)

    def get_forecast_cost(self, periods_ahead: int = 5) -> float:
        """Forecast cost for future periods using trend.

        Args:
            periods_ahead: Number of periods to forecast.

        Returns:
            Forecasted cost.
        """
        if not self.metrics:
            return 0.0

        # Simple linear extrapolation
        forecast = self.avg_cost + (self.cost_trend * periods_ahead)
        return max(0.0, forecast)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "providerKey": self.provider_key,
            "totalCost": self.total_cost,
            "minCost": self.min_cost if self.min_cost != float("inf") else 0.0,
            "maxCost": self.max_cost,
            "avgCost": self.avg_cost,
            "costTrend": self.cost_trend,
            "metricCount": len(self.metrics),
            "avgHealthScore": self.avg_health_score,
        }


class CostAnalyticsEngine:
    """Analytics engine for provider cost tracking and optimization."""

    def __init__(self) -> None:
        """Initialize cost analytics."""
        self.analyses: Dict[str, ProviderCostAnalysis] = {}
        self.cost_baseline: Dict[str, float] = {}  # Expected cost per provider
        self.optimization_recommendations: List[str] = []

        logger.info("CostAnalyticsEngine initialized")

    def track_cost(self, metric: CostMetric) -> None:
        """Track cost metric for provider.

        Args:
            metric: Cost metric to track.
        """
        if metric.provider_key not in self.analyses:
            self.analyses[metric.provider_key] = ProviderCostAnalysis(
                provider_key=metric.provider_key
            )

        self.analyses[metric.provider_key].add_metric(metric)

    def track_sla(self, sla: SLAMetric) -> None:
        """Track SLA metric for provider.

        Args:
            sla: SLA metric to track.
        """
        if sla.provider_key not in self.analyses:
            self.analyses[sla.provider_key] = ProviderCostAnalysis(
                provider_key=sla.provider_key
            )

        self.analyses[sla.provider_key].add_sla_metric(sla)

    def set_baseline_cost(self, provider_key: str, baseline: float) -> None:
        """Set expected baseline cost for provider.

        Args:
            provider_key: Provider identifier.
            baseline: Expected cost per unit.
        """
        self.cost_baseline[provider_key] = baseline
        logger.debug(f"Set baseline cost for {provider_key}: {baseline}")

    def get_cost_efficiency(self, provider_key: str) -> float:
        """Calculate cost efficiency vs baseline (0.0-1.0, higher = better).

        Args:
            provider_key: Provider identifier.

        Returns:
            Efficiency score.
        """
        if provider_key not in self.analyses:
            return 0.5

        analysis = self.analyses[provider_key]
        baseline = self.cost_baseline.get(provider_key, analysis.avg_cost)

        if baseline == 0:
            return 0.5

        # Lower actual cost than baseline = higher efficiency
        efficiency = 1.0 - (analysis.avg_cost / baseline)
        return max(0.0, min(1.0, efficiency + 0.5))

    def get_value_score(self, provider_key: str) -> float:
        """Calculate value score (cost-adjusted health).

        Combines health score with cost efficiency.

        Args:
            provider_key: Provider identifier.

        Returns:
            Value score (0.0-1.0).
        """
        if provider_key not in self.analyses:
            return 0.5

        analysis = self.analyses[provider_key]
        health = analysis.avg_health_score
        efficiency = self.get_cost_efficiency(provider_key)

        # Weighted: health 60%, efficiency 40%
        return (health * 0.6) + (efficiency * 0.4)

    def detect_cost_anomalies(
        self, provider_key: str, threshold_std_devs: float = 2.0
    ) -> List[CostMetric]:
        """Detect abnormal cost spikes for provider.

        Args:
            provider_key: Provider identifier.
            threshold_std_devs: Standard deviation threshold.

        Returns:
            List of anomalous metrics.
        """
        if provider_key not in self.analyses:
            return []

        analysis = self.analyses[provider_key]
        if not analysis.metrics:
            return []

        # Calculate standard deviation
        costs = [m.total_cost for m in analysis.metrics]
        mean = sum(costs) / len(costs)
        variance = sum((c - mean) ** 2 for c in costs) / len(costs)
        std_dev = variance**0.5

        # Find outliers
        threshold = mean + (threshold_std_devs * std_dev)
        anomalies = [m for m in analysis.metrics if m.total_cost > threshold]

        logger.debug(f"Detected {len(anomalies)} cost anomalies for {provider_key}")
        return anomalies

    def generate_optimization_recommendations(self) -> List[str]:
        """Generate optimization recommendations.

        Returns:
            List of recommendations.
        """
        self.optimization_recommendations.clear()

        for provider_key, analysis in self.analyses.items():
            # Rising cost trend
            if analysis.cost_trend > 0:
                self.optimization_recommendations.append(
                    f"Provider {provider_key} shows rising cost trend (+${analysis.cost_trend:.2f}). "
                    f"Monitor or switch to alternative."
                )

            # Poor health score
            if analysis.avg_health_score < 0.5:
                self.optimization_recommendations.append(
                    f"Provider {provider_key} has low health score ({analysis.avg_health_score:.2f}). "
                    f"Consider failover."
                )

            # Cost efficiency issues
            efficiency = self.get_cost_efficiency(provider_key)
            if efficiency < 0.3:
                baseline = self.cost_baseline.get(provider_key)
                if baseline:
                    self.optimization_recommendations.append(
                        f"Provider {provider_key} is {(1 - efficiency) * 100:.0f}% over baseline cost. "
                        f"Investigate cost drivers."
                    )

        return self.optimization_recommendations

    def get_stats(self) -> Dict[str, Any]:
        """Get analytics statistics.

        Returns:
            Statistics dictionary.
        """
        total_cost = sum(a.total_cost for a in self.analyses.values())
        avg_health = (
            sum(a.avg_health_score for a in self.analyses.values()) / len(self.analyses)
            if self.analyses
            else 0.5
        )

        return {
            "total_providers": len(self.analyses),
            "total_cost_tracked": total_cost,
            "average_health_score": avg_health,
            "providers_with_rising_costs": sum(
                1 for a in self.analyses.values() if a.cost_trend > 0
            ),
            "recommendations_count": len(self.optimization_recommendations),
        }


class MachineLearningPredictor:
    """Simple ML-based provider predictor.

    Uses historical data to predict best provider for next invocation.
    """

    def __init__(self, engine: CostAnalyticsEngine) -> None:
        """Initialize predictor.

        Args:
            engine: CostAnalyticsEngine for historical data.
        """
        self.engine = engine
        logger.info("MachineLearningPredictor initialized")

    def predict_best_provider(
        self,
        providers: List[str],
        optimization_target: str = "value",  # value, cost, health, speed
    ) -> Optional[str]:
        """Predict best provider for next invocation.

        Args:
            providers: List of candidate providers.
            optimization_target: Optimization metric to use.

        Returns:
            Best provider or None.
        """
        if not providers:
            return None

        scores = {}

        for provider_key in providers:
            if provider_key not in self.engine.analyses:
                scores[provider_key] = 0.5  # Unknown
            else:
                analysis = self.engine.analyses[provider_key]

                if optimization_target == "value":
                    scores[provider_key] = self.engine.get_value_score(provider_key)
                elif optimization_target == "cost":
                    # For cost optimization, lower average cost is better
                    # Invert cost to score (min cost = max score)
                    avg_cost = analysis.avg_cost
                    # Use 1.0 / (1.0 + avg_cost) to convert cost to score
                    scores[provider_key] = 1.0 / (1.0 + avg_cost)
                elif optimization_target == "health":
                    scores[provider_key] = analysis.avg_health_score
                elif optimization_target == "speed":
                    # Assume health includes latency component
                    scores[provider_key] = analysis.avg_health_score
                else:
                    scores[provider_key] = 0.5

        # Return highest-scoring provider
        if not scores:
            return providers[0]

        return max(scores.items(), key=lambda x: x[1])[0]

    def predict_cost_trend(self, provider_key: str, periods: int = 10) -> List[float]:
        """Predict cost trend for provider.

        Args:
            provider_key: Provider identifier.
            periods: Number of periods to predict.

        Returns:
            List of predicted costs.
        """
        if provider_key not in self.engine.analyses:
            return [0.0] * periods

        analysis = self.engine.analyses[provider_key]
        predictions = []

        for i in range(1, periods + 1):
            forecast = analysis.get_forecast_cost(i)
            predictions.append(forecast)

        return predictions

    def recommend_provider_for_requirements(
        self,
        providers: List[str],
        max_budget: Optional[float] = None,
        min_health_score: float = 0.0,
        latency_critical: bool = False,
    ) -> Optional[str]:
        """Recommend provider based on specific requirements.

        Args:
            providers: Candidate providers.
            max_budget: Maximum cost per invocation.
            min_health_score: Minimum required health score.
            latency_critical: Prioritize low latency.

        Returns:
            Recommended provider or None.
        """
        # Filter by health requirement
        viable = [
            p
            for p in providers
            if self.engine.analyses.get(p, ProviderCostAnalysis(p)).avg_health_score
            >= min_health_score
        ]

        if not viable:
            logger.warning(f"No providers meet health requirement {min_health_score}")
            return providers[0] if providers else None

        # Filter by budget
        if max_budget:
            viable = [
                p
                for p in viable
                if self.engine.analyses.get(p, ProviderCostAnalysis(p)).avg_cost
                <= max_budget
            ]

        if not viable:
            logger.warning(f"No providers within budget ${max_budget}")
            return providers[0] if providers else None

        # Choose based on optimization target
        target = "speed" if latency_critical else "value"
        return self.predict_best_provider(viable, target)
