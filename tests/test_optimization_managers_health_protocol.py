"""Health protocol tests for optimization-layer managers (Wave 2 batch)."""

import pytest
from collections import defaultdict

from core.optimization.async_orchestrator import RetryManager
from core.optimization.intelligence_cache import (
    AdaptiveTTLManager,
    PredictiveCacheManager,
    MemoryManager,
)
from core.optimization.llm_backend_manager import DynamicLLMBackendManager
from core.optimization.plugin_consolidation import PluginConsolidationManager
from core.manager_health_protocol import HealthStatus, LifecycleState


# ---------------------------------------------------------------------------
# RetryManager
# ---------------------------------------------------------------------------

class TestRetryManagerGetStatus:
    def test_get_status_valid(self):
        mgr = RetryManager()
        status = mgr.get_status()
        assert "service_name" in status
        assert status["service_name"] == "RetryManager"
        assert "lifecycle_state" in status
        assert "health_status" in status

    def test_metrics_tracked_tasks(self):
        mgr = RetryManager()
        mgr.record_retry("task-1")
        mgr.record_retry("task-2")
        status = mgr.get_status()
        assert status["metrics"]["tracked_tasks"] == 2

    def test_metrics_empty_initially(self):
        mgr = RetryManager()
        status = mgr.get_status()
        assert status["metrics"]["tracked_tasks"] == 0


class TestRetryManagerHealthCheck:
    def test_health_check_valid(self):
        mgr = RetryManager()
        result = mgr.health_check()
        assert result.is_healthy is True
        assert result.status == HealthStatus.HEALTHY

    def test_lifecycle_running_check(self):
        mgr = RetryManager()
        result = mgr.health_check()
        assert result.checks["lifecycle_running"] is True

    def test_history_dict_ok_check(self):
        mgr = RetryManager()
        result = mgr.health_check()
        assert result.checks["history_dict_ok"] is True


class TestRetryManagerLifecycleState:
    def test_lifecycle_running_after_init(self):
        mgr = RetryManager()
        assert mgr._lifecycle_state == LifecycleState.RUNNING


# ---------------------------------------------------------------------------
# AdaptiveTTLManager
# ---------------------------------------------------------------------------

class TestAdaptiveTTLManagerGetStatus:
    def test_get_status_valid(self):
        mgr = AdaptiveTTLManager()
        status = mgr.get_status()
        assert "service_name" in status
        assert status["service_name"] == "AdaptiveTTLManager"
        assert "lifecycle_state" in status
        assert "health_status" in status

    def test_metrics_tracked_keys(self):
        mgr = AdaptiveTTLManager()
        mgr.record_access("key-1")
        mgr.record_access("key-2")
        status = mgr.get_status()
        assert status["metrics"]["tracked_keys"] == 2

    def test_metrics_base_ttl(self):
        mgr = AdaptiveTTLManager()
        status = mgr.get_status()
        assert status["metrics"]["base_ttl"] == 3600.0


class TestAdaptiveTTLManagerHealthCheck:
    def test_health_check_valid(self):
        mgr = AdaptiveTTLManager()
        result = mgr.health_check()
        assert result.is_healthy is True
        assert result.status == HealthStatus.HEALTHY

    def test_lifecycle_running_check(self):
        mgr = AdaptiveTTLManager()
        result = mgr.health_check()
        assert result.checks["lifecycle_running"] is True

    def test_patterns_dict_ok_check(self):
        mgr = AdaptiveTTLManager()
        result = mgr.health_check()
        assert result.checks["patterns_dict_ok"] is True


class TestAdaptiveTTLManagerLifecycleState:
    def test_lifecycle_running_after_init(self):
        mgr = AdaptiveTTLManager()
        assert mgr._lifecycle_state == LifecycleState.RUNNING


# ---------------------------------------------------------------------------
# PredictiveCacheManager
# ---------------------------------------------------------------------------

class _FakeCacheRef:
    """Minimal stand-in for UnifiedIntelligenceCache used in tests."""
    def has_key(self, key: str) -> bool:
        return False


class TestPredictiveCacheManagerGetStatus:
    def test_get_status_valid(self):
        mgr = PredictiveCacheManager(_FakeCacheRef())
        status = mgr.get_status()
        assert "service_name" in status
        assert status["service_name"] == "PredictiveCacheManager"
        assert "lifecycle_state" in status
        assert "health_status" in status

    def test_metrics_tracked_patterns(self):
        mgr = PredictiveCacheManager(_FakeCacheRef())
        mgr.record_usage_pattern("key-a", ["key-b", "key-c"])
        status = mgr.get_status()
        assert status["metrics"]["tracked_patterns"] == 1

    def test_metrics_prediction_scores(self):
        mgr = PredictiveCacheManager(_FakeCacheRef())
        status = mgr.get_status()
        assert "prediction_scores" in status["metrics"]


class TestPredictiveCacheManagerHealthCheck:
    def test_health_check_valid(self):
        mgr = PredictiveCacheManager(_FakeCacheRef())
        result = mgr.health_check()
        assert result.is_healthy is True
        assert result.status == HealthStatus.HEALTHY

    def test_lifecycle_running_check(self):
        mgr = PredictiveCacheManager(_FakeCacheRef())
        result = mgr.health_check()
        assert result.checks["lifecycle_running"] is True

    def test_patterns_dict_ok_check(self):
        mgr = PredictiveCacheManager(_FakeCacheRef())
        result = mgr.health_check()
        assert result.checks["patterns_dict_ok"] is True


class TestPredictiveCacheManagerLifecycleState:
    def test_lifecycle_running_after_init(self):
        mgr = PredictiveCacheManager(_FakeCacheRef())
        assert mgr._lifecycle_state == LifecycleState.RUNNING


# ---------------------------------------------------------------------------
# MemoryManager
# ---------------------------------------------------------------------------

class TestMemoryManagerGetStatus:
    def test_get_status_valid(self):
        mgr = MemoryManager()
        status = mgr.get_status()
        assert "service_name" in status
        assert status["service_name"] == "MemoryManager"
        assert "lifecycle_state" in status
        assert "health_status" in status

    def test_metrics_max_memory_mb(self):
        mgr = MemoryManager(max_memory_mb=256)
        status = mgr.get_status()
        assert status["metrics"]["max_memory_mb"] == 256

    def test_metrics_compression_threshold(self):
        mgr = MemoryManager()
        status = mgr.get_status()
        assert status["metrics"]["compression_threshold"] == 1024


class TestMemoryManagerHealthCheck:
    def test_health_check_valid(self):
        mgr = MemoryManager()
        result = mgr.health_check()
        assert result.is_healthy is True
        assert result.status == HealthStatus.HEALTHY

    def test_lifecycle_running_check(self):
        mgr = MemoryManager()
        result = mgr.health_check()
        assert result.checks["lifecycle_running"] is True

    def test_memory_limit_valid_check(self):
        mgr = MemoryManager()
        result = mgr.health_check()
        assert result.checks["memory_limit_valid"] is True


class TestMemoryManagerLifecycleState:
    def test_lifecycle_running_after_init(self):
        mgr = MemoryManager()
        assert mgr._lifecycle_state == LifecycleState.RUNNING


# ---------------------------------------------------------------------------
# DynamicLLMBackendManager
# ---------------------------------------------------------------------------

class TestDynamicLLMBackendManagerGetStatus:
    def test_get_status_valid(self, monkeypatch):
        monkeypatch.setattr(DynamicLLMBackendManager, "_start_background_tasks", lambda self: None)
        mgr = DynamicLLMBackendManager(memory_limit_mb=1024.0)
        status = mgr.get_status()
        assert "service_name" in status
        assert status["service_name"] == "DynamicLLMBackendManager"
        assert "lifecycle_state" in status
        assert "health_status" in status

    def test_metrics_backends_count(self, monkeypatch):
        monkeypatch.setattr(DynamicLLMBackendManager, "_start_background_tasks", lambda self: None)
        mgr = DynamicLLMBackendManager()
        status = mgr.get_status()
        assert "backends_count" in status["metrics"]

    def test_metrics_memory_limit(self, monkeypatch):
        monkeypatch.setattr(DynamicLLMBackendManager, "_start_background_tasks", lambda self: None)
        mgr = DynamicLLMBackendManager(memory_limit_mb=2048.0)
        status = mgr.get_status()
        assert status["metrics"]["memory_limit_mb"] == 2048.0


class TestDynamicLLMBackendManagerHealthCheck:
    def test_health_check_valid(self, monkeypatch):
        monkeypatch.setattr(DynamicLLMBackendManager, "_start_background_tasks", lambda self: None)
        mgr = DynamicLLMBackendManager()
        result = mgr.health_check()
        assert result.is_healthy is True
        assert result.status == HealthStatus.HEALTHY

    def test_lifecycle_running_check(self, monkeypatch):
        monkeypatch.setattr(DynamicLLMBackendManager, "_start_background_tasks", lambda self: None)
        mgr = DynamicLLMBackendManager()
        result = mgr.health_check()
        assert result.checks["lifecycle_running"] is True

    def test_backends_dict_ok_check(self, monkeypatch):
        monkeypatch.setattr(DynamicLLMBackendManager, "_start_background_tasks", lambda self: None)
        mgr = DynamicLLMBackendManager()
        result = mgr.health_check()
        assert result.checks["backends_dict_ok"] is True


class TestDynamicLLMBackendManagerLifecycleState:
    def test_lifecycle_running_after_init(self, monkeypatch):
        monkeypatch.setattr(DynamicLLMBackendManager, "_start_background_tasks", lambda self: None)
        mgr = DynamicLLMBackendManager()
        assert mgr._lifecycle_state == LifecycleState.RUNNING


# ---------------------------------------------------------------------------
# PluginConsolidationManager
# ---------------------------------------------------------------------------

class TestPluginConsolidationManagerGetStatus:
    def test_get_status_valid(self):
        mgr = PluginConsolidationManager()
        status = mgr.get_status()
        assert "service_name" in status
        assert status["service_name"] == "PluginConsolidationManager"
        assert "lifecycle_state" in status
        assert "health_status" in status

    def test_metrics_directories_count(self):
        mgr = PluginConsolidationManager(plugin_directories=["a", "b", "c"])
        status = mgr.get_status()
        assert status["metrics"]["directories_count"] == 3

    def test_metrics_plugin_cache_count(self):
        mgr = PluginConsolidationManager()
        status = mgr.get_status()
        assert status["metrics"]["plugin_cache_count"] == 0


class TestPluginConsolidationManagerHealthCheck:
    def test_health_check_valid(self):
        mgr = PluginConsolidationManager()
        result = mgr.health_check()
        assert result.is_healthy is True
        assert result.status == HealthStatus.HEALTHY

    def test_lifecycle_running_check(self):
        mgr = PluginConsolidationManager()
        result = mgr.health_check()
        assert result.checks["lifecycle_running"] is True

    def test_plugin_cache_ok_check(self):
        mgr = PluginConsolidationManager()
        result = mgr.health_check()
        assert result.checks["plugin_cache_ok"] is True


class TestPluginConsolidationManagerLifecycleState:
    def test_lifecycle_running_after_init(self):
        mgr = PluginConsolidationManager()
        assert mgr._lifecycle_state == LifecycleState.RUNNING
