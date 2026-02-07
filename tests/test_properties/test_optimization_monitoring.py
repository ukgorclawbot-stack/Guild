"""Property-based tests for optimization performance monitoring."""

import importlib.util
import sys
import tempfile
from pathlib import Path

from hypothesis import given, settings, strategies as st

_ROOT = Path(__file__).resolve().parents[2]
_MONITOR_PATH = _ROOT / "core" / "optimization" / "performance_monitor.py"

_monitor_spec = importlib.util.spec_from_file_location(
    "optimization_performance_monitor", _MONITOR_PATH
)
_monitor_module = importlib.util.module_from_spec(_monitor_spec)
assert _monitor_spec and _monitor_spec.loader
sys.modules[_monitor_spec.name] = _monitor_module
_monitor_spec.loader.exec_module(_monitor_module)

PerformanceMonitor = _monitor_module.PerformanceMonitor


# Feature: optimization-plan, Property 21: Comprehensive Metrics Collection
@given(
    cpu=st.floats(min_value=0.0, max_value=100.0),
    mem=st.floats(min_value=0.0, max_value=100.0),
)
@settings(max_examples=50, deadline=None)
def test_comprehensive_metrics_collection_property(cpu: float, mem: float):
    with tempfile.TemporaryDirectory() as temp_dir:
        monitor = PerformanceMonitor(storage_path=temp_dir)
        monitor.register_component("comp")
        monitor.collect_system_metrics = lambda: {"cpu_usage": cpu, "memory_usage": mem}
        monitor.register_custom_collector("network_latency", lambda _cid: 5.0)
        metrics = monitor.collect_component_metrics("comp")
        assert metrics.cpu_usage == cpu
        assert metrics.memory_usage == mem


# Feature: optimization-plan, Property 24: Performance History Retention
@given(samples=st.integers(min_value=1, max_value=10))
@settings(max_examples=50, deadline=None)
def test_performance_history_retention_property(samples: int):
    with tempfile.TemporaryDirectory() as temp_dir:
        monitor = PerformanceMonitor(storage_path=temp_dir)
        monitor.register_component("comp")
        monitor.collect_system_metrics = lambda: {"cpu_usage": 1.0, "memory_usage": 1.0}
        for _ in range(samples):
            monitor.collect_component_metrics("comp")
        history = monitor.get_metrics_history("comp", hours=1)
        assert len(history) == samples


# Feature: optimization-plan, Property 25: Diagnostic Information Provision
@given(threshold=st.floats(min_value=0.0, max_value=100.0))
@settings(max_examples=50, deadline=None)
def test_diagnostic_information_property(threshold: float):
    with tempfile.TemporaryDirectory() as temp_dir:
        monitor = PerformanceMonitor(storage_path=temp_dir)
        monitor.register_component("comp")
        monitor.collect_system_metrics = lambda: {
            "cpu_usage": threshold,
            "memory_usage": 1.0,
        }
        monitor.set_performance_thresholds("comp", {"cpu_usage": threshold})
        monitor.collect_component_metrics("comp")
        exported = monitor.export_metrics("comp")
        assert "comp" in exported
        assert "thresholds" in exported
