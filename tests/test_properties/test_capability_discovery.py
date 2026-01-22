"""Property-based tests for emergent capability detection."""

from hypothesis import given, settings, strategies as st

from meta_learning.discovery import EmergentBehaviorMonitor


@st.composite
def synthesis_scenario_strategy(draw):
    """Generate synthesis scenarios with known emergent patterns."""
    baseline_size = draw(st.integers(min_value=8, max_value=20))
    anomaly_count = draw(st.integers(min_value=1, max_value=4))

    baseline_scores = draw(
        st.lists(
            st.floats(min_value=0.45, max_value=0.55),
            min_size=baseline_size,
            max_size=baseline_size,
        )
    )
    anomaly_scores = draw(
        st.lists(
            st.one_of(
                st.floats(min_value=0.85, max_value=0.95),
                st.floats(min_value=0.05, max_value=0.15),
            ),
            min_size=anomaly_count,
            max_size=anomaly_count,
        )
    )

    results = []
    expected_emergent_ids = []

    for i, score in enumerate(baseline_scores):
        results.append(
            {
                "strategy_id": f"baseline_{i}",
                "performance": score,
                "domain": "general",
            }
        )

    for i, score in enumerate(anomaly_scores):
        strategy_id = f"emergent_{i}"
        results.append(
            {
                "strategy_id": strategy_id,
                "performance": score,
                "domain": "general",
                "metadata": {"novelty_score": 0.8},
            }
        )
        expected_emergent_ids.append(strategy_id)

    return {
        "strategy_results": results,
        "expected_emergent_ids": expected_emergent_ids,
    }


class TestCapabilityDiscoveryProperties:
    """Property-based tests for capability detection."""

    @given(scenario=synthesis_scenario_strategy())
    @settings(max_examples=100, deadline=None)
    def test_emergent_capability_detection_property(self, scenario):
        """
        Property 8: Emergent Capability Detection
        All genuine emergent capabilities should be detected with <10% false positives.
        """
        monitor = EmergentBehaviorMonitor(
            {
                "statistical_threshold": 2.0,
                "confidence_threshold": 0.7,
                "monitoring_window_size": 20,
            }
        )

        behaviors = monitor.monitor_synthesis_process(scenario)
        detected_ids = set()
        for behavior in behaviors:
            detected_ids.update(behavior.source_strategies)

        expected_ids = set(scenario["expected_emergent_ids"])
        true_positive_rate = len(expected_ids & detected_ids) / max(
            1, len(expected_ids)
        )

        non_emergent_count = max(
            1, len(scenario["strategy_results"]) - len(expected_ids)
        )
        false_positive_rate = len(detected_ids - expected_ids) / non_emergent_count

        assert true_positive_rate >= 0.9, "Detection rate must be at least 90%"
        assert false_positive_rate < 0.1, "False positive rate must be below 10%"

        for behavior in behaviors:
            assert (
                0.0 <= behavior.confidence_score <= 1.0
            ), "Confidence score out of bounds"
