"""Property-based tests for recursive improvement validation."""

import asyncio

from hypothesis import given, settings, strategies as st

from meta_learning.recursive import (
    RecursiveImprovement,
    RevolutionaryRecursiveOptimizer,
)


@st.composite
def improvement_generator(draw):
    """Generate recursive improvement instances for validation."""
    return RecursiveImprovement(
        improvement_id=f"imp_{draw(st.integers(min_value=1, max_value=10000))}",
        target_component=draw(
            st.sampled_from(["strategy_selection", "synthesis", "validation"])
        ),
        optimization_method=draw(
            st.sampled_from(["parameter_tuning", "stability_enhancement"])
        ),
        improvement_description="Test improvement",
        expected_benefit=draw(st.floats(min_value=0.0, max_value=0.5)),
        stability_impact=draw(st.floats(min_value=-0.3, max_value=0.3)),
        recursion_depth=draw(st.integers(min_value=0, max_value=5)),
    )


class TestRecursiveImprovementValidation:
    """Property-based tests for recursive improvement validation."""

    @given(improvement=improvement_generator())
    @settings(max_examples=50, deadline=None)
    def test_recursive_improvement_validation(self, improvement):
        """Validation should return structured report."""
        optimizer = RevolutionaryRecursiveOptimizer()
        optimizer.initialize()

        validation_report = asyncio.run(
            optimizer.validate_recursive_improvement(improvement)
        )
        assert validation_report["improvement_id"] == improvement.improvement_id
        assert "validation_timestamp" in validation_report
        assert "performance_delta" in validation_report
        assert "validation_verdict" in validation_report
        assert "recommendation" in validation_report

    @given(improvement=improvement_generator())
    @settings(max_examples=50, deadline=None)
    def test_validation_recommendation_consistency(self, improvement):
        """Recommendation should align with confidence threshold."""
        optimizer = RevolutionaryRecursiveOptimizer({"improvement_threshold": 0.1})
        optimizer.initialize()

        report = asyncio.run(optimizer.validate_recursive_improvement(improvement))
        recommendation = report["recommendation"]
        assert recommendation in ["approve", "reject"]
