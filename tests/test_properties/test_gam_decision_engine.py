"""Property-based tests for GAM Decision Engine."""

import importlib.util
import sys
import time
from pathlib import Path

from hypothesis import given, settings, strategies as st

_ROOT = Path(__file__).resolve().parents[2]
_TYPES_PATH = _ROOT / "core" / "gam" / "types.py"
_ENGINE_PATH = _ROOT / "core" / "gam" / "decision_engine.py"

_types_spec = importlib.util.spec_from_file_location("gam_types", _TYPES_PATH)
_types_module = importlib.util.module_from_spec(_types_spec)
assert _types_spec and _types_spec.loader
sys.modules[_types_spec.name] = _types_module
_types_spec.loader.exec_module(_types_module)

_engine_spec = importlib.util.spec_from_file_location(
    "gam_decision_engine", _ENGINE_PATH
)
_engine_module = importlib.util.module_from_spec(_engine_spec)
assert _engine_spec and _engine_spec.loader
sys.modules[_engine_spec.name] = _engine_module
_engine_spec.loader.exec_module(_engine_module)

Action = _types_module.Action
Decision = _types_module.Decision
GameState = _types_module.GameState
VisualState = _types_module.VisualState
PerformanceFeedback = _types_module.PerformanceFeedback

DecisionEngine = _engine_module.DecisionEngine


def _state(confidence: float) -> GameState:
    return GameState(
        visual=VisualState(frame_id="frame_dec", resolution="1280x720"),
        confidence=confidence,
    )


# Feature: game-automation-maximization, Property 19: Decision Latency Guarantee
@given(confidence=st.floats(min_value=0.0, max_value=1.0))
@settings(max_examples=100, deadline=None)
def test_decision_latency_guarantee_property(confidence):
    engine = DecisionEngine()
    state = _state(confidence)
    start = time.monotonic()
    decision = engine.make_decision(state, [Action(action_type="move")])
    elapsed = time.monotonic() - start
    assert elapsed <= 0.05
    assert decision.action.action_type == "move"


# Feature: game-automation-maximization, Property 20: Action Batching Optimization
@given(batch_size=st.integers(min_value=1, max_value=8))
@settings(max_examples=100, deadline=None)
def test_action_batching_optimization_property(batch_size):
    engine = DecisionEngine()
    requests = []
    for idx in range(batch_size):
        requests.append(
            {
                "game_state": _state(0.5),
                "available_actions": [Action(action_type=f"act_{idx}")],
            }
        )
    decisions = engine.batch_decisions(requests)
    assert len(decisions) == batch_size
    for idx, decision in enumerate(decisions):
        assert decision.action.action_type == f"act_{idx}"


# Feature: game-automation-maximization, Property 21: Resource-Aware Performance Scaling
@given(resource_level=st.floats(min_value=0.0, max_value=1.0))
@settings(max_examples=100, deadline=None)
def test_resource_aware_performance_scaling_property(resource_level):
    engine = DecisionEngine()
    decision = Decision(action=Action(action_type="noop"), confidence=0.8, priority=1)
    scaled = engine.scale_decision(decision, resource_level)
    assert 0.0 <= scaled.confidence <= decision.confidence
    assert scaled.confidence == decision.confidence * resource_level


# Feature: game-automation-maximization, Property 22: Decision Quality Under Load
@given(
    low_load=st.floats(min_value=0.0, max_value=1.0),
    high_load=st.floats(min_value=0.0, max_value=1.0),
)
@settings(max_examples=100, deadline=None)
def test_decision_quality_under_load_property(low_load, high_load):
    engine = DecisionEngine()
    decision = Decision(action=Action(action_type="noop"), confidence=0.9, priority=1)
    load_a, load_b = sorted([low_load, high_load])
    quality_a = engine.assess_quality(decision, load_a)
    quality_b = engine.assess_quality(decision, load_b)
    assert quality_a >= quality_b
    assert 0.0 <= quality_b <= 0.9


# Feature: game-automation-maximization, Property 23: Feedback Incorporation Speed
@given(success_rate=st.floats(min_value=0.0, max_value=1.0))
@settings(max_examples=100, deadline=None)
def test_feedback_incorporation_speed_property(success_rate):
    engine = DecisionEngine()
    decision = Decision(action=Action(action_type="noop"), confidence=0.5, priority=1)
    feedback = PerformanceFeedback(success_rate=success_rate, reward=1.0)
    start = time.monotonic()
    engine.incorporate_feedback(decision, feedback)
    elapsed = time.monotonic() - start
    assert elapsed <= 0.1
    if success_rate < 0.5:
        assert decision.confidence <= 0.5
    else:
        assert decision.confidence >= 0.5


# Feature: game-automation-maximization, Property 24: Decision Prioritization
@given(
    priorities=st.lists(st.integers(min_value=0, max_value=10), min_size=1, max_size=6)
)
@settings(max_examples=100, deadline=None)
def test_decision_prioritization_property(priorities):
    engine = DecisionEngine()
    decisions = [
        Decision(action=Action(action_type="noop"), confidence=0.2, priority=p)
        for p in priorities
    ]
    ordered = engine.prioritize_decisions(decisions)
    ordered_priorities = [d.priority for d in ordered]
    assert ordered_priorities == sorted(priorities, reverse=True)
