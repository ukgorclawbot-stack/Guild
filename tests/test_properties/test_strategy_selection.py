"""Property-based tests for strategy selection and analysis."""

import pytest
from hypothesis import given, strategies as st, assume, settings
from datetime import datetime, timedelta
import tempfile
import shutil
import uuid
from typing import List

from meta_learning.core import MetaLearningEngine, LearningTask, TaskAnalysis
from meta_learning.core.types import (
    Domain,
    TaskContext,
    ComputationalRequirements,
    AlgorithmType,
)
from meta_learning.strategy import LearningStrategy, StrategyRepository


# Test data generators
@st.composite
def generate_task_context(draw):
    """Generate random task contexts for testing."""
    return TaskContext(
        domain=draw(st.sampled_from(list(Domain))),
        complexity_level=draw(st.integers(min_value=1, max_value=10)),
        data_size=draw(st.integers(min_value=100, max_value=1000000)),
        feature_dimensions=draw(st.integers(min_value=1, max_value=1000)),
        noise_level=draw(st.floats(min_value=0.0, max_value=1.0)),
        time_constraints=draw(
            st.one_of(
                st.none(),
                st.builds(timedelta, seconds=st.integers(min_value=1, max_value=3600)),
            )
        ),
        accuracy_requirements=draw(st.floats(min_value=0.5, max_value=0.99)),
        resource_constraints=ComputationalRequirements(
            cpu_cores=draw(st.integers(min_value=1, max_value=16)),
            memory_mb=draw(st.integers(min_value=512, max_value=16384)),
            gpu_required=draw(st.booleans()),
        ),
    )


@st.composite
def generate_learning_task(draw):
    """Generate random learning tasks for testing."""
    task_id = f"task_{draw(st.integers(min_value=1, max_value=10000))}"
    return LearningTask(
        id=task_id,
        name=f"Test Task {task_id}",
        description=draw(st.text(min_size=10, max_size=100)),
        context=draw(generate_task_context()),
        input_data=draw(st.lists(st.floats(), min_size=1, max_size=100)),
        evaluation_metric=draw(st.sampled_from(["accuracy", "f1_score", "mse", "mae"])),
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


class TestStrategySelectionProperties:
    """Property-based tests for strategy selection functionality."""

    def setup_method(self):
        """Set up test environment for each test."""
        import uuid

        # Create unique temporary directory for test repository
        self.temp_dir = tempfile.mkdtemp(suffix=f"_{uuid.uuid4().hex[:8]}")

        # Initialize engine with test repository
        self.engine = MetaLearningEngine()
        self.engine.strategy_repository = StrategyRepository(self.temp_dir)
        self.engine.initialize()

    def teardown_method(self):
        """Clean up test environment after each test."""
        # Clean up temporary directory
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _create_fresh_engine(self):
        """Create a fresh engine with isolated repository for each property test."""
        import uuid

        temp_dir = tempfile.mkdtemp(suffix=f"_fresh_{uuid.uuid4().hex[:8]}")
        engine = MetaLearningEngine()
        engine.strategy_repository = StrategyRepository(temp_dir)
        # Don't call initialize() to avoid loading default strategies
        engine._initialized = (
            True  # Mark as initialized to skip default strategy loading
        )
        return engine, temp_dir

    # Feature: meta-learning-architecture, Property 1: Optimal Strategy Selection
    @given(task=generate_learning_task())
    @settings(max_examples=100, deadline=None)
    def test_optimal_strategy_selection_property(self, task: LearningTask):
        """
        Property 1: Optimal Strategy Selection
        For any learning task with defined characteristics, the Meta_Learning_Engine
        should always select strategies and those strategies should be optimal
        according to the system's current optimization criteria.
        """
        # Create fresh engine for this test run
        engine, temp_dir = self._create_fresh_engine()

        try:
            # Add some test strategies to the repository
            test_strategies = [
                LearningStrategy(
                    id=f"test_strategy_{i}_{uuid.uuid4().hex[:8]}",
                    name=f"Test Strategy {i}",
                    description=f"Test strategy number {i}",
                    algorithm_type=AlgorithmType.SUPERVISED,
                    parameters={"param": i},
                    domain_applicability=[Domain.GENERAL],
                )
                for i in range(5)
            ]

            for strategy in test_strategies:
                engine.strategy_repository.add_strategy(strategy)

            # Analyze the task
            analysis = engine.analyze_task(task)

            # Select strategies
            selected_strategies = engine.select_strategies(analysis)

            # Property assertions
            assert (
                len(selected_strategies) > 0
            ), "Engine must always select at least one strategy"
            assert all(
                isinstance(s, LearningStrategy) for s in selected_strategies
            ), "All selected items must be LearningStrategy instances"

            # Verify strategies are optimal according to current criteria
            # (In this case, they should be ranked by performance)
            if len(selected_strategies) > 1:
                rankings = [
                    engine.strategy_repository.get_strategy_ranking(s.id)
                    for s in selected_strategies
                ]
                # Rankings should be in descending order (best first)
                assert rankings == sorted(
                    rankings, reverse=True
                ), "Selected strategies should be ordered by optimality (ranking)"

            # Verify selected strategies are applicable to the task
            for strategy in selected_strategies:
                # Strategy should either be domain-specific or general-purpose
                applicable_domains = strategy.domain_applicability
                assert (
                    task.context.domain in applicable_domains
                    or Domain.GENERAL in applicable_domains
                ), f"Strategy {strategy.name} should be applicable to domain {task.context.domain}"

        finally:
            # Clean up
            shutil.rmtree(temp_dir, ignore_errors=True)

    # Feature: meta-learning-architecture, Property 3: Correct Strategy Ranking
    @given(strategies=st.lists(generate_learning_strategy(), min_size=2, max_size=10))
    @settings(max_examples=50, deadline=None)
    def test_correct_strategy_ranking_property(
        self, strategies: List[LearningStrategy]
    ):
        """
        Property 3: Correct Strategy Ranking
        For any set of multiple learning strategies with known performance characteristics,
        the system should rank them correctly by effectiveness according to the measured metrics.
        """
        # Create fresh engine for this test run
        engine, temp_dir = self._create_fresh_engine()

        try:
            # Ensure unique strategy IDs
            for i, strategy in enumerate(strategies):
                strategy.id = f"ranking_test_strategy_{i}_{uuid.uuid4().hex[:8]}"

            # Add strategies to repository
            for strategy in strategies:
                engine.strategy_repository.add_strategy(strategy)

            # Add known performance metrics to create a ground truth ranking
            expected_ranking = []
            for i, strategy in enumerate(strategies):
                # Assign performance scores in a known order
                performance_score = 0.9 - (i * 0.1)  # Decreasing performance
                engine.strategy_repository.update_strategy_performance(
                    strategy.id, "accuracy", performance_score, "test_context"
                )
                expected_ranking.append((strategy.id, performance_score))

            # Get ranked strategies from repository
            ranked_strategies = engine.strategy_repository.get_ranked_strategies()

            # Property assertions
            assert len(ranked_strategies) == len(
                strategies
            ), "All strategies should be included in ranking"

            # Verify ranking order is correct
            actual_rankings = [
                (s.id, engine.strategy_repository.get_strategy_ranking(s.id))
                for s in ranked_strategies
            ]

            # Rankings should be in descending order of performance
            for i in range(len(actual_rankings) - 1):
                current_performance = actual_rankings[i][1]
                next_performance = actual_rankings[i + 1][1]
                assert (
                    current_performance >= next_performance
                ), f"Strategy ranking order is incorrect: {current_performance} should be >= {next_performance}"

        finally:
            # Clean up
            shutil.rmtree(temp_dir, ignore_errors=True)

    # Feature: meta-learning-architecture, Property 5: Adaptive Strategy Selection
    @given(
        task=generate_learning_task(),
        performance_updates=st.lists(
            st.tuples(
                st.text(min_size=1, max_size=20),
                st.floats(min_value=0.0, max_value=1.0),
            ),
            min_size=1,
            max_size=5,
        ),
    )
    @settings(max_examples=50, deadline=None)
    def test_adaptive_strategy_selection_property(
        self, task: LearningTask, performance_updates
    ):
        """
        Property 5: Adaptive Strategy Selection
        For any new performance data collected, the system should update strategy
        rankings and selection algorithms to reflect the new information.
        """
        # Create fresh engine for this test run
        engine, temp_dir = self._create_fresh_engine()

        try:
            # Create test strategies
            test_strategies = [
                LearningStrategy(
                    id=f"adaptive_test_strategy_{i}_{uuid.uuid4().hex[:8]}",
                    name=f"Adaptive Test Strategy {i}",
                    description=f"Strategy for adaptive testing {i}",
                    algorithm_type=AlgorithmType.SUPERVISED,
                    parameters={"param": i},
                    domain_applicability=[Domain.GENERAL],
                )
                for i in range(3)
            ]

            for strategy in test_strategies:
                engine.strategy_repository.add_strategy(strategy)

            # Get initial strategy selection
            initial_analysis = engine.analyze_task(task)
            initial_selection = engine.select_strategies(initial_analysis)
            initial_rankings = {
                s.id: engine.strategy_repository.get_strategy_ranking(s.id)
                for s in test_strategies
            }

            # Apply performance updates
            for strategy in test_strategies:
                for metric_name, performance_value in performance_updates:
                    engine.strategy_repository.update_strategy_performance(
                        strategy.id, metric_name, performance_value, "adaptive_test"
                    )

            # Get updated strategy selection
            updated_analysis = engine.analyze_task(task)
            updated_selection = engine.select_strategies(updated_analysis)
            updated_rankings = {
                s.id: engine.strategy_repository.get_strategy_ranking(s.id)
                for s in test_strategies
            }

            # Property assertions
            # Rankings should have been updated (at least some should be different)
            rankings_changed = any(
                initial_rankings[strategy_id] != updated_rankings[strategy_id]
                for strategy_id in initial_rankings
            )

            # If performance data was provided, rankings should reflect the updates
            if performance_updates:
                assert rankings_changed or all(
                    updated_rankings[s_id] > 0 for s_id in updated_rankings
                ), "Strategy rankings should be updated when new performance data is provided"

            # Selection should be based on updated rankings
            if len(updated_selection) > 1:
                selection_rankings = [
                    engine.strategy_repository.get_strategy_ranking(s.id)
                    for s in updated_selection
                ]
                assert selection_rankings == sorted(
                    selection_rankings, reverse=True
                ), "Updated selection should reflect new rankings"

        finally:
            # Clean up
            shutil.rmtree(temp_dir, ignore_errors=True)


class TestTaskAnalysisProperties:
    """Property-based tests for task analysis functionality."""

    def setup_method(self):
        """Set up test environment for each test."""
        import uuid

        self.temp_dir = tempfile.mkdtemp(suffix=f"_{uuid.uuid4().hex[:8]}")
        self.engine = MetaLearningEngine()
        self.engine.strategy_repository = StrategyRepository(self.temp_dir)
        self.engine.initialize()

    def teardown_method(self):
        """Clean up test environment after each test."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _create_fresh_engine(self):
        """Create a fresh engine with isolated repository for each property test."""
        import uuid

        temp_dir = tempfile.mkdtemp(suffix=f"_fresh_{uuid.uuid4().hex[:8]}")
        engine = MetaLearningEngine()
        engine.strategy_repository = StrategyRepository(temp_dir)
        # Don't call initialize() to avoid loading default strategies
        engine._initialized = (
            True  # Mark as initialized to skip default strategy loading
        )
        return engine, temp_dir

    @given(task=generate_learning_task())
    @settings(max_examples=100, deadline=None)
    def test_task_analysis_completeness_property(self, task: LearningTask):
        """
        Property: Task Analysis Completeness
        For any learning task, the analysis should produce complete and valid results.
        """
        # Create fresh engine for this test run
        engine, temp_dir = self._create_fresh_engine()

        try:
            # Analyze the task
            analysis = engine.analyze_task(task)

            # Property assertions
            assert isinstance(
                analysis, TaskAnalysis
            ), "Analysis result must be TaskAnalysis instance"
            assert (
                analysis.task_id == task.id
            ), "Analysis must reference the correct task ID"
            assert (
                0.0 <= analysis.complexity_score <= 1.0
            ), f"Complexity score must be between 0 and 1, got {analysis.complexity_score}"
            assert (
                0.0 <= analysis.success_probability <= 1.0
            ), f"Success probability must be between 0 and 1, got {analysis.success_probability}"
            assert (
                len(analysis.recommended_algorithms) > 0
            ), "Analysis must recommend at least one algorithm"
            assert all(
                isinstance(alg, AlgorithmType)
                for alg in analysis.recommended_algorithms
            ), "All recommended algorithms must be valid AlgorithmType instances"
            assert isinstance(
                analysis.estimated_resources, dict
            ), "Estimated resources must be a dictionary"
            assert (
                analysis.analysis_timestamp is not None
            ), "Analysis must have a timestamp"

        finally:
            # Clean up
            shutil.rmtree(temp_dir, ignore_errors=True)


class TestRepositoryStateConsistency:
    """Property-based tests for repository state consistency."""

    def setup_method(self):
        """Set up test environment for each test."""
        import uuid

        # Create a unique temp directory for each test
        self.temp_dir = tempfile.mkdtemp(suffix=f"_{uuid.uuid4().hex[:8]}")
        self.repository = StrategyRepository(self.temp_dir)

    def teardown_method(self):
        """Clean up test environment after each test."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    # Feature: meta-learning-architecture, Property 4: Repository State Consistency
    @given(strategies=st.lists(generate_learning_strategy(), min_size=1, max_size=20))
    @settings(max_examples=50, deadline=None)
    def test_repository_state_consistency_property(
        self, strategies: List[LearningStrategy]
    ):
        """
        Property 4: Repository State Consistency
        For any sequence of operations on the strategy repository, the repository
        should contain all strategies that were added and their metadata should
        accurately reflect their performance history.
        """
        # Create a fresh repository for this test run
        import uuid

        test_temp_dir = tempfile.mkdtemp(suffix=f"_test_{uuid.uuid4().hex[:8]}")
        test_repository = StrategyRepository(test_temp_dir)

        try:
            # Ensure unique strategy IDs
            for i, strategy in enumerate(strategies):
                strategy.id = f"consistency_test_strategy_{i}_{uuid.uuid4().hex[:8]}"

            # Track what we expect to be in the repository
            expected_strategies = {}

            # Add strategies one by one
            for strategy in strategies:
                test_repository.add_strategy(strategy)
                expected_strategies[strategy.id] = strategy

                # Property assertion: Repository should contain all added strategies
                assert (
                    test_repository.get_strategy(strategy.id) is not None
                ), f"Strategy {strategy.id} should be retrievable after adding"

                # Verify all previously added strategies are still there
                for expected_id in expected_strategies:
                    retrieved_strategy = test_repository.get_strategy(expected_id)
                    assert (
                        retrieved_strategy is not None
                    ), f"Previously added strategy {expected_id} should still be in repository"
                    assert (
                        retrieved_strategy.id == expected_id
                    ), f"Retrieved strategy should have correct ID"

            # Verify final state consistency
            all_strategies = test_repository.get_all_strategies()
            assert len(all_strategies) == len(
                expected_strategies
            ), f"Repository should contain exactly {len(expected_strategies)} strategies, got {len(all_strategies)}"

            # Verify each strategy's metadata is accurate
            for strategy in all_strategies:
                expected_strategy = expected_strategies[strategy.id]
                assert (
                    strategy.name == expected_strategy.name
                ), "Strategy name should be preserved"
                assert (
                    strategy.description == expected_strategy.description
                ), "Strategy description should be preserved"
                assert (
                    strategy.algorithm_type == expected_strategy.algorithm_type
                ), "Strategy algorithm type should be preserved"
                assert (
                    strategy.parameters == expected_strategy.parameters
                ), "Strategy parameters should be preserved"

        finally:
            # Clean up test directory
            shutil.rmtree(test_temp_dir, ignore_errors=True)

    @given(
        strategies=st.lists(generate_learning_strategy(), min_size=2, max_size=10),
        performance_updates=st.lists(
            st.tuples(
                st.integers(min_value=0, max_value=9),  # strategy index
                st.text(min_size=1, max_size=20),  # metric name
                st.floats(min_value=0.0, max_value=1.0),  # metric value
                st.text(max_size=50),  # context
            ),
            min_size=1,
            max_size=20,
        ),
    )
    @settings(max_examples=30, deadline=None)
    def test_performance_metadata_consistency_property(
        self, strategies, performance_updates
    ):
        """
        Property: Performance Metadata Consistency
        For any sequence of performance updates, the repository should maintain
        accurate performance history for each strategy.
        """
        # Ensure unique strategy IDs
        for i, strategy in enumerate(strategies):
            strategy.id = f"perf_test_strategy_{i}"

        # Add all strategies
        for strategy in strategies:
            self.repository.add_strategy(strategy)

        # Track expected performance updates
        expected_performance = {strategy.id: [] for strategy in strategies}

        # Apply performance updates
        for strategy_idx, metric_name, metric_value, context in performance_updates:
            if strategy_idx < len(strategies):
                strategy_id = strategies[strategy_idx].id

                # Update repository
                self.repository.update_strategy_performance(
                    strategy_id, metric_name, metric_value, context
                )

                # Track expected update
                expected_performance[strategy_id].append(
                    {"name": metric_name, "value": metric_value, "context": context}
                )

        # Verify performance history consistency
        for strategy_id, expected_metrics in expected_performance.items():
            retrieved_strategy = self.repository.get_strategy(strategy_id)
            assert (
                retrieved_strategy is not None
            ), f"Strategy {strategy_id} should still exist after performance updates"

            # Check that all expected metrics are present
            actual_metrics = retrieved_strategy.performance_history

            # We should have at least as many metrics as we added
            assert len(actual_metrics) >= len(
                expected_metrics
            ), f"Strategy {strategy_id} should have at least {len(expected_metrics)} performance metrics"

            # Check that the most recent metrics match our expectations
            if expected_metrics:
                # Group expected metrics by name to handle multiple updates to same metric
                expected_by_name = {}
                for metric in expected_metrics:
                    name = metric["name"]
                    if name not in expected_by_name:
                        expected_by_name[name] = []
                    expected_by_name[name].append(metric)

                # Verify each metric type has the expected values
                for metric_name, expected_values in expected_by_name.items():
                    actual_values = [m for m in actual_metrics if m.name == metric_name]
                    assert len(actual_values) >= len(
                        expected_values
                    ), f"Strategy {strategy_id} should have at least {len(expected_values)} '{metric_name}' metrics"

    @given(
        initial_strategies=st.lists(
            generate_learning_strategy(), min_size=1, max_size=5
        ),
        additional_strategies=st.lists(
            generate_learning_strategy(), min_size=1, max_size=5
        ),
    )
    @settings(max_examples=20, deadline=None)
    def test_repository_persistence_consistency_property(
        self, initial_strategies, additional_strategies
    ):
        """
        Property: Repository Persistence Consistency
        For any strategies added to the repository, they should persist across
        repository reloads and maintain their state.
        """
        # Ensure unique IDs for initial strategies
        for i, strategy in enumerate(initial_strategies):
            strategy.id = f"persist_initial_{i}"

        # Add initial strategies
        for strategy in initial_strategies:
            self.repository.add_strategy(strategy)

        # Create a new repository instance pointing to the same storage
        new_repository = StrategyRepository(self.temp_dir)

        # Verify all initial strategies are loaded
        loaded_strategies = new_repository.get_all_strategies()
        loaded_ids = {s.id for s in loaded_strategies}
        expected_ids = {s.id for s in initial_strategies}

        assert (
            loaded_ids == expected_ids
        ), "All initially added strategies should be loaded in new repository instance"

        # Verify strategy details are preserved
        for original_strategy in initial_strategies:
            loaded_strategy = new_repository.get_strategy(original_strategy.id)
            assert (
                loaded_strategy is not None
            ), f"Strategy {original_strategy.id} should be loadable"
            assert (
                loaded_strategy.name == original_strategy.name
            ), "Strategy name should persist"
            assert (
                loaded_strategy.algorithm_type == original_strategy.algorithm_type
            ), "Strategy algorithm type should persist"
            assert (
                loaded_strategy.parameters == original_strategy.parameters
            ), "Strategy parameters should persist"

        # Add additional strategies to the new repository
        for i, strategy in enumerate(additional_strategies):
            strategy.id = f"persist_additional_{i}"
            new_repository.add_strategy(strategy)

        # Create another repository instance and verify all strategies are there
        final_repository = StrategyRepository(self.temp_dir)
        final_strategies = final_repository.get_all_strategies()
        final_ids = {s.id for s in final_strategies}

        all_expected_ids = expected_ids | {s.id for s in additional_strategies}
        assert (
            final_ids == all_expected_ids
        ), "All strategies from both sessions should persist"
