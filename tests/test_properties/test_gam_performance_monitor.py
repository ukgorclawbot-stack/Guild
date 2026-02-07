"""Property-based tests for GAM Performance Monitor."""

import importlib.util
import sys
from pathlib import Path

from hypothesis import given, settings, strategies as st

_ROOT = Path(__file__).resolve().parents[2]
_MONITOR_PATH = _ROOT / "core" / "gam" / "performance_monitor.py"

_monitor_spec = importlib.util.spec_from_file_location(
    "gam_performance_monitor", _MONITOR_PATH
)
_monitor_module = importlib.util.module_from_spec(_monitor_spec)
assert _monitor_spec and _monitor_spec.loader
sys.modules[_monitor_spec.name] = _monitor_module
_monitor_spec.loader.exec_module(_monitor_module)

PerformanceMonitor = _monitor_module.PerformanceMonitor


# Feature: game-automation-maximization, Property 25: Real-Time Metrics Tracking
@given(
    values=st.lists(st.floats(min_value=0.0, max_value=100.0), min_size=1, max_size=6)
)
@settings(max_examples=100, deadline=None)
def test_real_time_metrics_tracking_property(values):
    monitor = PerformanceMonitor()
    component = "comp_a"
    for value in values:
        monitor.record_metric(component, "latency_ms", value)
    assert monitor.latest(component, "latency_ms") == values[-1]


# Feature: game-automation-maximization, Property 26: Automatic Optimization Triggers
@given(value=st.floats(min_value=0.0, max_value=100.0))
@settings(max_examples=100, deadline=None)
def test_automatic_optimization_triggers_property(value):
    monitor = PerformanceMonitor()
    component = "comp_b"
    monitor.record_metric(component, "error_rate", value)
    threshold = value - 0.01 if value > 0 else 0.0
    triggers = monitor.check_optimization_triggers(component, {"error_rate": threshold})
    assert "error_rate" in triggers


# Feature: game-automation-maximization, Property 27: Seamless Optimization Implementation
@given(value=st.floats(min_value=0.0, max_value=100.0))
@settings(max_examples=100, deadline=None)
def test_seamless_optimization_implementation_property(value):
    monitor = PerformanceMonitor()
    component = "comp_c"
    monitor.record_metric(component, "cpu", value)
    response = monitor.apply_optimizations(["cpu"])
    assert response["status"] == "applied"
    assert monitor.latest(component, "cpu") == value


# Feature: game-automation-maximization, Property 28: Comprehensive Analytics Generation
@given(
    values=st.lists(st.floats(min_value=0.0, max_value=50.0), min_size=1, max_size=6)
)
@settings(max_examples=100, deadline=None)
def test_comprehensive_analytics_generation_property(values):
    monitor = PerformanceMonitor()
    component = "comp_d"
    for value in values:
        monitor.record_metric(component, "throughput", value)
    analytics = monitor.generate_analytics(component)
    assert "throughput" in analytics
    assert analytics["throughput"]["latest"] == values[-1]


# Feature: game-automation-maximization, Property 29: Dynamic Resource Scaling
@given(current=st.integers(min_value=1, max_value=9))
@settings(max_examples=100, deadline=None)
def test_dynamic_resource_scaling_property(current):
    monitor = PerformanceMonitor()
    increased = monitor.scale_resources(current, target_load=0.9)
    decreased = monitor.scale_resources(current, target_load=0.1)
    stable = monitor.scale_resources(current, target_load=0.5)
    assert increased >= current
    assert decreased <= current
    assert stable == current


# Feature: game-automation-maximization, Property 30: Actionable Performance Reports
@given(value=st.floats(min_value=0.0, max_value=100.0))
@settings(max_examples=100, deadline=None)
def test_actionable_performance_reports_property(value):
    monitor = PerformanceMonitor()
    component = "comp_e"
    monitor.record_metric(component, "latency_ms", value)
    report = monitor.generate_report(
        component, {"latency_ms": value - 0.01 if value > 0 else 0.0}
    )
    assert "analytics" in report
    assert "recommendations" in report
    assert "optimize:latency_ms" in report["recommendations"]
