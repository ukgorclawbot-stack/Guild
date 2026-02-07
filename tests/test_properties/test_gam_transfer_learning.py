"""Property-based tests for GAM transfer learning and retraining."""

import importlib.util
import sys
import time
from pathlib import Path

from hypothesis import given, settings, strategies as st

_ROOT = Path(__file__).resolve().parents[2]
_TYPES_PATH = _ROOT / "core" / "gam" / "types.py"
_PIPELINE_PATH = _ROOT / "core" / "gam" / "learning_pipeline.py"

_types_spec = importlib.util.spec_from_file_location("gam_types", _TYPES_PATH)
_types_module = importlib.util.module_from_spec(_types_spec)
assert _types_spec and _types_spec.loader
sys.modules[_types_spec.name] = _types_module
_types_spec.loader.exec_module(_types_module)

_pipeline_spec = importlib.util.spec_from_file_location(
    "gam_learning_pipeline", _PIPELINE_PATH
)
_pipeline_module = importlib.util.module_from_spec(_pipeline_spec)
assert _pipeline_spec and _pipeline_spec.loader
sys.modules[_pipeline_spec.name] = _pipeline_module
_pipeline_spec.loader.exec_module(_pipeline_module)

ModelMetadata = _types_module.ModelMetadata
PerformanceFeedback = _types_module.PerformanceFeedback
LearningPipeline = _pipeline_module.LearningPipeline


# Feature: game-automation-maximization, Property 16: Transfer Learning Efficiency
@given(
    source=st.text(min_size=1, max_size=8),
    target=st.text(min_size=1, max_size=8),
)
@settings(max_examples=100, deadline=None)
def test_transfer_learning_efficiency_property(source, target):
    pipeline = LearningPipeline()
    start = time.monotonic()
    metadata = pipeline.transfer_knowledge(source, target)
    elapsed = time.monotonic() - start
    assert elapsed <= 0.1
    assert f"transfer:{source}->{target}" in metadata.tags


# Feature: game-automation-maximization, Property 18: Automatic Performance Monitoring
@given(success_rate=st.floats(min_value=0.0, max_value=1.0))
@settings(max_examples=100, deadline=None)
def test_automatic_performance_monitoring_property(success_rate):
    pipeline = LearningPipeline()
    feedback = PerformanceFeedback(
        success_rate=success_rate, latency_ms=5.0, reward=0.0
    )
    should_retrain = pipeline.monitor_performance(feedback, threshold=0.6)
    if success_rate < 0.6:
        assert should_retrain is True
        model = ModelMetadata()
        retrained = pipeline.trigger_retraining(model, reason="performance_drop")
        assert f"retrain_from:{model.model_id}" in retrained.tags
        assert "reason:performance_drop" in retrained.tags
    else:
        assert should_retrain is False
