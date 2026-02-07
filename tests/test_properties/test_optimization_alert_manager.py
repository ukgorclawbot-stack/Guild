"""Property-based tests for optimization alert manager."""

import importlib.util
import sys
from pathlib import Path

from hypothesis import given, settings, strategies as st

_ROOT = Path(__file__).resolve().parents[2]
_ALERT_PATH = _ROOT / "core" / "optimization" / "alert_manager.py"

_alert_spec = importlib.util.spec_from_file_location(
    "optimization_alert_manager", _ALERT_PATH
)
_alert_module = importlib.util.module_from_spec(_alert_spec)
assert _alert_spec and _alert_spec.loader
sys.modules[_alert_spec.name] = _alert_module
_alert_spec.loader.exec_module(_alert_module)

AlertManager = _alert_module.AlertManager
AlertRule = _alert_module.AlertRule


# Feature: optimization-plan, Property 22: Threshold-Based Alerting
@given(value=st.floats(min_value=0.0, max_value=100.0))
@settings(max_examples=50, deadline=None)
def test_threshold_based_alerting_property(value: float):
    manager = AlertManager()
    manager.add_rule(AlertRule(metric="latency", threshold=50.0))
    alerts = manager.evaluate({"latency": value})
    if value >= 50.0:
        assert alerts
    else:
        assert not alerts


# Feature: optimization-plan, Property 23: Performance Comparison Reporting
@given(
    before=st.floats(min_value=0.0, max_value=100.0),
    after=st.floats(min_value=0.0, max_value=100.0),
)
@settings(max_examples=50, deadline=None)
def test_performance_comparison_reporting_property(before: float, after: float):
    manager = AlertManager()
    comparison = manager.compare_performance({"latency": before}, {"latency": after})
    assert comparison["latency"] == after - before
