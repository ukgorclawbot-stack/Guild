"""Property-based tests for recursion loop prevention."""

import asyncio

from hypothesis import given, settings, strategies as st

from meta_learning.recursive import RevolutionaryRecursiveOptimizer


@st.composite
def optimization_chain_generator(draw):
    """Generate optimization chains."""
    chain_length = draw(st.integers(min_value=1, max_value=15))
    base_steps = [f"optimize_{i}" for i in range(5)]
    chain = []
    for _ in range(chain_length):
        chain.append(
            {
                "optimization_type": draw(st.sampled_from(base_steps)),
                "parameters": draw(
                    st.dictionaries(
                        st.text(min_size=1, max_size=5),
                        st.floats(min_value=0.0, max_value=1.0),
                        min_size=1,
                        max_size=3,
                    )
                ),
                "recursion_depth": draw(st.integers(min_value=0, max_value=10)),
            }
        )
    return chain


@st.composite
def looping_optimization_chain_generator(draw):
    """Generate optimization chains with intentional repetition."""
    base_chain = draw(optimization_chain_generator())
    if len(base_chain) >= 3:
        loop_start = draw(st.integers(min_value=0, max_value=len(base_chain) - 3))
        loop_end = draw(
            st.integers(min_value=loop_start + 1, max_value=len(base_chain) - 1)
        )
        base_chain.extend(base_chain[loop_start:loop_end])
    return base_chain


class TestRecursionLoopPrevention:
    """Property-based tests for loop prevention."""

    @given(optimization_chain=optimization_chain_generator())
    @settings(max_examples=50, deadline=None)
    def test_loop_detection_accuracy(self, optimization_chain):
        """Loop detection should report risk metrics consistently."""
        optimizer = RevolutionaryRecursiveOptimizer()
        optimizer.initialize()

        safety_report = asyncio.run(
            optimizer.prevent_recursion_loops(optimization_chain)
        )
        assert "analysis_timestamp" in safety_report
        assert "optimization_chain_length" in safety_report
        assert "loop_detection" in safety_report
        assert "safety_recommendation" in safety_report

        loop_detection = safety_report["loop_detection"]
        assert "loops_detected" in loop_detection
        assert "loop_risk_score" in loop_detection

    @given(looping_chain=looping_optimization_chain_generator())
    @settings(max_examples=50, deadline=None)
    def test_infinite_loop_prevention(self, looping_chain):
        """High repetition should raise loop risk."""
        optimizer = RevolutionaryRecursiveOptimizer()
        optimizer.initialize()

        safety_report = asyncio.run(optimizer.prevent_recursion_loops(looping_chain))
        loop_detection = safety_report["loop_detection"]

        optimization_types = [step["optimization_type"] for step in looping_chain]
        repetition_ratio = 1.0 - (
            len(set(optimization_types)) / max(1, len(optimization_types))
        )
        if repetition_ratio > 0.4:
            assert loop_detection["loop_risk_score"] >= 0.4

    @given(
        optimization_chain=optimization_chain_generator(),
        max_depth=st.integers(min_value=3, max_value=10),
    )
    @settings(max_examples=30, deadline=None)
    def test_depth_limit_enforcement(self, optimization_chain, max_depth):
        """Depth limit should be reflected in safety report."""
        optimizer = RevolutionaryRecursiveOptimizer({"max_recursion_depth": max_depth})
        optimizer.initialize()

        safety_report = asyncio.run(
            optimizer.prevent_recursion_loops(optimization_chain)
        )
        assert safety_report["recursion_depth_limit"] <= max_depth

    @given(optimization_chain=optimization_chain_generator())
    @settings(max_examples=30, deadline=None)
    def test_convergence_analysis(self, optimization_chain):
        """Convergence analysis should be present for loop prevention."""
        optimizer = RevolutionaryRecursiveOptimizer()
        optimizer.initialize()

        safety_report = asyncio.run(
            optimizer.prevent_recursion_loops(optimization_chain)
        )
        assert "convergence_analysis" in safety_report
        convergence = safety_report["convergence_analysis"]
        assert "convergence_detected" in convergence
        assert "convergence_rate" in convergence
