"""
Merlin Reliability Integration with Real API - Phase 3.6.4

Updated integration using real Merlin API client with:
- Actual HTTP calls to Merlin prediction engine
- Learning loop feedback
- Model accuracy tracking
- Historical data management
- Real prediction validation
"""

import asyncio
import json
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from datetime import datetime, timezone, timedelta
from enum import Enum
from pathlib import Path
import logging

from merlin_api_client import (
    MerlinAPIClient,
    PredictionResponse,
    LearningFeedback,
    MerlinPredictionCache,
)

logger = logging.getLogger(__name__)


class DecisionConfidence(Enum):
    """Confidence levels for autonomous decisions."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    VERY_HIGH = "very_high"


@dataclass
class MetricDataPoint:
    """Single metric data point."""
    timestamp: datetime
    value: float
    labels: Dict[str, str]


@dataclass
class SLOTarget:
    """SLO target definition."""
    name: str
    current_value: float
    target: float
    warning_threshold: float
    critical_threshold: float
    unit: str


@dataclass
class RemediationAction:
    """Action to remediate an issue."""
    action_id: str
    strategy: str
    description: str
    estimated_duration: str
    expected_improvement: float
    risk_level: str
    steps: List[str]


@dataclass
class AutonomousPrediction:
    """Autonomous system prediction and recommendation."""
    prediction_id: str
    metric_name: str
    current_value: float
    predicted_value: float
    predicted_at: datetime
    time_to_issue: Optional[str]
    confidence: float
    confidence_level: DecisionConfidence
    should_auto_execute: bool
    recommended_action: RemediationAction
    alternative_actions: List[RemediationAction]
    reasoning: List[str]


class MerlinReliabilityIntegrationV2:
    """Updated Merlin-Reliability integration using real API."""

    def __init__(
        self,
        merlin_endpoint: str = "http://localhost:9000",
        api_key: Optional[str] = None,
        auto_execute_threshold: float = 0.80,
        data_retention_days: int = 90,
    ):
        """
        Initialize integration with real Merlin API.

        Args:
            merlin_endpoint: Merlin API endpoint
            api_key: API key for authentication
            auto_execute_threshold: Confidence threshold for auto-execution
            data_retention_days: How long to retain prediction history
        """
        self.client = MerlinAPIClient(
            merlin_endpoint=merlin_endpoint,
            api_key=api_key,
            cache_predictions=True,
            cache_ttl_seconds=300,
        )
        self.auto_threshold = auto_execute_threshold
        self.data_retention_days = data_retention_days
        self.cache = MerlinPredictionCache()
        self.prediction_history: List[AutonomousPrediction] = []
        self.metrics_store: Dict[str, List[MetricDataPoint]] = {}
        self.is_initialized = False

    async def initialize(self):
        """Initialize API client and load history."""
        await self.client.initialize()
        self.is_initialized = True
        logger.info("✅ Merlin integration initialized with real API")

        # Get model info
        try:
            model_info = await self.client.get_model_info()
            logger.info(f"Merlin models: {model_info}")
        except Exception as e:
            logger.warning(f"Could not fetch model info: {e}")

    async def close(self):
        """Close API client."""
        await self.client.close()
        self.is_initialized = False

    async def predict_slo_breach(
        self,
        slo_name: str,
        current_value: float,
        target_value: float,
        historical_data: Optional[List[MetricDataPoint]] = None,
        lookahead_minutes: int = 60,
        context: Optional[Dict[str, Any]] = None,
    ) -> AutonomousPrediction:
        """
        Predict potential SLO breach using Merlin.

        Args:
            slo_name: SLO name (e.g., "availability")
            current_value: Current SLO value
            target_value: Target SLO value
            historical_data: Historical data points
            lookahead_minutes: How far ahead to predict
            context: Additional context

        Returns:
            AutonomousPrediction with recommendation
        """
        if not self.is_initialized:
            raise RuntimeError("Integration not initialized")

        # Prepare historical data for API
        if historical_data is None:
            historical_data = self._generate_synthetic_history(slo_name)

        api_historical_data = [
            {
                "timestamp": dp.timestamp.isoformat(),
                "value": dp.value,
                "labels": dp.labels,
            }
            for dp in historical_data
        ]

        # Get prediction from real Merlin API
        logger.info(
            f"📊 Requesting prediction from Merlin API for {slo_name}..."
        )
        try:
            prediction = await self.client.predict_slo_breach(
                metric_name=slo_name,
                current_value=current_value,
                historical_data=api_historical_data,
                lookahead_minutes=lookahead_minutes,
                confidence_threshold=0.60,
                context=context or {
                    "slo_name": slo_name,
                    "target": target_value,
                },
            )
        except Exception as e:
            logger.error(f"Merlin prediction failed: {e}")
            # Fallback to simple heuristic
            prediction = await self._fallback_prediction(
                slo_name, current_value, target_value
            )

        # Convert API response to autonomous prediction
        autonomous_pred = await self._convert_to_autonomous_prediction(
            slo_name,
            current_value,
            target_value,
            prediction,
        )

        # Store in history
        self.prediction_history.append(autonomous_pred)
        self.cache.add_prediction(asdict(autonomous_pred))

        return autonomous_pred

    async def submit_prediction_feedback(
        self,
        prediction_id: str,
        actual_value: float,
        predicted_value: float,
        action_taken: Optional[str] = None,
        was_effective: Optional[bool] = None,
    ) -> bool:
        """
        Submit feedback on prediction accuracy for model improvement.

        Args:
            prediction_id: ID of prediction to feedback
            actual_value: What actually happened
            predicted_value: What was predicted
            action_taken: Action executed based on prediction
            was_effective: Whether action was effective

        Returns:
            True if feedback submitted successfully
        """
        feedback = LearningFeedback(
            prediction_id=prediction_id,
            actual_value=actual_value,
            predicted_value=predicted_value,
            confidence_score=0.0,  # Will be populated from history
            was_accurate=abs(actual_value - predicted_value) < 1.0,
            time_until_actual=0,
            action_taken=action_taken,
            action_was_effective=was_effective,
            timestamp=datetime.now(timezone.utc),
        )

        try:
            result = await self.client.submit_feedback(feedback)
            logger.info(f"✅ Feedback submitted for {prediction_id}")
            self.cache.add_feedback(feedback)
            return True
        except Exception as e:
            logger.error(f"Failed to submit feedback: {e}")
            return False

    def get_model_accuracy(self) -> Dict[str, Any]:
        """Get accuracy metrics from cached predictions."""
        return self.cache.get_accuracy_metrics()

    def store_metric_data(
        self,
        metric_name: str,
        value: float,
        labels: Optional[Dict[str, str]] = None,
    ) -> None:
        """Store metric data point for history."""
        if metric_name not in self.metrics_store:
            self.metrics_store[metric_name] = []

        data_point = MetricDataPoint(
            timestamp=datetime.now(timezone.utc),
            value=value,
            labels=labels or {},
        )

        self.metrics_store[metric_name].append(data_point)

        # Keep only recent data
        max_points = (self.data_retention_days * 24 * 60) // 5  # 5m interval
        if len(self.metrics_store[metric_name]) > max_points:
            self.metrics_store[metric_name] = (
                self.metrics_store[metric_name][-max_points:]
            )

    def get_metric_history(
        self,
        metric_name: str,
        hours: int = 24,
    ) -> List[MetricDataPoint]:
        """Get metric history for specified hours."""
        if metric_name not in self.metrics_store:
            return []

        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        return [
            dp
            for dp in self.metrics_store[metric_name]
            if dp.timestamp >= cutoff
        ]

    async def _convert_to_autonomous_prediction(
        self,
        slo_name: str,
        current_value: float,
        target_value: float,
        merlin_response: PredictionResponse,
    ) -> AutonomousPrediction:
        """Convert Merlin API response to autonomous prediction."""
        confidence = merlin_response.confidence_score
        confidence_level = self._get_confidence_level(confidence)

        # Determine if auto-execution is safe
        should_auto_execute = (
            confidence >= self.auto_threshold
            and merlin_response.time_to_breach
            and merlin_response.time_to_breach > 0
        )

        # Select primary action from Merlin recommendations
        primary_action = self._select_primary_action(
            slo_name,
            merlin_response.recommendations,
        )

        return AutonomousPrediction(
            prediction_id=merlin_response.request_id,
            metric_name=slo_name,
            current_value=current_value,
            predicted_value=merlin_response.predicted_value,
            predicted_at=datetime.now(timezone.utc),
            time_to_issue=(
                f"{merlin_response.time_to_breach}m"
                if merlin_response.time_to_breach
                else None
            ),
            confidence=confidence,
            confidence_level=confidence_level,
            should_auto_execute=should_auto_execute,
            recommended_action=primary_action,
            alternative_actions=[],
            reasoning=[
                f"Current {slo_name}: {current_value:.2f}%",
                f"Predicted {slo_name}: {merlin_response.predicted_value:.2f}%",
                f"Target {slo_name}: {target_value:.2f}%",
                f"Confidence: {confidence:.1%}",
                f"Contributing factors: {', '.join(merlin_response.contributing_factors)}",
            ],
        )

    async def _fallback_prediction(
        self,
        slo_name: str,
        current_value: float,
        target_value: float,
    ) -> PredictionResponse:
        """
        Fallback prediction using simple heuristics when API is unavailable.
        """
        # Simple trending based on current vs target
        degradation = (target_value - current_value) / target_value
        trend_factor = 1.0 - (degradation * 0.5)
        predicted_value = current_value * trend_factor

        # Confidence based on how close to target
        if current_value >= target_value * 0.99:
            confidence = 0.3  # Low - healthy
        elif current_value >= target_value * 0.95:
            confidence = 0.6  # Medium - warning
        else:
            confidence = 0.85  # High - critical

        # Time to breach estimate
        time_to_breach = None
        if predicted_value < target_value * 0.9:
            time_to_breach = 30

        return PredictionResponse(
            request_id=f"fallback_{slo_name}_{datetime.now(timezone.utc).timestamp()}",
            prediction_type="slo_breach",
            metric_name=slo_name,
            predicted_value=predicted_value,
            confidence_score=confidence,
            time_to_breach=time_to_breach,
            anomaly_score=None,
            contributing_factors=["Fallback heuristic", "API unavailable"],
            recommendations=[
                {
                    "strategy": "scale_up",
                    "confidence": confidence,
                    "description": f"Scale resources for {slo_name}",
                }
            ],
            model_version="fallback_v1",
            timestamp=datetime.now(timezone.utc),
            latency_ms=0,
        )

    def _get_confidence_level(self, confidence: float) -> DecisionConfidence:
        """Map confidence score to decision confidence level."""
        if confidence < 0.60:
            return DecisionConfidence.LOW
        elif confidence < 0.80:
            return DecisionConfidence.MEDIUM
        elif confidence < 0.95:
            return DecisionConfidence.HIGH
        else:
            return DecisionConfidence.VERY_HIGH

    def _select_primary_action(
        self,
        slo_name: str,
        recommendations: List[Dict[str, Any]],
    ) -> RemediationAction:
        """Select primary action from recommendations."""
        if not recommendations:
            # Default action
            strategy = self._get_default_strategy(slo_name)
        else:
            strategy = recommendations[0].get("strategy", "scale_up")

        return RemediationAction(
            action_id=f"action_{slo_name}_{datetime.now(timezone.utc).timestamp()}",
            strategy=strategy,
            description=f"Remediate {slo_name} breach",
            estimated_duration="5m",
            expected_improvement=0.5,
            risk_level="low",
            steps=[
                f"Analyze {slo_name} metrics",
                f"Identify root cause",
                f"Execute {strategy}",
                f"Monitor recovery",
            ],
        )

    def _get_default_strategy(self, slo_name: str) -> str:
        """Get default remediation strategy for SLO."""
        strategies = {
            "availability": "failover",
            "latency": "scale_up",
            "error_rate": "circuit_break",
            "durability": "rollback",
        }
        return strategies.get(slo_name, "scale_up")

    def _generate_synthetic_history(
        self,
        metric_name: str,
        hours: int = 24,
    ) -> List[MetricDataPoint]:
        """Generate synthetic historical data for demo."""
        history = []
        now = datetime.now(timezone.utc)

        for i in range(hours * 12):  # 5-minute intervals
            timestamp = now - timedelta(minutes=i * 5)
            # Simulate gradual metric degradation
            value = 99.5 - (i * 0.001)
            history.append(
                MetricDataPoint(
                    timestamp=timestamp,
                    value=value,
                    labels={"service": "api-gateway", "region": "us-east-1"},
                )
            )

        return history


# Integration with Phase 3.6.5 self-healing loop
async def create_merlin_integration(
    merlin_endpoint: str = "http://localhost:9000",
) -> MerlinReliabilityIntegrationV2:
    """Factory function to create initialized integration."""
    integration = MerlinReliabilityIntegrationV2(
        merlin_endpoint=merlin_endpoint,
        auto_execute_threshold=0.80,
    )
    await integration.initialize()
    return integration


# Example usage
if __name__ == "__main__":

    async def demo():
        """Demonstrate real Merlin API integration."""
        print("🚀 Merlin Reliability Integration V2 Demo")
        print("=" * 50)

        integration = await create_merlin_integration()

        try:
            # Predict availability breach
            print("\n📊 Predicting availability breach...")
            prediction = await integration.predict_slo_breach(
                slo_name="availability",
                current_value=99.2,
                target_value=99.9,
                lookahead_minutes=60,
            )

            print(f"✅ Prediction: {prediction.metric_name}")
            print(
                f"   Current: {prediction.current_value:.2f}% "
                f"→ Predicted: {prediction.predicted_value:.2f}%"
            )
            print(f"   Confidence: {prediction.confidence:.1%}")
            print(f"   Time to issue: {prediction.time_to_issue}")
            print(f"   Auto-execute: {prediction.should_auto_execute}")
            print(f"   Recommended: {prediction.recommended_action.strategy}")

            # Submit feedback
            print("\n📚 Submitting feedback...")
            await integration.submit_prediction_feedback(
                prediction_id=prediction.prediction_id,
                actual_value=99.1,
                predicted_value=prediction.predicted_value,
                action_taken="scale_up",
                was_effective=True,
            )

            # Check model accuracy
            accuracy = integration.get_model_accuracy()
            print(f"\n📈 Model Accuracy:")
            print(f"   Total predictions: {accuracy['total_predictions']}")
            print(f"   Accuracy rate: {accuracy['accuracy_rate']:.1%}")
            print(f"   Avg confidence: {accuracy['avg_confidence']:.1%}")

        finally:
            await integration.close()

    asyncio.run(demo())
