"""Property-based tests for GAM Game State Analyzer."""

import importlib.util
import sys
import time
from pathlib import Path
from typing import List

from hypothesis import given, settings, strategies as st

_ROOT = Path(__file__).resolve().parents[2]
_STATE_ANALYZER_PATH = _ROOT / "core" / "gam" / "state_analyzer.py"
_TYPES_PATH = _ROOT / "core" / "gam" / "types.py"

_state_spec = importlib.util.spec_from_file_location(
    "gam_state_analyzer", _STATE_ANALYZER_PATH
)
_state_module = importlib.util.module_from_spec(_state_spec)
assert _state_spec and _state_spec.loader
sys.modules[_state_spec.name] = _state_module
_state_spec.loader.exec_module(_state_module)
GameStateAnalyzer = _state_module.GameStateAnalyzer

_types_spec = importlib.util.spec_from_file_location("gam_types", _TYPES_PATH)
_types_module = importlib.util.module_from_spec(_types_spec)
assert _types_spec and _types_spec.loader
sys.modules[_types_spec.name] = _types_module
_types_spec.loader.exec_module(_types_module)
GameState = _types_module.GameState


def _accuracy(predicted: List[str], expected: List[str]) -> float:
    if not expected:
        return 1.0
    if not predicted:
        return 0.0
    overlap = len(set(predicted).intersection(expected))
    return overlap / max(len(expected), 1)


# Feature: game-automation-maximization, Property 1: Visual Processing Accuracy
@given(
    entities=st.lists(st.text(min_size=1, max_size=10), max_size=5, unique=True),
    ui_elements=st.lists(st.text(min_size=1, max_size=10), max_size=5, unique=True),
    resolution=st.sampled_from(["1280x720", "1920x1080", "2560x1440"]),
)
@settings(max_examples=100, deadline=None)
def test_visual_processing_accuracy_property(entities, ui_elements, resolution):
    analyzer = GameStateAnalyzer()
    frame = {
        "frame_id": "frame_1",
        "resolution": resolution,
        "entities": entities,
        "ui_elements": ui_elements,
        "confidence": 0.99,
    }
    visual = analyzer.analyze_visual_state(frame)
    accuracy_entities = _accuracy([str(e) for e in visual.entities], entities)
    accuracy_ui = _accuracy([str(e) for e in visual.ui_elements], ui_elements)
    accuracy = (accuracy_entities + accuracy_ui) / 2
    assert accuracy >= 0.95


# Feature: game-automation-maximization, Property 2: Multi-Modal State Fusion
@given(
    include_audio=st.booleans(),
    include_structured=st.booleans(),
    confidence=st.floats(min_value=0.0, max_value=1.0),
)
@settings(max_examples=100, deadline=None)
def test_multi_modal_state_fusion_property(
    include_audio, include_structured, confidence
):
    analyzer = GameStateAnalyzer()
    inputs = {
        "visual": {
            "frame_id": "frame_2",
            "resolution": "1280x720",
            "confidence": confidence,
        },
    }
    if include_audio:
        inputs["audio"] = {"cues": [{"type": "ping"}], "confidence": confidence}
    if include_structured:
        inputs["structured"] = {"data": {"hp": 100}, "confidence": confidence}

    state = analyzer.fuse_multi_modal_state(inputs)

    assert state.visual is not None
    if include_audio:
        assert state.audio is not None
    if include_structured:
        assert state.structured is not None


# Feature: game-automation-maximization, Property 3: Real-Time Event Detection
@given(event_count=st.integers(min_value=0, max_value=5))
@settings(max_examples=100, deadline=None)
def test_real_time_event_detection_property(event_count):
    analyzer = GameStateAnalyzer()
    events = [
        {"event_type": f"evt_{idx}", "payload": {"idx": idx}}
        for idx in range(event_count)
    ]
    state = analyzer.fuse_multi_modal_state({"visual": {"frame_id": "frame_evt"}})
    state.metadata["events"] = events
    start = time.monotonic()
    detected = analyzer.detect_game_events([state])
    elapsed = time.monotonic() - start
    assert elapsed <= 0.1
    assert len(detected) == event_count


# Feature: game-automation-maximization, Property 4: State Prediction Accuracy
@given(horizon=st.integers(min_value=5, max_value=5))
@settings(max_examples=100, deadline=None)
def test_state_prediction_accuracy_property(horizon):
    analyzer = GameStateAnalyzer()
    state = analyzer.fuse_multi_modal_state({"visual": {"frame_id": "frame_pred"}})
    predictions = analyzer.predict_future_state(state, horizon=horizon)
    assert predictions
    predicted_state: GameState = predictions[0]
    accuracy = 1.0 if predicted_state.visual.frame_id == state.visual.frame_id else 0.0
    assert accuracy >= 0.8


# Feature: game-automation-maximization, Property 5: State History Preservation
@given(frame_count=st.integers(min_value=1, max_value=20))
@settings(max_examples=100, deadline=None)
def test_state_history_preservation_property(frame_count):
    analyzer = GameStateAnalyzer(history_limit=10)
    for idx in range(frame_count):
        analyzer.fuse_multi_modal_state({"visual": {"frame_id": f"frame_{idx}"}})

    expected_length = min(frame_count, 10)
    assert len(analyzer.history.states) == expected_length
    assert analyzer.history.states[-1].visual.frame_id == f"frame_{frame_count - 1}"


# Feature: game-automation-maximization, Property 6: Input Variation Robustness
@given(resolution=st.text(min_size=1, max_size=12))
@settings(max_examples=100, deadline=None)
def test_input_variation_robustness_property(resolution):
    analyzer = GameStateAnalyzer()
    visual = analyzer.analyze_visual_state(
        {"frame_id": "frame_var", "resolution": resolution, "entities": []}
    )
    assert visual.resolution == resolution
