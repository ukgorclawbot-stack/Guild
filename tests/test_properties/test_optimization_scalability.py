"""Property-based tests for optimization scalability components."""

import importlib.util
import sys
from pathlib import Path

from hypothesis import given, settings, strategies as st

_ROOT = Path(__file__).resolve().parents[2]
_AUTO_SCALER_PATH = _ROOT / "core" / "optimization" / "auto_scaler.py"
_LOAD_BALANCER_PATH = _ROOT / "core" / "optimization" / "load_balancer.py"

_auto_spec = importlib.util.spec_from_file_location(
    "optimization_auto_scaler", _AUTO_SCALER_PATH
)
_auto_module = importlib.util.module_from_spec(_auto_spec)
assert _auto_spec and _auto_spec.loader
sys.modules[_auto_spec.name] = _auto_module
_auto_spec.loader.exec_module(_auto_module)

_lb_spec = importlib.util.spec_from_file_location(
    "optimization_load_balancer", _LOAD_BALANCER_PATH
)
_lb_module = importlib.util.module_from_spec(_lb_spec)
assert _lb_spec and _lb_spec.loader
sys.modules[_lb_spec.name] = _lb_module
_lb_spec.loader.exec_module(_lb_module)

AutoScaler = _auto_module.AutoScaler
ScalingPolicy = _auto_module.ScalingPolicy
LoadBalancer = _lb_module.LoadBalancer
LoadBalancerNode = _lb_module.LoadBalancerNode


# Feature: optimization-plan, Property 16: Load Balancing Under High Traffic
@given(
    node_count=st.integers(min_value=2, max_value=5),
    request_count=st.integers(min_value=10, max_value=200),
)
@settings(max_examples=50, deadline=None)
def test_load_balancing_under_high_traffic_property(
    node_count: int, request_count: int
):
    balancer = LoadBalancer()
    for idx in range(node_count):
        balancer.register_node(LoadBalancerNode(node_id=f"node_{idx}", weight=1))

    counts = {f"node_{idx}": 0 for idx in range(node_count)}
    for _ in range(request_count):
        node = balancer.select_node()
        assert node is not None
        counts[node.node_id] += 1

    min_count = min(counts.values())
    max_count = max(counts.values())
    assert max_count - min_count <= 1


# Feature: optimization-plan, Property 39: Circuit Breaker Protection
def test_circuit_breaker_protection_property():
    balancer = LoadBalancer()
    balancer.register_node(LoadBalancerNode(node_id="node_a", weight=1))
    balancer.register_node(LoadBalancerNode(node_id="node_b", weight=1))

    balancer.record_failure("node_a")
    for _ in range(10):
        node = balancer.select_node()
        assert node is not None
        assert node.node_id != "node_a"


# Feature: optimization-plan, Property 18: Automatic Resource Scaling
@given(metric=st.floats(min_value=0.0, max_value=100.0))
@settings(max_examples=50, deadline=None)
def test_automatic_resource_scaling_property(metric: float):
    policy = ScalingPolicy(
        metric_name="cpu",
        scale_up_threshold=70.0,
        scale_down_threshold=30.0,
        min_instances=1,
        max_instances=5,
        cooldown_seconds=0,
    )
    scaler = AutoScaler()
    current = 3
    next_count = scaler.evaluate(metric, policy, current, now=0.0)
    if metric > 70.0:
        assert next_count >= current
    elif metric < 30.0:
        assert next_count <= current
    else:
        assert next_count == current


# Feature: optimization-plan, Property 19: Service Availability During Scaling
@given(metric=st.floats(min_value=0.0, max_value=100.0))
@settings(max_examples=50, deadline=None)
def test_service_availability_during_scaling_property(metric: float):
    policy = ScalingPolicy(
        metric_name="cpu",
        scale_up_threshold=70.0,
        scale_down_threshold=30.0,
        min_instances=2,
        max_instances=4,
        cooldown_seconds=0,
    )
    scaler = AutoScaler()
    current = 2
    next_count = scaler.evaluate(metric, policy, current, now=0.0)
    assert policy.min_instances <= next_count <= policy.max_instances


# Feature: optimization-plan, Property 20: Horizontal Scaling Support
def test_horizontal_scaling_support_property():
    policy = ScalingPolicy(
        metric_name="cpu",
        scale_up_threshold=70.0,
        scale_down_threshold=30.0,
        min_instances=1,
        max_instances=3,
        cooldown_seconds=0,
    )
    scaler = AutoScaler()
    current = 1
    first = scaler.evaluate(90.0, policy, current, now=0.0)
    second = scaler.evaluate(90.0, policy, first, now=1.0)
    assert second >= first
