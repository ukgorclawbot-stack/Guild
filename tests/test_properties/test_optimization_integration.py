"""Property-based tests for optimization integration helpers."""

import importlib.util
import sys
from pathlib import Path

from hypothesis import given, settings, strategies as st

_ROOT = Path(__file__).resolve().parents[2]
_INTEGRATOR_PATH = _ROOT / "core" / "optimization" / "optimization_integrator.py"

_integrator_spec = importlib.util.spec_from_file_location(
    "optimization_integrator", _INTEGRATOR_PATH
)
_integrator_module = importlib.util.module_from_spec(_integrator_spec)
assert _integrator_spec and _integrator_spec.loader
sys.modules[_integrator_spec.name] = _integrator_module
_integrator_spec.loader.exec_module(_integrator_module)

OptimizationIntegrator = _integrator_module.OptimizationIntegrator


# Feature: optimization-plan, Property 9: Feature Parity Preservation
@given(
    base=st.lists(st.text(min_size=1, max_size=6), min_size=1, max_size=5, unique=True)
)
@settings(max_examples=20, deadline=None)
def test_feature_parity_preservation_property(base):
    integrator = OptimizationIntegrator()
    current = base + ["extra"]
    assert integrator.feature_parity_preserved(base, current) is True


# Feature: optimization-plan, Property 10: Resource Usage Monitoring
@given(component=st.text(min_size=1, max_size=8))
@settings(max_examples=20, deadline=None)
def test_resource_usage_monitoring_property(component: str):
    integrator = OptimizationIntegrator()
    snapshot = integrator.resource_usage_snapshot(component)
    assert "cpu_usage" in snapshot
    assert "memory_usage" in snapshot


# Feature: optimization-plan, Property 15: Latency Improvement Tracking
@given(
    before=st.floats(min_value=10.0, max_value=100.0),
    after=st.floats(min_value=0.0, max_value=9.0),
)
@settings(max_examples=20, deadline=None)
def test_latency_improvement_tracking_property(before: float, after: float):
    integrator = OptimizationIntegrator()
    improvement = integrator.latency_improvement(before, after)
    assert improvement > 0


def test_end_to_end_optimization_validation():
    integrator = OptimizationIntegrator()
    result = integrator.run_validation("component_x")
    assert result["metrics_collected"] is True
