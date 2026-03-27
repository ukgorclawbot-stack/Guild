"""Tests for cost analytics and ML-based optimization.

Coverage:
- CostMetric and SLAMetric: Measurement data
- ProviderCostAnalysis: Per-provider analysis
- CostAnalyticsEngine: Analytics and tracking
- MachineLearningPredictor: ML-based recommendations
"""

import pytest
import time

from core.mesh_cost_analytics import (
    CostMetric,
    SLAMetric,
    ProviderCostAnalysis,
    CostAnalyticsEngine,
    MachineLearningPredictor,
)


class TestCostMetric:
    """Test cost metric."""

    def test_initialization(self):
        """Test creating cost metric."""
        now = time.time()
        metric = CostMetric(
            provider_key="hive/inst/comp",
            cost_per_unit=0.5,
            timestamp=now,
            metric_type="cpu",
            quantity=2.0,
        )

        assert metric.provider_key == "hive/inst/comp"
        assert metric.total_cost == 1.0  # 0.5 * 2.0

    def test_to_dict(self):
        """Test serialization."""
        now = time.time()
        metric = CostMetric(
            provider_key="hive/inst/comp",
            cost_per_unit=0.5,
            timestamp=now,
        )

        data = metric.to_dict()
        assert data["providerKey"] == "hive/inst/comp"
        assert data["totalCost"] == 0.5


class TestSLAMetric:
    """Test SLA metric."""

    def test_initialization(self):
        """Test creating SLA metric."""
        now = time.time()
        sla = SLAMetric(
            provider_key="hive/inst/comp",
            response_time_ms=150.0,
            availability_percent=99.8,
            error_rate_percent=0.05,
            timestamp=now,
        )

        assert sla.response_time_ms == 150.0
        assert sla.availability_percent == 99.8

    def test_is_compliant_pass(self):
        """Test SLA compliance check (pass)."""
        sla = SLAMetric(
            provider_key="p1",
            response_time_ms=150.0,
            availability_percent=99.8,
            error_rate_percent=0.05,
            timestamp=time.time(),
        )

        assert sla.is_compliant(
            target_latency_ms=200.0,
            target_availability=99.5,
            target_error_rate=0.1,
        )

    def test_is_compliant_fail(self):
        """Test SLA compliance check (fail)."""
        sla = SLAMetric(
            provider_key="p1",
            response_time_ms=300.0,
            availability_percent=99.0,
            error_rate_percent=0.5,
            timestamp=time.time(),
        )

        assert not sla.is_compliant(
            target_latency_ms=200.0,
            target_availability=99.5,
            target_error_rate=0.1,
        )

    def test_health_score(self):
        """Test health score calculation."""
        sla_good = SLAMetric(
            provider_key="p1",
            response_time_ms=100.0,
            availability_percent=100.0,
            error_rate_percent=0.0,
            timestamp=time.time(),
        )

        sla_poor = SLAMetric(
            provider_key="p2",
            response_time_ms=500.0,
            availability_percent=95.0,
            error_rate_percent=2.0,
            timestamp=time.time(),
        )

        score_good = sla_good.get_health_score()
        score_poor = sla_poor.get_health_score()

        assert score_good > score_poor


class TestProviderCostAnalysis:
    """Test provider cost analysis."""

    def test_initialization(self):
        """Test creating analysis."""
        analysis = ProviderCostAnalysis(provider_key="p1")
        assert analysis.provider_key == "p1"
        assert analysis.total_cost == 0.0

    def test_add_metric(self):
        """Test adding cost metric."""
        analysis = ProviderCostAnalysis(provider_key="p1")

        metric1 = CostMetric("p1", 0.5, time.time(), quantity=2.0)
        metric2 = CostMetric("p1", 0.5, time.time(), quantity=3.0)

        analysis.add_metric(metric1)
        analysis.add_metric(metric2)

        assert analysis.total_cost == 2.5  # 1.0 + 1.5
        assert analysis.avg_cost == 1.25

    def test_cost_trend(self):
        """Test cost trend calculation."""
        analysis = ProviderCostAnalysis(provider_key="p1")

        # Add increasing costs
        for i in range(20):
            metric = CostMetric("p1", 0.5, time.time(), quantity=float(i + 1))
            analysis.add_metric(metric)

        # Trend should be positive (increasing)
        assert analysis.cost_trend > 0

    def test_forecast_cost(self):
        """Test cost forecasting."""
        analysis = ProviderCostAnalysis(provider_key="p1")

        # Add some baseline metrics
        for i in range(10):
            metric = CostMetric("p1", 0.5, time.time())
            analysis.add_metric(metric)

        forecast = analysis.get_forecast_cost(5)
        assert forecast > 0

    def test_sla_health_score(self):
        """Test SLA health score averaging."""
        analysis = ProviderCostAnalysis(provider_key="p1")

        sla_good = SLAMetric("p1", 100.0, 100.0, 0.0, time.time())
        sla_poor = SLAMetric("p1", 500.0, 90.0, 2.0, time.time())

        analysis.add_sla_metric(sla_good)
        analysis.add_sla_metric(sla_poor)

        assert analysis.avg_health_score > 0.5  # Average of good and poor


class TestCostAnalyticsEngine:
    """Test cost analytics engine."""

    def test_initialization(self):
        """Test engine initialization."""
        engine = CostAnalyticsEngine()
        assert len(engine.analyses) == 0

    def test_track_cost(self):
        """Test tracking costs."""
        engine = CostAnalyticsEngine()

        metric = CostMetric("p1", 0.5, time.time())
        engine.track_cost(metric)

        assert "p1" in engine.analyses

    def test_track_sla(self):
        """Test tracking SLA."""
        engine = CostAnalyticsEngine()

        sla = SLAMetric("p1", 150.0, 99.8, 0.05, time.time())
        engine.track_sla(sla)

        assert "p1" in engine.analyses

    def test_baseline_cost(self):
        """Test setting baseline cost."""
        engine = CostAnalyticsEngine()

        engine.set_baseline_cost("p1", 1.0)
        assert engine.cost_baseline["p1"] == 1.0

    def test_cost_efficiency(self):
        """Test cost efficiency calculation."""
        engine = CostAnalyticsEngine()

        # Track metrics
        for _ in range(5):
            metric = CostMetric("p1", 0.5, time.time())
            engine.track_cost(metric)

        # Set baseline
        engine.set_baseline_cost("p1", 1.0)

        efficiency = engine.get_cost_efficiency("p1")
        # Actual (0.5) < baseline (1.0), so efficiency > 0.5
        assert efficiency > 0.5

    def test_value_score(self):
        """Test value score (health + cost)."""
        engine = CostAnalyticsEngine()

        # Track cost
        metric = CostMetric("p1", 0.5, time.time())
        engine.track_cost(metric)

        # Track SLA
        sla = SLAMetric("p1", 150.0, 99.8, 0.05, time.time())
        engine.track_sla(sla)

        value = engine.get_value_score("p1")
        assert 0.0 <= value <= 1.0

    def test_detect_cost_anomalies(self):
        """Test anomaly detection."""
        engine = CostAnalyticsEngine()

        # Track normal costs
        for i in range(10):
            metric = CostMetric("p1", 0.5, time.time())
            engine.track_cost(metric)

        # Track spike
        spike = CostMetric("p1", 10.0, time.time())
        engine.track_cost(spike)

        anomalies = engine.detect_cost_anomalies("p1", threshold_std_devs=1.0)
        assert len(anomalies) >= 1

    def test_generate_recommendations(self):
        """Test generating optimization recommendations."""
        engine = CostAnalyticsEngine()

        # Track increasing costs (rising trend)
        for i in range(20):
            metric = CostMetric("p1", float(i + 1) * 0.1, time.time())
            engine.track_cost(metric)

        recommendations = engine.generate_optimization_recommendations()
        assert len(recommendations) >= 1

    def test_get_stats(self):
        """Test getting statistics."""
        engine = CostAnalyticsEngine()

        metric = CostMetric("p1", 0.5, time.time())
        engine.track_cost(metric)

        stats = engine.get_stats()
        assert stats["total_providers"] == 1
        assert stats["total_cost_tracked"] == 0.5


class TestMachineLearningPredictor:
    """Test ML-based predictor."""

    def test_initialization(self):
        """Test predictor initialization."""
        engine = CostAnalyticsEngine()
        predictor = MachineLearningPredictor(engine)
        assert predictor.engine == engine

    def test_predict_best_provider_by_value(self):
        """Test predicting best provider by value."""
        engine = CostAnalyticsEngine()
        predictor = MachineLearningPredictor(engine)

        # Track p1: poor value (high cost, low health)
        for _ in range(5):
            engine.track_cost(CostMetric("p1", 5.0, time.time()))
        engine.track_sla(SLAMetric("p1", 500.0, 90.0, 2.0, time.time()))

        # Track p2: good value (low cost, high health)
        for _ in range(5):
            engine.track_cost(CostMetric("p2", 0.5, time.time()))
        engine.track_sla(SLAMetric("p2", 100.0, 99.8, 0.05, time.time()))

        best = predictor.predict_best_provider(["p1", "p2"], "value")
        assert best == "p2"

    def test_predict_best_provider_by_cost(self):
        """Test predicting best provider by cost."""
        engine = CostAnalyticsEngine()
        predictor = MachineLearningPredictor(engine)

        engine.track_cost(CostMetric("p1", 5.0, time.time()))
        engine.track_cost(CostMetric("p2", 0.5, time.time()))

        best = predictor.predict_best_provider(["p1", "p2"], "cost")
        assert best == "p2"

    def test_predict_cost_trend(self):
        """Test cost trend prediction."""
        engine = CostAnalyticsEngine()
        predictor = MachineLearningPredictor(engine)

        # Track increasing costs
        for i in range(10):
            metric = CostMetric("p1", float(i + 1) * 0.1, time.time())
            engine.track_cost(metric)

        predictions = predictor.predict_cost_trend("p1", 5)
        assert len(predictions) == 5
        assert all(p >= 0 for p in predictions)

    def test_recommend_provider_for_requirements(self):
        """Test recommending provider by requirements."""
        engine = CostAnalyticsEngine()
        predictor = MachineLearningPredictor(engine)

        # p1: high cost, good health
        for _ in range(5):
            engine.track_cost(CostMetric("p1", 5.0, time.time()))
        engine.track_sla(SLAMetric("p1", 100.0, 99.8, 0.05, time.time()))

        # p2: low cost, low health
        for _ in range(5):
            engine.track_cost(CostMetric("p2", 0.5, time.time()))
        engine.track_sla(SLAMetric("p2", 500.0, 95.0, 2.0, time.time()))

        # High health requirement -> p1
        recommended = predictor.recommend_provider_for_requirements(
            ["p1", "p2"],
            min_health_score=0.8,
        )
        assert recommended == "p1"

    def test_recommend_provider_by_budget(self):
        """Test recommending provider by budget."""
        engine = CostAnalyticsEngine()
        predictor = MachineLearningPredictor(engine)

        engine.track_cost(CostMetric("p1", 5.0, time.time()))
        engine.track_cost(CostMetric("p2", 0.5, time.time()))

        # Budget constraint excludes p1
        recommended = predictor.recommend_provider_for_requirements(
            ["p1", "p2"],
            max_budget=1.0,
        )
        assert recommended == "p2"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
