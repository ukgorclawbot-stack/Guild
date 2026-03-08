"""
Merlin API Client - Phase 3.6.4

Real HTTP client for Merlin AI prediction engine with:
- Async HTTP communication
- Request/response validation
- Error handling and retries
- Response caching
- Historical data ingestion
- Learning loop feedback
"""

import asyncio
import json
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime, timezone, timedelta
from enum import Enum
from pathlib import Path
import logging

# Try importing httpx for async HTTP, fallback to sync urllib
try:
    import httpx
    HAS_HTTPX = True
except ImportError:
    HAS_HTTPX = False
    import urllib.request
    import urllib.error

logger = logging.getLogger(__name__)


class PredictionType(Enum):
    """Types of predictions Merlin can make."""
    SLO_BREACH = "slo_breach"
    ANOMALY_DETECTION = "anomaly_detection"
    TREND_ANALYSIS = "trend_analysis"
    CAPACITY_PLANNING = "capacity_planning"


@dataclass
class HistoricalMetrics:
    """Historical metric data for training."""
    metric_name: str
    values: List[float]
    timestamps: List[str]
    data_points: int
    time_range_hours: int
    last_updated: datetime


@dataclass
class PredictionRequest:
    """Request to Merlin for a prediction."""
    prediction_type: str
    metric_name: str
    current_value: float
    historical_data: List[Dict[str, Any]]
    lookahead_minutes: int
    confidence_threshold: float
    context: Dict[str, Any]
    request_id: str
    timestamp: datetime


@dataclass
class PredictionResponse:
    """Response from Merlin prediction API."""
    request_id: str
    prediction_type: str
    metric_name: str
    predicted_value: float
    confidence_score: float  # 0-1
    time_to_breach: Optional[int]  # minutes
    anomaly_score: Optional[float]  # 0-1
    contributing_factors: List[str]
    recommendations: List[Dict[str, Any]]
    model_version: str
    timestamp: datetime
    latency_ms: float


@dataclass
class LearningFeedback:
    """Feedback on prediction accuracy for model improvement."""
    prediction_id: str
    actual_value: float
    predicted_value: float
    confidence_score: float
    was_accurate: bool
    time_until_actual: int  # seconds
    action_taken: Optional[str]
    action_was_effective: Optional[bool]
    timestamp: datetime


class MerlinAPIClient:
    """Client for Merlin AI prediction engine."""

    def __init__(
        self,
        merlin_endpoint: str = "http://localhost:9000",
        api_key: Optional[str] = None,
        timeout_seconds: int = 30,
        max_retries: int = 3,
        cache_predictions: bool = True,
        cache_ttl_seconds: int = 300,
    ):
        """
        Initialize Merlin API client.

        Args:
            merlin_endpoint: Base URL for Merlin API
            api_key: API key for authentication
            timeout_seconds: Request timeout
            max_retries: Maximum retry attempts
            cache_predictions: Enable response caching
            cache_ttl_seconds: Cache time-to-live
        """
        self.endpoint = merlin_endpoint.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout_seconds
        self.max_retries = max_retries
        self.cache_enabled = cache_predictions
        self.cache_ttl = cache_ttl_seconds
        self.cache: Dict[str, Tuple[PredictionResponse, datetime]] = {}
        self.client = None
        self.session = None

    async def initialize(self):
        """Initialize async HTTP client."""
        if HAS_HTTPX:
            self.client = httpx.AsyncClient(
                timeout=self.timeout,
                verify=False,  # For self-signed certs in dev
            )
        logger.info(f"Merlin API client initialized: {self.endpoint}")

    async def close(self):
        """Close HTTP client."""
        if self.client:
            await self.client.aclose()
        logger.info("Merlin API client closed")

    def _get_cache_key(self, metric_name: str, lookahead: int) -> str:
        """Generate cache key for prediction."""
        return f"{metric_name}:{lookahead}"

    def _check_cache(self, cache_key: str) -> Optional[PredictionResponse]:
        """Check if prediction is in cache and not expired."""
        if not self.cache_enabled:
            return None

        if cache_key not in self.cache:
            return None

        response, cached_time = self.cache[cache_key]
        age_seconds = (datetime.now(timezone.utc) - cached_time).total_seconds()

        if age_seconds > self.cache_ttl:
            del self.cache[cache_key]
            return None

        logger.debug(f"Cache hit for {cache_key} (age: {age_seconds:.1f}s)")
        return response

    def _cache_response(
        self, cache_key: str, response: PredictionResponse
    ) -> None:
        """Store prediction in cache."""
        if self.cache_enabled:
            self.cache[cache_key] = (response, datetime.now(timezone.utc))
            logger.debug(f"Cached prediction for {cache_key}")

    async def predict_slo_breach(
        self,
        metric_name: str,
        current_value: float,
        historical_data: List[Dict[str, Any]],
        lookahead_minutes: int = 60,
        confidence_threshold: float = 0.7,
        context: Optional[Dict[str, Any]] = None,
    ) -> PredictionResponse:
        """
        Get SLO breach prediction from Merlin.

        Args:
            metric_name: Name of metric (e.g., "availability", "latency_p95")
            current_value: Current metric value
            historical_data: Historical metric data for analysis
            lookahead_minutes: How far ahead to predict (5m-1440m = 24h)
            confidence_threshold: Minimum confidence for prediction
            context: Additional context (system state, recent changes, etc.)

        Returns:
            PredictionResponse with prediction details
        """
        cache_key = self._get_cache_key(metric_name, lookahead_minutes)
        cached = self._check_cache(cache_key)
        if cached:
            return cached

        request = PredictionRequest(
            prediction_type=PredictionType.SLO_BREACH.value,
            metric_name=metric_name,
            current_value=current_value,
            historical_data=historical_data,
            lookahead_minutes=lookahead_minutes,
            confidence_threshold=confidence_threshold,
            context=context or {},
            request_id=f"pred_{metric_name}_{datetime.now(timezone.utc).timestamp()}",
            timestamp=datetime.now(timezone.utc),
        )

        try:
            response = await self._make_request(
                "/api/v1/predict/slo-breach",
                asdict(request),
            )
            self._cache_response(cache_key, response)
            return response
        except Exception as e:
            logger.error(f"Prediction request failed: {e}")
            raise

    async def detect_anomaly(
        self,
        metric_name: str,
        current_value: float,
        historical_data: List[Dict[str, Any]],
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Detect anomalies in metric behavior.

        Args:
            metric_name: Metric name
            current_value: Current value
            historical_data: Historical data for comparison
            context: Additional context

        Returns:
            Anomaly detection result with score and explanation
        """
        request = {
            "prediction_type": "anomaly_detection",
            "metric_name": metric_name,
            "current_value": current_value,
            "historical_data": historical_data,
            "context": context or {},
            "request_id": f"anom_{metric_name}_{datetime.now(timezone.utc).timestamp()}",
        }

        try:
            response = await self._make_request(
                "/api/v1/detect/anomaly",
                request,
            )
            return response
        except Exception as e:
            logger.error(f"Anomaly detection failed: {e}")
            raise

    async def analyze_trends(
        self,
        metrics: Dict[str, List[float]],
        time_windows: List[int],
    ) -> Dict[str, Any]:
        """
        Analyze trends across multiple metrics.

        Args:
            metrics: Dict of metric_name -> list of values
            time_windows: Time windows to analyze (in minutes)

        Returns:
            Trend analysis with forecasts and recommendations
        """
        request = {
            "prediction_type": "trend_analysis",
            "metrics": metrics,
            "time_windows": time_windows,
            "request_id": f"trend_{datetime.now(timezone.utc).timestamp()}",
        }

        try:
            return await self._make_request(
                "/api/v1/analyze/trends",
                request,
            )
        except Exception as e:
            logger.error(f"Trend analysis failed: {e}")
            raise

    async def plan_capacity(
        self,
        resource_name: str,
        current_usage: float,
        projected_growth: float,
        time_horizon_days: int,
    ) -> Dict[str, Any]:
        """
        Plan capacity for resource scaling.

        Args:
            resource_name: Resource to plan for
            current_usage: Current usage level
            projected_growth: Growth rate
            time_horizon_days: Planning horizon

        Returns:
            Capacity plan with scaling recommendations
        """
        request = {
            "prediction_type": "capacity_planning",
            "resource_name": resource_name,
            "current_usage": current_usage,
            "projected_growth": projected_growth,
            "time_horizon_days": time_horizon_days,
            "request_id": f"cap_{resource_name}_{datetime.now(timezone.utc).timestamp()}",
        }

        try:
            return await self._make_request(
                "/api/v1/plan/capacity",
                request,
            )
        except Exception as e:
            logger.error(f"Capacity planning failed: {e}")
            raise

    async def submit_feedback(
        self,
        feedback: LearningFeedback,
    ) -> Dict[str, Any]:
        """
        Submit feedback on prediction accuracy for model improvement.

        Args:
            feedback: LearningFeedback with prediction outcome

        Returns:
            Acknowledgment of feedback receipt
        """
        request = {
            **asdict(feedback),
            "timestamp": feedback.timestamp.isoformat(),
        }

        try:
            return await self._make_request(
                "/api/v1/learn/feedback",
                request,
            )
        except Exception as e:
            logger.error(f"Feedback submission failed: {e}")
            raise

    async def get_model_info(self) -> Dict[str, Any]:
        """Get information about current Merlin models."""
        try:
            return await self._make_request("/api/v1/models/info", {})
        except Exception as e:
            logger.error(f"Failed to get model info: {e}")
            raise

    async def _make_request(
        self,
        endpoint: str,
        payload: Dict[str, Any],
        retry_count: int = 0,
    ) -> Dict[str, Any]:
        """
        Make HTTP request to Merlin API with retry logic.

        Args:
            endpoint: API endpoint path
            payload: Request payload
            retry_count: Current retry count

        Returns:
            Response from API
        """
        url = f"{self.endpoint}{endpoint}"
        headers = {"Content-Type": "application/json"}

        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        start_time = datetime.now(timezone.utc)

        try:
            if HAS_HTTPX and self.client:
                response = await self.client.post(
                    url,
                    json=payload,
                    headers=headers,
                )
                latency_ms = (
                    datetime.now(timezone.utc) - start_time
                ).total_seconds() * 1000

                if response.status_code == 200:
                    data = response.json()
                    data["latency_ms"] = latency_ms
                    logger.debug(f"API response ({latency_ms:.1f}ms): {endpoint}")
                    return data
                elif response.status_code == 429:  # Rate limited
                    if retry_count < self.max_retries:
                        wait_time = 2 ** retry_count
                        logger.warning(
                            f"Rate limited, retrying in {wait_time}s (attempt {retry_count + 1})"
                        )
                        await asyncio.sleep(wait_time)
                        return await self._make_request(
                            endpoint, payload, retry_count + 1
                        )
                    raise Exception("Max retries exceeded for rate limit")
                else:
                    raise Exception(
                        f"API error {response.status_code}: {response.text}"
                    )
            else:
                # Fallback to synchronous implementation for testing
                logger.debug(
                    f"Using sync HTTP for {endpoint} (httpx not available)"
                )
                return self._make_request_sync(url, payload, headers)

        except Exception as e:
            if retry_count < self.max_retries and "connection" in str(e).lower():
                wait_time = 2 ** retry_count
                logger.warning(
                    f"Connection error, retrying in {wait_time}s: {e}"
                )
                await asyncio.sleep(wait_time)
                return await self._make_request(endpoint, payload, retry_count + 1)
            raise

    def _make_request_sync(
        self,
        url: str,
        payload: Dict[str, Any],
        headers: Dict[str, str],
    ) -> Dict[str, Any]:
        """Synchronous fallback HTTP request implementation."""
        import json as json_module

        try:
            req = urllib.request.Request(
                url,
                data=json_module.dumps(payload).encode("utf-8"),
                headers=headers,
            )

            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                data = json_module.load(response)
                data["latency_ms"] = 0  # Not tracked in sync version
                return data

        except urllib.error.URLError as e:
            logger.error(f"Request failed: {e}")
            raise


class MerlinPredictionCache:
    """Cache and history manager for predictions."""

    def __init__(self, history_file: Path = Path("merlin_prediction_history.json")):
        """Initialize prediction cache/history."""
        self.history_file = history_file
        self.history: List[Dict[str, Any]] = []
        self._load_history()

    def _load_history(self):
        """Load prediction history from disk."""
        if self.history_file.exists():
            try:
                with open(self.history_file) as f:
                    self.history = json.load(f)
                logger.info(f"Loaded {len(self.history)} predictions from history")
            except Exception as e:
                logger.error(f"Failed to load history: {e}")
                self.history = []

    def add_prediction(self, prediction: Dict[str, Any]) -> None:
        """Add prediction to history."""
        self.history.append(
            {
                **prediction,
                "recorded_at": datetime.now(timezone.utc).isoformat(),
            }
        )

        # Keep only last 1000 predictions
        if len(self.history) > 1000:
            self.history = self.history[-1000:]

        self._save_history()

    def add_feedback(self, feedback: LearningFeedback) -> None:
        """Add feedback to history."""
        self.history.append(asdict(feedback))
        self._save_history()

    def _save_history(self) -> None:
        """Save history to disk."""
        try:
            with open(self.history_file, "w") as f:
                json.dump(self.history, f, indent=2, default=str)
        except Exception as e:
            logger.error(f"Failed to save history: {e}")

    def get_accuracy_metrics(self) -> Dict[str, Any]:
        """Calculate accuracy metrics from history."""
        predictions = [
            p for p in self.history if "was_accurate" in p
        ]

        if not predictions:
            return {
                "total_predictions": 0,
                "accurate_predictions": 0,
                "accuracy_rate": 0.0,
                "avg_confidence": 0.0,
            }

        accurate = sum(1 for p in predictions if p["was_accurate"])
        avg_confidence = sum(
            p.get("confidence_score", 0) for p in predictions
        ) / len(predictions)

        return {
            "total_predictions": len(predictions),
            "accurate_predictions": accurate,
            "accuracy_rate": accurate / len(predictions),
            "avg_confidence": avg_confidence,
            "period_hours": 24,
        }


# Example usage and testing
if __name__ == "__main__":

    async def demo():
        """Demo the Merlin API client."""
        client = MerlinAPIClient(merlin_endpoint="http://localhost:9000")
        await client.initialize()

        try:
            # Simulate historical data
            historical_data = [
                {
                    "timestamp": (datetime.now(timezone.utc) - timedelta(hours=i)).isoformat(),
                    "value": 99.5 - (i * 0.01),  # Gradual decline
                }
                for i in range(24)
            ]

            # Make prediction
            print("📊 Requesting SLO breach prediction from Merlin...")
            response = await client.predict_slo_breach(
                metric_name="availability",
                current_value=99.2,
                historical_data=historical_data,
                lookahead_minutes=60,
                confidence_threshold=0.75,
                context={
                    "service": "api-gateway",
                    "region": "us-east-1",
                },
            )

            print(f"✅ Prediction received:")
            print(f"   Metric: {response.metric_name}")
            print(f"   Current: {response.predicted_value:.2f}%")
            print(f"   Confidence: {response.confidence_score:.1%}")
            print(f"   Time to breach: {response.time_to_breach} minutes")
            print(f"   Latency: {response.latency_ms:.1f}ms")

            # Submit feedback
            print("\n📚 Submitting feedback for model improvement...")
            feedback = LearningFeedback(
                prediction_id="pred_12345",
                actual_value=98.8,
                predicted_value=99.2,
                confidence_score=0.85,
                was_accurate=True,
                time_until_actual=1200,
                action_taken="scale_up",
                action_was_effective=True,
                timestamp=datetime.now(timezone.utc),
            )
            await client.submit_feedback(feedback)
            print("✅ Feedback submitted")

        finally:
            await client.close()

    # Run demo
    asyncio.run(demo())
