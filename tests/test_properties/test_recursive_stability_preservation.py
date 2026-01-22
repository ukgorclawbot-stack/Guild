"""Property-based tests for recursive stability preservation."""

import asyncio

from hypothesis import given, settings, strategies as st

from meta_learning.recursive import (
    RecursionSafetyGuardian,
    RevolutionaryRecursiveOptimizer,
)


@st.composite
def optimizer_state_generator(draw):
    """Generate optimizer states with stability metrics."""
    return {
        "performance_metrics": {
            "stability": draw(st.floats(min_value=0.0, max_value=1.0)),
        },
        "optimization_history": draw(
            st.lists(
                st.dictionaries(
                    st.text(min_size=1, max_size=10),
                    st.one_of(
                        st.floats(min_value=0.0, max_value=1.0), st.text(max_size=10)
                    ),
                ),
                max_size=5,
            )
        ),
        "current_effectiveness": draw(st.floats(min_value=0.1, max_value=1.0)),
    }


class TestRecursiveStabilityPreservation:
    """Property-based tests for recursive stability preservation."""

    @given(optimizer_state=optimizer_state_generator())
    @settings(max_examples=50, deadline=None)
    def test_stability_guardian_response(self, optimizer_state):
        """Safety guardian should gate optimization based on stability."""
        guardian = RecursionSafetyGuardian({"stability_threshold": 0.8})
        guardian.initialize()

        class State:
            recursion_depth = 0

        safety_report = asyncio.run(
            guardian.validate_optimization_safety(optimizer_state, State())
        )
        assert "safe_to_proceed" in safety_report
        assert "safety_score" in safety_report

    @given(stability_threshold=st.floats(min_value=0.3, max_value=0.9))
    @settings(max_examples=30, deadline=None)
    def test_optimizer_respects_stability_threshold(self, stability_threshold):
        """Recursive optimizer should surface safety status when stability is low."""
        optimizer = RevolutionaryRecursiveOptimizer(
            {"stability_threshold": stability_threshold}
        )
        optimizer.initialize()

        optimizer_state = {
            "performance_metrics": {"stability": stability_threshold - 0.2},
            "optimization_history": [],
            "current_effectiveness": 0.5,
        }

        result = asyncio.run(optimizer.optimize_optimizer(optimizer_state))
        assert "safety_status" in result
