"""Property-based tests for GAM Integration Layer."""

import importlib.util
import sys
import time
from pathlib import Path

from hypothesis import given, settings, strategies as st

_ROOT = Path(__file__).resolve().parents[2]
_LAYER_PATH = _ROOT / "core" / "gam" / "integration_layer.py"

_layer_spec = importlib.util.spec_from_file_location(
    "gam_integration_layer", _LAYER_PATH
)
_layer_module = importlib.util.module_from_spec(_layer_spec)
assert _layer_spec and _layer_spec.loader
sys.modules[_layer_spec.name] = _layer_module
_layer_spec.loader.exec_module(_layer_module)

IntegrationLayer = _layer_module.IntegrationLayer


# Feature: game-automation-maximization, Property 37: API Compatibility Preservation
@given(game_type=st.text(min_size=1, max_size=8))
@settings(max_examples=100, deadline=None)
def test_api_compatibility_preservation_property(game_type):
    layer = IntegrationLayer()
    interface = layer.get_game_interface(game_type)
    assert interface["api_version"] == "1.0"
    layer.register_component("component_x", {})
    layer.record_metric("component_x", "latency", 1.0)


# Feature: game-automation-maximization, Property 38: Cross-Game Interface Consistency
@given(game_a=st.text(min_size=1, max_size=8), game_b=st.text(min_size=1, max_size=8))
@settings(max_examples=100, deadline=None)
def test_cross_game_interface_consistency_property(game_a, game_b):
    layer = IntegrationLayer()
    iface_a = layer.get_game_interface(game_a)
    iface_b = layer.get_game_interface(game_b)
    keys_a = set(iface_a.keys()) - {"game_type"}
    keys_b = set(iface_b.keys()) - {"game_type"}
    assert keys_a == keys_b


# Feature: game-automation-maximization, Property 39: Efficient Load Distribution
@given(
    task_count=st.integers(min_value=1, max_value=12),
    instances=st.integers(min_value=1, max_value=5),
)
@settings(max_examples=100, deadline=None)
def test_efficient_load_distribution_property(task_count, instances):
    layer = IntegrationLayer()
    tasks = [f"task_{idx}" for idx in range(task_count)]
    buckets = layer.distribute_workload(instances, tasks)
    sizes = [len(bucket) for bucket in buckets]
    assert max(sizes) - min(sizes) <= 1


# Feature: game-automation-maximization, Property 40: Cloud-Native Deployment Support
@given(replicas=st.integers(min_value=1, max_value=5))
@settings(max_examples=100, deadline=None)
def test_cloud_native_deployment_support_property(replicas):
    layer = IntegrationLayer()
    spec = layer.deployment_spec(replicas, image="gam:latest")
    assert spec["replicas"] >= 1
    assert spec["kind"] == "Deployment"


# Feature: game-automation-maximization, Property 41: Rapid Game Onboarding
@given(game_id=st.text(min_size=1, max_size=8))
@settings(max_examples=100, deadline=None)
def test_rapid_game_onboarding_property(game_id):
    layer = IntegrationLayer()
    start = time.monotonic()
    profile = layer.onboard_game(game_id, config={"mode": "auto"})
    elapsed = time.monotonic() - start
    assert elapsed <= 0.1
    assert profile["status"] == "ready"
    assert profile["game_id"] == game_id


# Feature: game-automation-maximization, Property 42: Backward Compatibility Maintenance
@given(version=st.sampled_from(["0.9", "1.0", "1.1", "2.0"]))
@settings(max_examples=100, deadline=None)
def test_backward_compatibility_maintenance_property(version):
    layer = IntegrationLayer()
    if version in {"0.9", "1.0"}:
        assert layer.is_backward_compatible(version, current="1.0") is True
    else:
        assert layer.is_backward_compatible(version, current="1.0") is False
