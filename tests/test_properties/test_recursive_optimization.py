"""Property-based tests for recursive optimizer optimization."""

import asyncio

from hypothesis import given, settings, strategies as st

from meta_learning.recursive import RevolutionaryRecursiveOptimizer


@st.composite
def optimizer_state_generator(draw):
    """Generate realistic optimizer states for testing."""
    return {
        "optimization_algorithms": draw(
            st.dictionaries(
                st.text(min_size=1, max_size=10),
                st.dictionaries(
                    st.sampled_from(["learning_rate", "momentum", "threshold"]),
                    st.floats(min_value=0.001, max_value=1.0),
                    min_size=1,
                    max_size=3,
                ),
                min_size=1,
                max_size=3,
            )
        ),
        "performance_metrics": draw(
            st.dictionaries(
                st.sampled_from(["convergence_speed", "accuracy", "stability"]),
                st.floats(min_value=0.3, max_value=1.0),
                min_size=1,
                max_size=3,
            )
        ),
        "optimization_history": draw(
            st.lists(
                st.dictionaries(
                    st.sampled_from(["optimization_type", "score"]),
                    st.one_of(
                        st.text(min_size=1, max_size=10),
                        st.floats(min_value=0.0, max_value=1.0),
                    ),
                ),
                max_size=10,
            )
        ),
        "current_effectiveness": draw(st.floats(min_value=0.1, max_value=1.0)),
    }


class TestRecursiveOptimization:
    """Property-based tests for recursive optimization."""

    @given(
        optimizer_state=optimizer_state_generator(),
        improvement_threshold=st.floats(min_value=0.01, max_value=0.2),
    )
    @settings(max_examples=50, deadline=None)
    def test_recursive_optimizer_optimization(
        self, optimizer_state, improvement_threshold
    ):
        """Optimizer should return structured results for recursive optimization."""
        optimizer = RevolutionaryRecursiveOptimizer(
            {"improvement_threshold": improvement_threshold}
        )
        optimizer.initialize()

        optimization_result = asyncio.run(optimizer.optimize_optimizer(optimizer_state))

        assert "optimization_timestamp" in optimization_result
        assert "safety_status" in optimization_result

        if "optimization_blocked" not in optimization_result:
            assert "recursion_depth" in optimization_result
            assert "strategies_evaluated" in optimization_result
            assert "improvement_metrics" in optimization_result

    @given(
        optimizer_state=optimizer_state_generator(),
        recursion_depth=st.integers(min_value=1, max_value=5),
    )
    @settings(max_examples=50, deadline=None)
    def test_recursive_improvement_generation(self, optimizer_state, recursion_depth):
        """Suboptimal performance should trigger improvement generation."""
        optimizer = RevolutionaryRecursiveOptimizer()
        optimizer.initialize()
        optimizer.optimization_state.recursion_depth = recursion_depth

        optimizer_state["current_effectiveness"] = 0.4
        optimization_result = asyncio.run(optimizer.optimize_optimizer(optimizer_state))

        if "optimization_blocked" not in optimization_result:
            assert optimization_result["strategies_evaluated"] > 0
            assert optimization_result["recursion_depth"] >= recursion_depth
            assert "performance_delta" in optimization_result["improvement_metrics"]

    @given(optimizer_state=optimizer_state_generator())
    @settings(max_examples=30, deadline=None)
    def test_optimization_strategy_evolution(self, optimizer_state):
        """Optimizer should track strategy performance across cycles."""
        optimizer = RevolutionaryRecursiveOptimizer(
            {"enable_autonomous_evolution": True}
        )
        optimizer.initialize()

        for _ in range(2):
            asyncio.run(optimizer.optimize_optimizer(optimizer_state))

        assert hasattr(optimizer, "optimization_strategy_performance")
        assert isinstance(optimizer.optimization_strategy_performance, dict)
