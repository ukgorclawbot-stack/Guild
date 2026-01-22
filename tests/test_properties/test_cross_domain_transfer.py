"""Property-based tests for cross-domain pattern recognition."""

from hypothesis import given, settings, strategies as st

from meta_learning.discovery import CrossDomainTransferEngine
from meta_learning.strategy import LearningStrategy
from meta_learning.core.types import AlgorithmType, Domain


@st.composite
def domain_pair_strategy(draw):
    """Generate distinct domain pairs."""
    source = draw(st.sampled_from(list(Domain)))
    target_candidates = [domain for domain in Domain if domain != source]
    target = draw(st.sampled_from(target_candidates))
    return source, target


@st.composite
def strategy_pair_with_overlap(draw):
    """Generate strategy pairs with overlapping patterns."""
    source_domain, target_domain = draw(domain_pair_strategy())
    shared_value = draw(st.floats(min_value=0.1, max_value=1.0))
    shared_param = {
        "shared_param": shared_value,
        "common_feature": draw(st.floats(min_value=0.1, max_value=1.0)),
    }

    source_strategy = LearningStrategy(
        id="source_strategy",
        name="Source Strategy",
        description="Strategy for source domain",
        algorithm_type=AlgorithmType.SUPERVISED,
        parameters=shared_param,
        domain_applicability=[source_domain, Domain.GENERAL],
        tags=["transfer", "source"],
    )

    target_strategy = LearningStrategy(
        id="target_strategy",
        name="Target Strategy",
        description="Strategy for target domain",
        algorithm_type=AlgorithmType.SUPERVISED,
        parameters=shared_param,
        domain_applicability=[target_domain, Domain.GENERAL],
        tags=["transfer", "target"],
    )

    return source_strategy, target_strategy, source_domain, target_domain


class TestCrossDomainTransferProperties:
    """Property-based tests for cross-domain transfer."""

    @given(data=strategy_pair_with_overlap())
    @settings(max_examples=50, deadline=None)
    def test_cross_domain_pattern_recognition_property(self, data):
        """
        Property 16: Cross-Domain Pattern Recognition
        Patterns should be recognized across domains and adaptations should respect constraints.
        """
        source_strategy, target_strategy, source_domain, target_domain = data
        engine = CrossDomainTransferEngine()

        engine.extract_domain_patterns([source_strategy], source_domain)
        engine.extract_domain_patterns([target_strategy], target_domain)
        transferable = engine.identify_transferable_elements(
            source_domain, target_domain
        )

        assert transferable, "Transferable elements should be identified"
        assert all(
            element.transfer_confidence >= engine.similarity_threshold
            for element in transferable
        ), "Transfer confidence should meet similarity threshold"

        constraints = {
            "required_parameters": ["shared_param", "common_feature"],
            "max_parameters": 5,
        }
        adapted = engine.adapt_strategy_for_domain(
            source_strategy,
            target_domain,
            constraints,
        )

        assert adapted.strategy is not None, "Adapted strategy should be created"
        assert (
            adapted.target_domain == target_domain.value
        ), "Target domain should match"
        assert all(
            adapted.constraint_compatibility.values()
        ), "Constraints should be satisfied"

        effectiveness = engine.measure_transfer_effectiveness(
            adapted,
            {"baseline_performance": 0.5, "adapted_performance": 0.7},
        )

        assert effectiveness.adaptation_success, "Adaptation should be successful"
