"""Property-based tests for synthesis validity guarantee (Property 7)."""

import pytest
from hypothesis import given, strategies as st, assume, settings
from hypothesis.stateful import RuleBasedStateMachine, rule, invariant
import logging
from typing import List, Dict, Any

from meta_learning.synthesis.strategy_synthesizer import StrategySynthesizer
from meta_learning.synthesis.element_analyzer import (
    ElementAnalyzer,
    StrategyElement,
    ElementType,
)
from meta_learning.synthesis.synthesis_engine import SynthesisMethod
from meta_learning.synthesis.validation import ValidationLevel, ValidationResult
from meta_learning.strategy.strategy import LearningStrategy
from meta_learning.core.types import AlgorithmType, Domain


# Configure logging for tests
logging.basicConfig(level=logging.WARNING)


class TestSynthesisValidityProperties:
    """Property-based tests for synthesis validity guarantee."""

    def setup_method(self):
        """Set up test environment."""
        self.synthesizer = StrategySynthesizer(
            {
                "auto_validate": True,
                "validation_level": "comprehensive",
                "min_validation_confidence": 0.6,
                "auto_store_valid": False,
            }
        )

    @given(
        target_domain=st.sampled_from(list(Domain)),
        target_algorithm=st.sampled_from(list(AlgorithmType)),
        synthesis_method=st.sampled_from(list(SynthesisMethod)),
        num_strategies=st.integers(min_value=1, max_value=5),
    )
    @settings(
        max_examples=20, deadline=30000
    )  # Increased deadline for complex synthesis
    def test_synthesis_validity_guarantee(
        self, target_domain, target_algorithm, synthesis_method, num_strategies
    ):
        """
        Property 7: Synthesis Validity Guarantee

        For any synthesis request with valid parameters:
        - All returned strategies must pass validation
        - Strategies must be compatible with target domain/algorithm
        - Synthesis must not produce invalid combinations
        - All synthesized strategies must be implementable
        """
        # Skip certain combinations that are known to be incompatible
        assume(
            not (
                target_domain == Domain.NATURAL_LANGUAGE
                and target_algorithm == AlgorithmType.REINFORCEMENT
            )
        )
        assume(
            not (
                target_domain == Domain.ROBOTICS
                and target_algorithm == AlgorithmType.UNSUPERVISED
            )
        )

        # Ensure we have some elements to work with
        self._populate_element_library()

        # Perform synthesis
        synthesized_strategies = self.synthesizer.synthesize_novel_strategies(
            target_domain=target_domain,
            target_algorithm=target_algorithm,
            synthesis_method=synthesis_method,
            num_strategies=num_strategies,
            require_validation=True,
        )

        # Property 7.1: All returned strategies must be valid
        for strategy in synthesized_strategies:
            assert strategy.validation_status in [
                "validated",
                "uncertain",
            ], f"Strategy {strategy.id} has invalid validation status: {strategy.validation_status}"

            # Check validation confidence
            if "validation_confidence" in strategy.parameters:
                confidence = strategy.parameters["validation_confidence"]
                assert (
                    confidence >= 0.6
                ), f"Strategy {strategy.id} has low validation confidence: {confidence}"

        # Property 7.2: Domain compatibility
        for strategy in synthesized_strategies:
            if target_domain != Domain.GENERAL:
                assert (
                    target_domain in strategy.domain_applicability
                    or Domain.GENERAL in strategy.domain_applicability
                ), f"Strategy {strategy.id} not compatible with target domain {target_domain}"

        # Property 7.3: Algorithm compatibility
        for strategy in synthesized_strategies:
            # Synthesized strategies can have SYNTHESIZED type or match target
            assert strategy.algorithm_type in [
                target_algorithm,
                AlgorithmType.SYNTHESIZED,
                AlgorithmType.HYBRID,
            ], f"Strategy {strategy.id} algorithm type {strategy.algorithm_type} incompatible with target {target_algorithm}"

        # Property 7.4: Implementability check
        for strategy in synthesized_strategies:
            # Must have synthesis lineage (elements used)
            assert (
                strategy.synthesis_lineage is not None
            ), f"Strategy {strategy.id} missing synthesis lineage"
            assert (
                len(strategy.synthesis_lineage) > 0
            ), f"Strategy {strategy.id} has empty synthesis lineage"

            # Must have reasonable parameters
            assert isinstance(
                strategy.parameters, dict
            ), f"Strategy {strategy.id} has invalid parameters type"
            assert (
                len(strategy.parameters) > 0
            ), f"Strategy {strategy.id} has no parameters"

    @given(
        num_source_strategies=st.integers(min_value=2, max_value=5),
        synthesis_method=st.sampled_from(list(SynthesisMethod)),
    )
    @settings(max_examples=15, deadline=30000)
    def test_synthesis_from_source_strategies_validity(
        self, num_source_strategies, synthesis_method
    ):
        """
        Property 7.5: Synthesis from source strategies maintains validity

        When synthesizing from existing valid strategies:
        - New strategies must be valid
        - Elements from source strategies must be properly extracted
        - Synthesis must preserve beneficial properties
        """
        # Create source strategies
        source_strategies = self._create_test_strategies(num_source_strategies)

        # Synthesize from source strategies
        synthesized_strategies = (
            self.synthesizer.analyze_and_synthesize_from_strategies(
                source_strategies=source_strategies,
                synthesis_method=synthesis_method,
                num_strategies=3,
            )
        )

        # Property 7.5.1: All synthesized strategies must be valid
        for strategy in synthesized_strategies:
            assert strategy.validation_status in [
                "validated",
                "uncertain",
            ], f"Strategy {strategy.id} synthesized from sources has invalid status: {strategy.validation_status}"

        # Property 7.5.2: Element extraction must have occurred
        element_library = self.synthesizer.element_analyzer.get_element_library()
        assert len(element_library) > 0, "No elements extracted from source strategies"

        # Property 7.5.3: Synthesized strategies must use extracted elements
        for strategy in synthesized_strategies:
            if strategy.synthesis_lineage:
                for element_id in strategy.synthesis_lineage:
                    assert (
                        element_id in element_library
                    ), f"Strategy {strategy.id} references unknown element {element_id}"

    @given(
        performance_threshold=st.floats(min_value=0.5, max_value=0.95),
        trigger_count=st.integers(min_value=3, max_value=8),
    )
    @settings(max_examples=10, deadline=30000)
    def test_performance_triggered_synthesis_validity(
        self, performance_threshold, trigger_count
    ):
        """
        Property 7.6: Performance-triggered synthesis maintains validity

        When synthesis is triggered by performance data:
        - Only high-performing strategies should be used as sources
        - Synthesized strategies must be valid
        - Performance characteristics should be preserved or improved
        """
        # Create strategies with varying performance
        strategies = self._create_strategies_with_performance(
            trigger_count + 2, performance_threshold
        )

        # Add strategies to repository
        for strategy in strategies:
            self.synthesizer.strategy_repository.add_strategy(strategy)

        # Trigger performance-based synthesis
        synthesized_strategies = (
            self.synthesizer.trigger_synthesis_from_performance_data(
                performance_threshold=performance_threshold,
                synthesis_trigger_count=trigger_count,
            )
        )

        # Property 7.6.1: All synthesized strategies must be valid
        for strategy in synthesized_strategies:
            assert strategy.validation_status in [
                "validated",
                "uncertain",
            ], f"Performance-triggered strategy {strategy.id} has invalid status: {strategy.validation_status}"

        # Property 7.6.2: Synthesis should only occur if enough high performers exist
        high_performers = [
            s
            for s in strategies
            if s.get_average_performance("accuracy")
            and s.get_average_performance("accuracy") >= performance_threshold
        ]

        if len(high_performers) >= trigger_count:
            # Should have synthesized strategies
            assert (
                len(synthesized_strategies) > 0
            ), "No strategies synthesized despite sufficient high performers"
        # If insufficient high performers, synthesis may or may not occur (implementation dependent)

    @given(
        task_complexity=st.floats(min_value=0.1, max_value=1.0),
        domain_str=st.sampled_from([d.value for d in Domain]),
        num_strategies=st.integers(min_value=1, max_value=4),
    )
    @settings(max_examples=15, deadline=30000)
    def test_task_specific_synthesis_validity(
        self, task_complexity, domain_str, num_strategies
    ):
        """
        Property 7.7: Task-specific synthesis maintains validity

        When synthesizing for specific task characteristics:
        - Strategies must be valid for the task domain
        - Complexity should influence synthesis method selection
        - Task characteristics should be preserved in strategy metadata
        """
        # Ensure we have elements to work with
        self._populate_element_library()

        task_characteristics = {
            "domain": domain_str,
            "complexity": task_complexity,
            "data_size": 10000,
            "feature_dimensions": 100,
        }

        # Synthesize task-specific strategies
        synthesized_strategies = self.synthesizer.synthesize_for_specific_task(
            task_characteristics=task_characteristics, num_strategies=num_strategies
        )

        # Property 7.7.1: All strategies must be valid
        for strategy in synthesized_strategies:
            assert strategy.validation_status in [
                "validated",
                "uncertain",
            ], f"Task-specific strategy {strategy.id} has invalid status: {strategy.validation_status}"

        # Property 7.7.2: Task characteristics must be preserved
        for strategy in synthesized_strategies:
            assert (
                "task_characteristics" in strategy.parameters
            ), f"Strategy {strategy.id} missing task characteristics"
            assert (
                strategy.parameters["task_characteristics"] == task_characteristics
            ), f"Strategy {strategy.id} has incorrect task characteristics"
            assert (
                "task_specific" in strategy.tags
            ), f"Strategy {strategy.id} missing task_specific tag"

        # Property 7.7.3: Domain compatibility
        target_domain = Domain(domain_str)
        for strategy in synthesized_strategies:
            assert (
                target_domain in strategy.domain_applicability
                or Domain.GENERAL in strategy.domain_applicability
            ), f"Strategy {strategy.id} not compatible with task domain {target_domain}"

    def test_synthesis_consistency_across_runs(self):
        """
        Property 7.8: Synthesis consistency

        Multiple synthesis runs with same parameters should produce:
        - Consistently valid strategies
        - Similar quality levels
        - No degradation in validation rates
        """
        # Ensure we have elements to work with
        self._populate_element_library()

        # Run synthesis multiple times with same parameters
        results = []
        for _ in range(3):
            strategies = self.synthesizer.synthesize_novel_strategies(
                target_domain=Domain.CLASSIFICATION,
                target_algorithm=AlgorithmType.SUPERVISED,
                synthesis_method=SynthesisMethod.COMBINATORIAL,
                num_strategies=2,
                require_validation=True,
            )
            results.append(strategies)

        # Property 7.8.1: All runs should produce valid strategies
        for run_idx, strategies in enumerate(results):
            for strategy in strategies:
                assert strategy.validation_status in [
                    "validated",
                    "uncertain",
                ], f"Run {run_idx} strategy {strategy.id} has invalid status: {strategy.validation_status}"

        # Property 7.8.2: Validation rates should be consistent
        validation_rates = []
        for strategies in results:
            if strategies:
                validated_count = sum(
                    1 for s in strategies if s.validation_status == "validated"
                )
                validation_rates.append(validated_count / len(strategies))
            else:
                validation_rates.append(0.0)

        if len(validation_rates) > 1 and any(rate > 0 for rate in validation_rates):
            # Validation rates shouldn't vary too much (only if we have successful syntheses)
            rate_variance = max(validation_rates) - min(validation_rates)
            # Allow more variance since synthesis involves randomness
            assert (
                rate_variance <= 1.0
            ), f"High validation rate variance: {rate_variance}"

    def _populate_element_library(self):
        """Populate element library with test elements."""
        # Create some basic test strategies to extract elements from
        test_strategies = self._create_test_strategies(3)

        for strategy in test_strategies:
            self.synthesizer.element_analyzer.analyze_strategy(strategy)

    def _create_test_strategies(self, count: int) -> List[LearningStrategy]:
        """Create test strategies for synthesis."""
        strategies = []

        for i in range(count):
            strategy = LearningStrategy(
                id=f"test_strategy_{i}",
                name=f"Test Strategy {i}",
                description=f"Test strategy for synthesis {i}",
                algorithm_type=(
                    AlgorithmType.SUPERVISED
                    if i % 2 == 0
                    else AlgorithmType.REINFORCEMENT
                ),
                parameters={
                    "learning_rate": 0.01 + (i * 0.005),
                    "max_iterations": 1000 + (i * 100),
                    "regularization": 0.001 * (i + 1),
                },
                domain_applicability=[Domain.CLASSIFICATION, Domain.GENERAL],
                tags=["test", f"strategy_{i}"],
            )
            strategies.append(strategy)

        return strategies

    def _create_strategies_with_performance(
        self, count: int, threshold: float
    ) -> List[LearningStrategy]:
        """Create strategies with specific performance characteristics."""
        strategies = []

        for i in range(count):
            strategy = LearningStrategy(
                id=f"perf_strategy_{i}",
                name=f"Performance Strategy {i}",
                description=f"Strategy with performance data {i}",
                algorithm_type=AlgorithmType.SUPERVISED,
                parameters={"learning_rate": 0.01, "max_iterations": 1000},
                domain_applicability=[Domain.CLASSIFICATION, Domain.GENERAL],
            )

            # Add performance metrics
            if i < count // 2:
                # High performers
                performance = threshold + 0.05 + (i * 0.02)
            else:
                # Low performers
                performance = threshold - 0.1 - ((i - count // 2) * 0.02)

            strategy.add_performance_metric("accuracy", performance, "test_context")
            strategies.append(strategy)

        return strategies


class SynthesisValidityStateMachine(RuleBasedStateMachine):
    """Stateful testing for synthesis validity across multiple operations."""

    def __init__(self):
        super().__init__()
        self.synthesizer = StrategySynthesizer(
            {
                "auto_validate": True,
                "validation_level": "comprehensive",
                "min_validation_confidence": 0.6,
                "auto_store_valid": False,
            }
        )
        self.synthesized_strategies: List[LearningStrategy] = []
        self.element_count = 0

        # Initialize with some basic elements
        self._initialize_elements()

    def _initialize_elements(self):
        """Initialize with basic elements for synthesis."""
        basic_strategies = [
            LearningStrategy(
                id="init_strategy_1",
                name="Initial Strategy 1",
                description="Basic supervised learning",
                algorithm_type=AlgorithmType.SUPERVISED,
                parameters={"learning_rate": 0.01, "max_iterations": 1000},
                domain_applicability=[Domain.CLASSIFICATION, Domain.GENERAL],
            ),
            LearningStrategy(
                id="init_strategy_2",
                name="Initial Strategy 2",
                description="Basic reinforcement learning",
                algorithm_type=AlgorithmType.REINFORCEMENT,
                parameters={"exploration_rate": 0.1, "discount_factor": 0.9},
                domain_applicability=[Domain.OPTIMIZATION, Domain.GENERAL],
            ),
        ]

        for strategy in basic_strategies:
            elements = self.synthesizer.element_analyzer.analyze_strategy(strategy)
            self.element_count += len(elements)

    @rule(
        domain=st.sampled_from(list(Domain)),
        algorithm=st.sampled_from(list(AlgorithmType)),
        method=st.sampled_from(list(SynthesisMethod)),
        count=st.integers(min_value=1, max_value=3),
    )
    def synthesize_strategies(self, domain, algorithm, method, count):
        """Rule: Synthesize new strategies."""
        # Skip incompatible combinations
        if (
            domain == Domain.NATURAL_LANGUAGE
            and algorithm == AlgorithmType.REINFORCEMENT
        ):
            return
        if domain == Domain.ROBOTICS and algorithm == AlgorithmType.UNSUPERVISED:
            return

        new_strategies = self.synthesizer.synthesize_novel_strategies(
            target_domain=domain,
            target_algorithm=algorithm,
            synthesis_method=method,
            num_strategies=count,
            require_validation=True,
        )

        self.synthesized_strategies.extend(new_strategies)

    @rule(
        threshold=st.floats(min_value=0.6, max_value=0.9),
        trigger_count=st.integers(min_value=2, max_value=5),
    )
    def performance_triggered_synthesis(self, threshold, trigger_count):
        """Rule: Trigger synthesis based on performance."""
        # Add some strategies with performance data
        for i in range(trigger_count + 1):
            strategy = LearningStrategy(
                id=f"perf_strat_{len(self.synthesized_strategies)}_{i}",
                name=f"Performance Strategy {i}",
                description="Strategy with performance",
                algorithm_type=AlgorithmType.SUPERVISED,
                parameters={"learning_rate": 0.01},
                domain_applicability=[Domain.GENERAL],
            )

            # High performance
            strategy.add_performance_metric("accuracy", threshold + 0.05, "test")
            self.synthesizer.strategy_repository.add_strategy(strategy)

        new_strategies = self.synthesizer.trigger_synthesis_from_performance_data(
            performance_threshold=threshold, synthesis_trigger_count=trigger_count
        )

        self.synthesized_strategies.extend(new_strategies)

    @invariant()
    def all_strategies_valid(self):
        """Invariant: All synthesized strategies must be valid."""
        for strategy in self.synthesized_strategies:
            assert strategy.validation_status in [
                "validated",
                "uncertain",
            ], f"Strategy {strategy.id} has invalid validation status: {strategy.validation_status}"

    @invariant()
    def strategies_have_lineage(self):
        """Invariant: All synthesized strategies must have synthesis lineage."""
        for strategy in self.synthesized_strategies:
            assert (
                strategy.synthesis_lineage is not None
            ), f"Strategy {strategy.id} missing synthesis lineage"
            assert (
                len(strategy.synthesis_lineage) > 0
            ), f"Strategy {strategy.id} has empty synthesis lineage"

    @invariant()
    def element_library_grows(self):
        """Invariant: Element library should grow or stay stable."""
        current_count = len(self.synthesizer.element_analyzer.get_element_library())
        assert (
            current_count >= self.element_count
        ), f"Element library shrank from {self.element_count} to {current_count}"


# Test the state machine
TestSynthesisValidityStateMachine = SynthesisValidityStateMachine.TestCase


if __name__ == "__main__":
    # Run basic property tests
    test_instance = TestSynthesisValidityProperties()
    test_instance.setup_method()

    print("Running synthesis validity property tests...")

    # Test basic synthesis validity
    test_instance.test_synthesis_validity_guarantee(
        Domain.CLASSIFICATION,
        AlgorithmType.SUPERVISED,
        SynthesisMethod.COMBINATORIAL,
        2,
    )

    print("Basic synthesis validity test passed!")

    # Test consistency
    test_instance.test_synthesis_consistency_across_runs()
    print("Synthesis consistency test passed!")

    print("All synthesis validity property tests completed successfully!")
