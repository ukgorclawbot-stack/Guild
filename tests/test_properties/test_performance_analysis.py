"""Property-based tests for performance analysis functionality."""

import pytest
from hypothesis import given, strategies as st, assume, settings
from datetime import datetime, timedelta
import tempfile
import shutil
import uuid
from typing import List, Dict, Any

from meta_learning.analysis import (
    PerformanceAnalyzer,
    MetricCollector,
    PerformanceMetrics,
)
from meta_learning.strategy import LearningStrategy, StrategyRepository
from meta_learning.core.types import Domain, AlgorithmType


# Test data generators
@st.composite
def generate_performance_metrics(draw):
    """Generate random performance metrics for testing."""
    return PerformanceMetrics(
        execution_time_seconds=draw(st.floats(min_value=0.1, max_value=3600.0)),
        convergence_iterations=draw(st.integers(min_value=1, max_value=10000)),
        memory_usage_mb=draw(st.floats(min_value=10.0, max_value=16384.0)),
        cpu_utilization_percent=draw(st.floats(min_value=1.0, max_value=100.0)),
        accuracy=draw(st.floats(min_value=0.0, max_value=1.0)),
        precision=draw(st.one_of(st.none(), st.floats(min_value=0.0, max_value=1.0))),
        recall=draw(st.one_of(st.none(), st.floats(min_value=0.0, max_value=1.0))),
        f1_score=draw(st.one_of(st.none(), st.floats(min_value=0.0, max_value=1.0))),
        loss=draw(st.one_of(st.none(), st.floats(min_value=0.0, max_value=10.0))),
        convergence_speed=draw(st.floats(min_value=0.0, max_value=1.0)),
        stability_score=draw(st.floats(min_value=0.0, max_value=1.0)),
        final_convergence=draw(st.booleans()),
        memory_efficiency=draw(st.floats(min_value=0.0, max_value=1.0)),
        cpu_efficiency=draw(st.floats(min_value=0.0, max_value=1.0)),
        energy_efficiency=draw(
            st.one_of(st.none(), st.floats(min_value=0.0, max_value=1.0))
        ),
        transfer_effectiveness=draw(
            st.one_of(st.none(), st.floats(min_value=0.0, max_value=1.0))
        ),
        adaptation_speed=draw(
            st.one_of(st.none(), st.floats(min_value=0.0, max_value=1.0))
        ),
        generalization_score=draw(
            st.one_of(st.none(), st.floats(min_value=0.0, max_value=1.0))
        ),
        timestamp=draw(
            st.datetimes(
                min_value=datetime(2020, 1, 1), max_value=datetime(2030, 12, 31)
            )
        ),
        measurement_duration=draw(
            st.timedeltas(min_value=timedelta(seconds=1), max_value=timedelta(hours=24))
        ),
        task_id=draw(st.one_of(st.none(), st.text(min_size=1, max_size=50))),
        strategy_id=draw(st.one_of(st.none(), st.text(min_size=1, max_size=50))),
        domain=draw(st.one_of(st.none(), st.sampled_from(list(Domain)))),
        algorithm_type=draw(st.one_of(st.none(), st.sampled_from(list(AlgorithmType)))),
    )


@st.composite
def generate_learning_strategy(draw):
    """Generate random learning strategies for testing."""
    strategy_id = f"strategy_{draw(st.integers(min_value=1, max_value=10000))}"
    return LearningStrategy(
        id=strategy_id,
        name=f"Test Strategy {strategy_id}",
        description=draw(st.text(min_size=10, max_size=100)),
        algorithm_type=draw(st.sampled_from(list(AlgorithmType))),
        parameters=draw(
            st.dictionaries(
                st.text(min_size=1, max_size=20),
                st.one_of(st.floats(), st.integers(), st.text(max_size=50)),
                min_size=1,
                max_size=5,
            )
        ),
        domain_applicability=draw(
            st.lists(st.sampled_from(list(Domain)), min_size=1, max_size=3, unique=True)
        ),
    )


class TestPerformanceAnalysisProperties:
    """Property-based tests for performance analysis functionality."""

    def setup_method(self):
        """Set up test environment for each test."""
        import uuid

        self.temp_dir = tempfile.mkdtemp(suffix=f"_{uuid.uuid4().hex[:8]}")
        self.strategy_repository = StrategyRepository(self.temp_dir)
        self.performance_analyzer = PerformanceAnalyzer(
            strategy_repository=self.strategy_repository,
            config={"storage_path": f"{self.temp_dir}/performance"},
        )

    def teardown_method(self):
        """Clean up test environment after each test."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _create_fresh_analyzer(self):
        """Create a fresh analyzer with isolated storage for each property test."""
        import uuid

        temp_dir = tempfile.mkdtemp(suffix=f"_fresh_{uuid.uuid4().hex[:8]}")
        repository = StrategyRepository(temp_dir)
        analyzer = PerformanceAnalyzer(
            strategy_repository=repository,
            config={"storage_path": f"{temp_dir}/performance"},
        )
        return analyzer, temp_dir

    # Feature: meta-learning-architecture, Property 2: Comprehensive Performance Measurement
    @given(
        strategy=generate_learning_strategy(),
        performance_samples=st.lists(
            st.tuples(
                st.floats(min_value=0.0, max_value=1.0),  # accuracy
                st.one_of(st.none(), st.floats(min_value=0.0, max_value=10.0)),  # loss
                st.integers(min_value=0, max_value=1000),  # iteration
            ),
            min_size=1,
            max_size=20,
        ),
        final_accuracy=st.floats(min_value=0.0, max_value=1.0),
        convergence_iterations=st.integers(min_value=1, max_value=1000),
    )
    @settings(max_examples=50, deadline=None)
    def test_comprehensive_performance_measurement_property(
        self, strategy, performance_samples, final_accuracy, convergence_iterations
    ):
        """
        Property 2: Comprehensive Performance Measurement
        For any strategy execution with performance samples, the system should collect
        and store comprehensive metrics including accuracy, resource usage, convergence
        speed, and stability measures.
        """
        # Create fresh analyzer for this test run
        analyzer, temp_dir = self._create_fresh_analyzer()

        try:
            # Ensure unique strategy ID
            strategy.id = f"perf_test_strategy_{uuid.uuid4().hex[:8]}"

            # Add strategy to repository
            analyzer.strategy_repository.add_strategy(strategy)

            # Start performance measurement
            measurement_id = analyzer.start_performance_measurement(
                strategy=strategy, task_id=f"test_task_{uuid.uuid4().hex[:8]}"
            )

            # Record performance samples
            for i, (accuracy, loss, iteration) in enumerate(performance_samples):
                analyzer.record_performance_sample(
                    measurement_id=measurement_id,
                    accuracy=accuracy,
                    loss=loss,
                    iteration=iteration,
                    additional_metrics={
                        "sample_index": i,
                        "custom_metric": accuracy * 0.5,
                    },
                )

            # Complete measurement
            metrics = analyzer.complete_performance_measurement(
                measurement_id=measurement_id,
                final_accuracy=final_accuracy,
                convergence_iterations=convergence_iterations,
                converged=True,
                additional_metrics={
                    "test_context": "property_test",
                    "sample_count": len(performance_samples),
                },
            )

            # Property assertions - Comprehensive measurement validation
            assert isinstance(
                metrics, PerformanceMetrics
            ), "Measurement result must be PerformanceMetrics instance"

            # Core metrics must be present and valid
            assert metrics.execution_time_seconds > 0, "Execution time must be positive"
            assert (
                metrics.convergence_iterations == convergence_iterations
            ), "Convergence iterations must match input"
            assert metrics.memory_usage_mb > 0, "Memory usage must be positive"
            assert (
                0 <= metrics.cpu_utilization_percent <= 100
            ), "CPU utilization must be between 0 and 100"
            assert metrics.accuracy == final_accuracy, "Final accuracy must match input"

            # Derived metrics must be calculated
            assert (
                metrics.convergence_speed >= 0
            ), "Convergence speed must be non-negative"
            assert (
                0 <= metrics.stability_score <= 1
            ), "Stability score must be between 0 and 1"
            assert (
                metrics.memory_efficiency >= 0
            ), "Memory efficiency must be non-negative"
            assert metrics.cpu_efficiency >= 0, "CPU efficiency must be non-negative"

            # Metadata must be preserved
            assert metrics.strategy_id == strategy.id, "Strategy ID must be preserved"
            assert metrics.task_id is not None, "Task ID must be preserved"
            assert metrics.timestamp is not None, "Timestamp must be recorded"
            assert (
                metrics.measurement_duration.total_seconds() > 0
            ), "Measurement duration must be positive"

            # Verify metrics are stored in analyzer
            summary = analyzer.get_strategy_performance_summary(strategy.id)
            assert (
                summary is not None
            ), "Performance summary must be available after measurement"
            assert (
                summary["total_measurements"] == 1
            ), "Summary must reflect the completed measurement"
            assert (
                summary["accuracy"]["mean"] == final_accuracy
            ), "Summary accuracy must match measured value"

        finally:
            # Clean up
            shutil.rmtree(temp_dir, ignore_errors=True)

    # Feature: meta-learning-architecture, Property 3: Correct Strategy Ranking
    @given(
        strategies=st.lists(generate_learning_strategy(), min_size=2, max_size=8),
        metrics_per_strategy=st.lists(
            st.lists(generate_performance_metrics(), min_size=1, max_size=5),
            min_size=2,
            max_size=8,
        ),
    )
    @settings(max_examples=30, deadline=None)
    def test_correct_strategy_ranking_property(self, strategies, metrics_per_strategy):
        """
        Property 3: Correct Strategy Ranking
        For any set of strategies with performance metrics, the system should rank
        them correctly by effectiveness according to measured performance.
        """
        # Ensure we have matching numbers of strategies and metrics
        assume(len(strategies) == len(metrics_per_strategy))

        # Create fresh analyzer for this test run
        analyzer, temp_dir = self._create_fresh_analyzer()

        try:
            # Ensure unique strategy IDs and add to repository
            for i, strategy in enumerate(strategies):
                strategy.id = f"ranking_test_strategy_{i}_{uuid.uuid4().hex[:8]}"
                analyzer.strategy_repository.add_strategy(strategy)

                # Add performance metrics to analyzer's history
                for metrics in metrics_per_strategy[i]:
                    metrics.strategy_id = strategy.id
                    analyzer._performance_history[strategy.id].append(metrics)

            # Get strategy rankings
            rankings = analyzer.rank_strategies()

            # Property assertions
            assert len(rankings) == len(
                strategies
            ), "All strategies should be included in ranking"

            # Verify ranking order is correct (scores should be descending)
            for i in range(len(rankings) - 1):
                current_score = rankings[i][1]
                next_score = rankings[i + 1][1]
                assert (
                    current_score >= next_score
                ), f"Ranking order incorrect: {current_score} should be >= {next_score}"

            # Verify all strategies are present
            ranked_strategy_ids = {strategy.id for strategy, _ in rankings}
            expected_strategy_ids = {strategy.id for strategy in strategies}
            assert (
                ranked_strategy_ids == expected_strategy_ids
            ), "All strategies should be present in rankings"

            # Verify scores are reasonable (between 0 and 1)
            for strategy, score in rankings:
                assert (
                    0 <= score <= 1
                ), f"Strategy score {score} should be between 0 and 1"

            # Test domain-specific ranking if applicable
            domains = list(
                set(
                    domain
                    for strategy in strategies
                    for domain in strategy.domain_applicability
                )
            )

            if domains:
                domain_rankings = analyzer.rank_strategies(domain=domains[0])
                # Should only include strategies applicable to the domain
                for strategy, _ in domain_rankings:
                    assert (
                        domains[0] in strategy.domain_applicability
                    ), f"Strategy {strategy.name} should be applicable to domain {domains[0]}"

        finally:
            # Clean up
            shutil.rmtree(temp_dir, ignore_errors=True)

    # Feature: meta-learning-architecture, Property 5: Adaptive Strategy Selection
    @given(
        strategy=generate_learning_strategy(),
        initial_metrics=st.lists(
            generate_performance_metrics(), min_size=2, max_size=5
        ),
        updated_metrics=st.lists(
            generate_performance_metrics(), min_size=1, max_size=3
        ),
    )
    @settings(max_examples=30, deadline=None)
    def test_performance_tracking_adaptation_property(
        self, strategy, initial_metrics, updated_metrics
    ):
        """
        Property: Performance Tracking Adaptation
        For any strategy with evolving performance data, the system should update
        performance summaries and rankings to reflect new information.
        """
        # Create fresh analyzer for this test run
        analyzer, temp_dir = self._create_fresh_analyzer()

        try:
            # Ensure unique strategy ID
            strategy.id = f"adaptive_perf_test_{uuid.uuid4().hex[:8]}"
            analyzer.strategy_repository.add_strategy(strategy)

            # Add initial performance metrics
            for metrics in initial_metrics:
                metrics.strategy_id = strategy.id
                analyzer._performance_history[strategy.id].append(metrics)

            # Get initial performance summary
            initial_summary = analyzer.get_strategy_performance_summary(strategy.id)
            initial_measurement_count = initial_summary["total_measurements"]
            initial_accuracy_mean = initial_summary["accuracy"]["mean"]

            # Add updated metrics
            for metrics in updated_metrics:
                metrics.strategy_id = strategy.id
                analyzer._performance_history[strategy.id].append(metrics)

            # Invalidate cache to ensure fresh calculation
            analyzer._invalidate_cache(strategy.id)

            # Get updated performance summary
            updated_summary = analyzer.get_strategy_performance_summary(strategy.id)

            # Property assertions
            assert updated_summary[
                "total_measurements"
            ] == initial_measurement_count + len(
                updated_metrics
            ), "Measurement count should reflect added metrics"

            # Verify summary statistics are recalculated
            all_accuracies = [m.accuracy for m in initial_metrics + updated_metrics]
            expected_mean = sum(all_accuracies) / len(all_accuracies)

            assert (
                abs(updated_summary["accuracy"]["mean"] - expected_mean) < 0.001
            ), "Updated accuracy mean should reflect all metrics"

            # Verify the summary changed (unless by coincidence the means are identical)
            if len(set(all_accuracies)) > 1:  # If not all accuracies are the same
                summary_changed = (
                    updated_summary["accuracy"]["mean"] != initial_accuracy_mean
                    or updated_summary["total_measurements"]
                    != initial_measurement_count
                )
                assert (
                    summary_changed
                ), "Performance summary should change when new metrics are added"

            # Test performance trends if enough data
            if len(initial_metrics + updated_metrics) >= 3:
                trends = analyzer.get_performance_trends(strategy.id, days=365)
                assert (
                    trends is not None
                ), "Performance trends should be available with sufficient data"
                assert trends["measurement_count"] == len(
                    initial_metrics + updated_metrics
                ), "Trend analysis should include all measurements"

        finally:
            # Clean up
            shutil.rmtree(temp_dir, ignore_errors=True)

    # Feature: meta-learning-architecture, Property: Performance Comparison Validity
    @given(
        strategy_a=generate_learning_strategy(),
        strategy_b=generate_learning_strategy(),
        metrics_a=st.lists(generate_performance_metrics(), min_size=3, max_size=10),
        metrics_b=st.lists(generate_performance_metrics(), min_size=3, max_size=10),
    )
    @settings(max_examples=20, deadline=None)
    def test_performance_comparison_validity_property(
        self, strategy_a, strategy_b, metrics_a, metrics_b
    ):
        """
        Property: Performance Comparison Validity
        For any two strategies with sufficient performance data, the system should
        produce valid and consistent comparison results.
        """
        # Create fresh analyzer for this test run
        analyzer, temp_dir = self._create_fresh_analyzer()

        try:
            # Ensure unique strategy IDs
            strategy_a.id = f"comp_test_a_{uuid.uuid4().hex[:8]}"
            strategy_b.id = f"comp_test_b_{uuid.uuid4().hex[:8]}"

            # Add strategies to repository
            analyzer.strategy_repository.add_strategy(strategy_a)
            analyzer.strategy_repository.add_strategy(strategy_b)

            # Add performance metrics
            for metrics in metrics_a:
                metrics.strategy_id = strategy_a.id
                analyzer._performance_history[strategy_a.id].append(metrics)

            for metrics in metrics_b:
                metrics.strategy_id = strategy_b.id
                analyzer._performance_history[strategy_b.id].append(metrics)

            # Perform comparison
            comparison = analyzer.compare_strategies(strategy_a.id, strategy_b.id)

            # Property assertions
            assert (
                comparison is not None
            ), "Comparison should succeed with sufficient data"

            assert (
                comparison.strategy_a_id == strategy_a.id
            ), "Comparison should reference correct strategy A"
            assert (
                comparison.strategy_b_id == strategy_b.id
            ), "Comparison should reference correct strategy B"

            assert comparison.winner in [
                strategy_a.id,
                strategy_b.id,
            ], "Winner should be one of the compared strategies"

            assert (
                0 <= comparison.confidence <= 1
            ), "Confidence should be between 0 and 1"

            # Verify comparison metrics are reasonable
            assert isinstance(
                comparison.accuracy_difference, float
            ), "Accuracy difference should be a float"
            assert isinstance(
                comparison.efficiency_difference, float
            ), "Efficiency difference should be a float"
            assert isinstance(
                comparison.stability_difference, float
            ), "Stability difference should be a float"
            assert isinstance(
                comparison.overall_score_difference, float
            ), "Overall score difference should be a float"

            # Verify sample sizes are correct
            assert comparison.sample_size_a == len(
                metrics_a
            ), "Sample size A should match metrics count"
            assert comparison.sample_size_b == len(
                metrics_b
            ), "Sample size B should match metrics count"

            # Verify comparison consistency - if we swap strategies, winner should change
            # (unless they're exactly equal, which is very unlikely with random data)
            reverse_comparison = analyzer.compare_strategies(
                strategy_b.id, strategy_a.id
            )

            if abs(comparison.overall_score_difference) > 0.001:  # Not exactly equal
                # Winner should be swapped in reverse comparison
                if comparison.winner == strategy_a.id:
                    assert (
                        reverse_comparison.winner == strategy_b.id
                    ), "Reverse comparison should have opposite winner"
                else:
                    assert (
                        reverse_comparison.winner == strategy_a.id
                    ), "Reverse comparison should have opposite winner"

                # Score differences should have opposite signs
                assert (
                    comparison.overall_score_difference
                    * reverse_comparison.overall_score_difference
                ) <= 0, "Reverse comparison should have opposite score difference sign"

        finally:
            # Clean up
            shutil.rmtree(temp_dir, ignore_errors=True)

    # Feature: meta-learning-architecture, Property: Metrics Persistence
    @given(
        strategies=st.lists(generate_learning_strategy(), min_size=1, max_size=3),
        metrics_per_strategy=st.lists(
            st.lists(generate_performance_metrics(), min_size=1, max_size=3),
            min_size=1,
            max_size=3,
        ),
    )
    @settings(max_examples=15, deadline=None)
    def test_metrics_persistence_property(self, strategies, metrics_per_strategy):
        """
        Property: Metrics Persistence
        For any performance metrics stored in the analyzer, they should persist
        across analyzer restarts and maintain their integrity.
        """
        # Ensure we have matching numbers
        assume(len(strategies) == len(metrics_per_strategy))

        # Create fresh analyzer for this test run
        analyzer, temp_dir = self._create_fresh_analyzer()

        try:
            # Ensure unique strategy IDs and add to repository
            for i, strategy in enumerate(strategies):
                strategy.id = f"persist_test_strategy_{i}_{uuid.uuid4().hex[:8]}"
                analyzer.strategy_repository.add_strategy(strategy)

                # Add performance metrics
                for metrics in metrics_per_strategy[i]:
                    metrics.strategy_id = strategy.id
                    analyzer._performance_history[strategy.id].append(metrics)

            # Force save of performance data
            analyzer._save_performance_data()

            # Create new analyzer instance with same storage path
            new_analyzer = PerformanceAnalyzer(
                strategy_repository=StrategyRepository(temp_dir),
                config={"storage_path": f"{temp_dir}/performance"},
            )

            # Property assertions - data should be loaded
            for i, strategy in enumerate(strategies):
                # Check that performance history is loaded
                loaded_metrics = new_analyzer._performance_history.get(strategy.id, [])
                original_metrics = metrics_per_strategy[i]

                assert len(loaded_metrics) == len(
                    original_metrics
                ), f"All metrics should be loaded for strategy {strategy.id}"

                # Verify key metrics are preserved
                for orig, loaded in zip(original_metrics, loaded_metrics):
                    assert (
                        abs(orig.accuracy - loaded.accuracy) < 0.001
                    ), "Accuracy should be preserved"
                    assert (
                        abs(orig.execution_time_seconds - loaded.execution_time_seconds)
                        < 0.001
                    ), "Execution time should be preserved"
                    assert (
                        orig.strategy_id == loaded.strategy_id
                    ), "Strategy ID should be preserved"
                    assert (
                        orig.convergence_iterations == loaded.convergence_iterations
                    ), "Convergence iterations should be preserved"

                # Verify performance summary is consistent
                summary = new_analyzer.get_strategy_performance_summary(strategy.id)
                assert (
                    summary is not None
                ), "Performance summary should be available after reload"
                assert summary["total_measurements"] == len(
                    original_metrics
                ), "Summary should reflect correct measurement count"

        finally:
            # Clean up
            shutil.rmtree(temp_dir, ignore_errors=True)
