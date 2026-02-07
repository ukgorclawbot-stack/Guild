"""Property-based tests for GAM strategy performance tracking and recovery."""

import importlib.util
import sys
import time
from pathlib import Path

from hypothesis import given, settings, strategies as st

_ROOT = Path(__file__).resolve().parents[2]
_TYPES_PATH = _ROOT / "core" / "gam" / "types.py"
_OPTIMIZER_PATH = _ROOT / "core" / "gam" / "strategy_optimizer.py"

_types_spec = importlib.util.spec_from_file_location("gam_types", _TYPES_PATH)
_types_module = importlib.util.module_from_spec(_types_spec)
assert _types_spec and _types_spec.loader
sys.modules[_types_spec.name] = _types_module
_types_spec.loader.exec_module(_types_module)

_optimizer_spec = importlib.util.spec_from_file_location(
    "gam_strategy_optimizer", _OPTIMIZER_PATH
)
_optimizer_module = importlib.util.module_from_spec(_optimizer_spec)
assert _optimizer_spec and _optimizer_spec.loader
sys.modules[_optimizer_spec.name] = _optimizer_module
_optimizer_spec.loader.exec_module(_optimizer_module)

Strategy = _types_module.Strategy
PerformanceFeedback = _types_module.PerformanceFeedback

StrategyOptimizer = _optimizer_module.StrategyOptimizer


# Feature: game-automation-maximization, Property 11: Strategy Performance Tracking
@given(
    success_rates=st.lists(
        st.floats(min_value=0.0, max_value=1.0), min_size=1, max_size=6
    )
)
@settings(max_examples=100, deadline=None)
def test_strategy_performance_tracking_property(success_rates):
    optimizer = StrategyOptimizer()
    strategy = Strategy(strategy_id="strategy_perf", confidence=0.5)
    start = time.monotonic()
    for rate in success_rates:
        feedback = PerformanceFeedback(success_rate=rate, latency_ms=10.0, reward=1.0)
        optimizer.track_performance(strategy, feedback)
    elapsed = time.monotonic() - start

    history = optimizer.performance_tracker.history.get(strategy.strategy_id)
    assert elapsed <= 0.1
    assert history is not None
    assert len(history) == len(success_rates)
    assert (
        optimizer.performance_tracker.latest(strategy.strategy_id).success_rate
        == success_rates[-1]
    )


# Feature: game-automation-maximization, Property 12: Failure Recovery and Improvement
@given(success_rate=st.floats(min_value=0.0, max_value=1.0))
@settings(max_examples=100, deadline=None)
def test_failure_recovery_and_improvement_property(success_rate):
    optimizer = StrategyOptimizer()
    strategy = Strategy(strategy_id="strategy_fail", confidence=0.4)
    feedback = PerformanceFeedback(
        success_rate=success_rate, latency_ms=20.0, reward=0.0
    )
    start = time.monotonic()
    recovered = optimizer.recover_strategy(strategy, feedback, min_success_rate=0.6)
    elapsed = time.monotonic() - start

    assert elapsed <= 0.1
    if success_rate < 0.6:
        assert recovered is not None
        assert recovered.strategy_id != strategy.strategy_id
        assert recovered.expected_outcome.get("recovered_from") == strategy.strategy_id
        assert recovered.confidence >= strategy.confidence
    else:
        assert recovered is None
