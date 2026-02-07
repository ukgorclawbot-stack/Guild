"""Property-based tests for GAM Model Manager."""

import importlib.util
import sys
from pathlib import Path

from hypothesis import given, settings, strategies as st

_ROOT = Path(__file__).resolve().parents[2]
_TYPES_PATH = _ROOT / "core" / "gam" / "types.py"
_MANAGER_PATH = _ROOT / "core" / "gam" / "model_manager.py"

_types_spec = importlib.util.spec_from_file_location("gam_types", _TYPES_PATH)
_types_module = importlib.util.module_from_spec(_types_spec)
assert _types_spec and _types_spec.loader
sys.modules[_types_spec.name] = _types_module
_types_spec.loader.exec_module(_types_module)

_manager_spec = importlib.util.spec_from_file_location(
    "gam_model_manager", _MANAGER_PATH
)
_manager_module = importlib.util.module_from_spec(_manager_spec)
assert _manager_spec and _manager_spec.loader
sys.modules[_manager_spec.name] = _manager_module
_manager_spec.loader.exec_module(_manager_module)

ModelMetadata = _types_module.ModelMetadata
PerformanceFeedback = _types_module.PerformanceFeedback
ModelManager = _manager_module.ModelManager


# Feature: game-automation-maximization, Property 43: Safe Model Deployment
@given(canary_ratio=st.floats(min_value=0.0, max_value=1.0))
@settings(max_examples=100, deadline=None)
def test_safe_model_deployment_property(canary_ratio):
    manager = ModelManager()
    model = ModelMetadata()
    deployment = manager.deploy_model(model, canary_ratio=canary_ratio)
    assert deployment["status"] == "deployed"


# Feature: game-automation-maximization, Property 44: Automatic Retraining Triggers
@given(success_rate=st.floats(min_value=0.0, max_value=1.0))
@settings(max_examples=100, deadline=None)
def test_automatic_retraining_triggers_property(success_rate):
    manager = ModelManager()
    feedback = PerformanceFeedback(success_rate=success_rate)
    should_retrain = manager.should_retrain(feedback, threshold=0.7)
    if success_rate < 0.7:
        assert should_retrain is True
    else:
        assert should_retrain is False


# Feature: game-automation-maximization, Property 45: Zero-Downtime Model Transitions
def test_zero_downtime_model_transitions_property():
    manager = ModelManager()
    current = ModelMetadata(version="1.0.0")
    new = ModelMetadata(version="1.0.1")
    transition = manager.transition_model(current, new)
    assert transition["downtime_ms"] == 0


# Feature: game-automation-maximization, Property 46: Continuous Model Optimization
def test_continuous_model_optimization_property():
    manager = ModelManager()
    model = ModelMetadata()
    optimized = manager.optimize_model(model)
    assert "optimized" in optimized.tags


# Feature: game-automation-maximization, Property 47: Context-Aware Model Routing
def test_context_aware_model_routing_property():
    manager = ModelManager()
    model_a = ModelMetadata(version="1.0.0")
    model_b = ModelMetadata(version="1.2.0")
    selected = manager.route_model({"tier": "prod"}, [model_a, model_b])
    assert selected is model_b


# Feature: game-automation-maximization, Property 48: Model Version Management
def test_model_version_management_property():
    manager = ModelManager()
    model = ModelMetadata(version="2.0.0")
    manager.register_version(model)
    rolled_back = manager.rollback(model.model_id, "2.0.0")
    assert rolled_back is model
