"""Property-based tests for GAM Learning Pipeline."""

import importlib.util
import sys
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
LearningPipeline = _pipeline_module.LearningPipeline


# Feature: game-automation-maximization, Property 13: Behavioral Cloning Fidelity
@given(demo_count=st.integers(min_value=0, max_value=10))
@settings(max_examples=100, deadline=None)
def test_behavioral_cloning_fidelity_property(demo_count):
    pipeline = LearningPipeline()
    demos = [{"action": f"a_{idx}", "state": idx} for idx in range(demo_count)]
    metadata = pipeline.learn_from_demonstrations(demos)
    assert hasattr(metadata, "tags")
    assert f"demo_count:{demo_count}" in metadata.tags


# Feature: game-automation-maximization, Property 14: Safe Exploration Guarantee
@given(
    allowed_actions=st.lists(st.text(min_size=1, max_size=8), max_size=6, unique=True),
    steps=st.integers(min_value=0, max_value=6),
)
@settings(max_examples=100, deadline=None)
def test_safe_exploration_guarantee_property(allowed_actions, steps):
    pipeline = LearningPipeline()
    policy = {"allowed_actions": allowed_actions, "steps": steps}
    explored = pipeline.explore_environment({}, policy)
    assert len(explored) <= steps
    for entry in explored:
        assert entry["action"] in allowed_actions
        assert entry["safe"] is True


# Feature: game-automation-maximization, Property 15: Learning Progress Rate
@given(
    first_count=st.integers(min_value=0, max_value=10),
    second_count=st.integers(min_value=0, max_value=10),
)
@settings(max_examples=100, deadline=None)
def test_learning_progress_rate_property(first_count, second_count):
    pipeline = LearningPipeline()
    first = pipeline.train_model([{"state": idx} for idx in range(first_count)], {})
    second = pipeline.train_model([{"state": idx} for idx in range(second_count)], {})
    assert first.version != second.version
    assert f"experience_count:{first_count}" in first.tags
    assert f"experience_count:{second_count}" in second.tags


# Feature: game-automation-maximization, Property 17: Non-Disruptive Model Updates
@given(version=st.sampled_from(["0.0.1", "1.2.3", "9.9.9"]))
@settings(max_examples=100, deadline=None)
def test_non_disruptive_model_updates_property(version):
    pipeline = LearningPipeline()
    model = ModelMetadata(version=version)
    original_id = model.model_id
    pipeline.update_model(model)
    assert model.model_id == original_id
    assert model.version != version
    assert "updated" in model.tags
