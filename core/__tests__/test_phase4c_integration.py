"""
Phase 4C Integration Tests

Tests the stability integration layer with real plugin stability wrappers.
Validates:
- Plugin auto-discovery
- Module loading
- Error classification integration
- Fallback strategy activation
- Metrics collection
- Lane D export format

Author: OpenCode Integration Framework
Date: March 28, 2026
"""

import pytest
from pathlib import Path
from unittest.mock import Mock, patch
import sys

# Add project root to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from core.plugin_stability_integration import (
    PluginStabilityRegistry,
    StabilityIntegrationEngine,
    PluginStabilityModule,
    StabilityMetrics,
    WRAPPED_PLUGINS,
    stable_execute,
    initialize_stability,
    get_integration_engine,
)


class TestPluginDiscovery:
    """Test plugin auto-discovery functionality"""

    def test_wrapped_plugins_list_complete(self):
        """All 30 wrapped plugins should be in the list"""
        assert len(WRAPPED_PLUGINS) == 30
        assert len(set(WRAPPED_PLUGINS)) == 30  # No duplicates

    def test_discover_plugins_finds_all(self):
        """Discovery should find all 30 plugins with stability wrappers"""
        registry = PluginStabilityRegistry()
        discovered = registry.discover_plugins()

        # Should discover all 30 plugins
        assert len(discovered) == 30

        # All discovered should be in WRAPPED_PLUGINS
        for plugin in discovered:
            assert plugin in WRAPPED_PLUGINS

    def test_discovery_checks_required_files(self):
        """Discovery should verify all 4 required files exist"""
        registry = PluginStabilityRegistry()
        discovered = registry.discover_plugins()

        required_files = [
            "error_classifier.py",
            "fallback_strategies.py",
            "resilience_config.py",
            "stability_wrapper.py",
        ]

        for plugin_name in discovered:
            core_dir = registry.plugins_root / plugin_name / "core"
            for required_file in required_files:
                file_path = core_dir / required_file
                assert file_path.exists(), f"{plugin_name} missing {required_file}"


class TestModuleLoading:
    """Test module loading functionality"""

    def test_load_single_plugin(self):
        """Should load a single plugin's stability modules"""
        registry = PluginStabilityRegistry()

        # Load first domain 1 plugin
        module = registry.load_plugin("docker_control")

        assert module.plugin_name == "docker_control"
        assert module.loaded is True
        assert module.load_error is None
        assert module.error_classifier is not None
        assert module.fallback_strategies is not None
        assert module.resilience_config is not None
        assert module.stability_wrapper is not None

    def test_load_all_plugins(self):
        """Should load all 30 plugin stability modules"""
        registry = PluginStabilityRegistry()
        results = registry.load_all_plugins()

        # All 30 should be in results
        assert len(results) == 30

        # Count successes
        successful = sum(1 for v in results.values() if v)
        assert successful == 30, f"Only {successful}/30 plugins loaded successfully"

    def test_cached_module_returned(self):
        """Loading same plugin twice should return cached module"""
        registry = PluginStabilityRegistry()

        module1 = registry.load_plugin("docker_control")
        module2 = registry.load_plugin("docker_control")

        assert module1 is module2


class TestErrorClassifierIntegration:
    """Test error classifier integration"""

    def test_get_plugin_classifier(self):
        """Should get plugin-specific error classifier"""
        registry = PluginStabilityRegistry()
        registry.load_plugin("docker_control")

        classifier = registry.get_classifier("docker_control")
        assert classifier is not None

    def test_fallback_to_default_classifier(self):
        """Should fall back to default classifier if plugin not loaded"""
        registry = PluginStabilityRegistry()

        # Don't load the plugin
        classifier = registry.get_classifier("nonexistent_plugin")

        # Should return default classifier
        assert classifier is not None
        assert classifier.__class__.__name__ == "DefaultErrorClassifier"

    def test_classifier_can_classify_errors(self):
        """Plugin classifier should classify errors"""
        registry = PluginStabilityRegistry()
        registry.load_plugin("docker_control")

        classifier = registry.get_classifier("docker_control")

        # Classify a sample error
        error = ValueError("Test error")
        context = {"plugin_name": "docker_control", "function_name": "test"}

        classification = classifier.classify(error, context)

        assert classification is not None
        assert hasattr(classification, "category")
        assert hasattr(classification, "severity")


class TestFallbackStrategies:
    """Test fallback strategy integration"""

    def test_get_plugin_fallback(self):
        """Should get fallback for plugin operation"""
        registry = PluginStabilityRegistry()
        registry.load_plugin("docker_control")

        fallback = registry.get_fallback("docker_control", "start_container")

        # Should never return None
        assert fallback is not None
        assert isinstance(fallback, dict)

    def test_default_fallback_for_unknown_operation(self):
        """Should return safe default for unknown operation"""
        registry = PluginStabilityRegistry()
        registry.load_plugin("docker_control")

        fallback = registry.get_fallback("docker_control", "nonexistent_operation")

        # Should still return something safe
        assert fallback is not None
        assert isinstance(fallback, dict)
        assert "status" in fallback or "data" in fallback

    def test_fallback_for_unloaded_plugin(self):
        """Should return default fallback for unloaded plugin"""
        registry = PluginStabilityRegistry()

        fallback = registry.get_fallback("nonexistent_plugin", "any_operation")

        assert fallback is not None
        assert isinstance(fallback, dict)
        assert fallback.get("status") == "fallback"


class TestResilienceConfig:
    """Test resilience configuration integration"""

    def test_get_plugin_config(self):
        """Should get plugin-specific resilience config"""
        registry = PluginStabilityRegistry()
        registry.load_plugin("docker_control")

        config = registry.get_resilience_config("docker_control")

        assert config is not None
        assert hasattr(config, "max_retries")
        assert hasattr(config, "timeout_seconds")

    def test_default_config_for_unknown_plugin(self):
        """Should return default config for unknown plugin"""
        registry = PluginStabilityRegistry()

        config = registry.get_resilience_config("nonexistent_plugin")

        assert config is not None
        assert config.max_retries == 3  # Default value


class TestStabilityIntegrationEngine:
    """Test the main integration engine"""

    def test_engine_initialization(self):
        """Engine should initialize and load all plugins"""
        engine = StabilityIntegrationEngine()
        results = engine.initialize()

        assert len(results) == 30
        assert all(results.values()), "All plugins should load successfully"

    def test_execute_successful_function(self):
        """Should execute function and track success"""
        engine = StabilityIntegrationEngine()
        engine.initialize()

        def successful_func():
            return {"result": "success"}

        result = engine.execute("docker_control", successful_func)

        assert result == {"result": "success"}
        assert engine.metrics.successful_executions == 1
        assert engine.metrics.failed_executions == 0

    def test_execute_with_fallback(self):
        """Should use fallback when function fails"""
        engine = StabilityIntegrationEngine()
        engine.initialize()

        def failing_func():
            raise ValueError("Intentional test failure")

        result = engine.execute(
            "docker_control",
            failing_func,
            operation="test_operation",
            use_fallback=True,
        )

        # Should return fallback value
        assert result is not None
        assert isinstance(result, dict)
        assert engine.metrics.fallback_activations >= 1

    def test_execute_without_fallback_raises(self):
        """Should raise when function fails and fallback disabled"""
        engine = StabilityIntegrationEngine()
        engine.initialize()

        def failing_func():
            raise ValueError("Intentional test failure")

        with pytest.raises(RuntimeError):
            engine.execute(
                "docker_control",
                failing_func,
                use_fallback=False,
            )

    def test_metrics_tracking(self):
        """Should track execution metrics"""
        engine = StabilityIntegrationEngine()
        engine.initialize()

        # Execute some functions
        def success():
            return "ok"

        def failure():
            raise ValueError("fail")

        engine.execute("docker_control", success)
        engine.execute("docker_control", success)
        engine.execute("docker_control", failure, use_fallback=True)

        metrics = engine.get_metrics()

        assert metrics["total_executions"] == 3
        assert metrics["successful_executions"] == 2
        assert "success_rate" in metrics
        assert metrics["success_rate"] > 0

    def test_lane_d_export_format(self):
        """Should export metrics in Lane D format"""
        engine = StabilityIntegrationEngine()
        engine.initialize()

        export = engine.get_lane_d_export()

        assert "stability_metrics" in export
        assert "observability" in export
        assert "plugins_loaded" in export
        assert "plugins_available" in export
        assert export["plugins_available"] == 30


class TestConvenienceFunctions:
    """Test global convenience functions"""

    def test_get_integration_engine_singleton(self):
        """Should return same engine instance"""
        engine1 = get_integration_engine()
        engine2 = get_integration_engine()

        assert engine1 is engine2

    def test_stable_execute_convenience(self):
        """stable_execute should work without manual engine setup"""
        # Reset global engine for clean test
        import core.plugin_stability_integration as module

        module._integration_engine = None

        def test_func():
            return "test_result"

        result = stable_execute("docker_control", test_func)

        # Should work (either returns result or fallback)
        assert result is not None


class TestAllDomains:
    """Test all 5 domains load correctly"""

    DOMAIN1 = [
        "docker_control",
        "ngrok_plugin",
        "go2rtc",
        "home_server",
        "hive_bridge",
        "swarm_coordinator",
    ]
    DOMAIN2 = [
        "playwright_automation",
        "skyvern_automation",
        "n8n",
        "airflow_orchestration",
        "flow_launcher",
        "rustdesk",
    ]
    DOMAIN3 = [
        "llm_router",
        "lm_studio_control",
        "maelstrom",
        "maelstrom_service_adapter",
        "merlin_service_adapter",
        "myfortress_service_adapter",
    ]
    DOMAIN4 = [
        "capability_miner",
        "capability_registry",
        "discovery_engine",
        "plugin_capability_mapper",
        "plugin_intent_router",
        "plugin_inventory",
    ]
    DOMAIN5 = [
        "knowledge_ingest",
        "vector_store",
        "observability",
        "notification_hub",
        "resource_broker",
        "scheduler",
    ]

    def test_domain1_infrastructure_loads(self):
        """Domain 1 infrastructure plugins should load"""
        registry = PluginStabilityRegistry()
        for plugin in self.DOMAIN1:
            module = registry.load_plugin(plugin)
            assert module.loaded, f"{plugin} failed to load: {module.load_error}"

    def test_domain2_web_automation_loads(self):
        """Domain 2 web & automation plugins should load"""
        registry = PluginStabilityRegistry()
        for plugin in self.DOMAIN2:
            module = registry.load_plugin(plugin)
            assert module.loaded, f"{plugin} failed to load: {module.load_error}"

    def test_domain3_ai_services_loads(self):
        """Domain 3 AI/LM services plugins should load"""
        registry = PluginStabilityRegistry()
        for plugin in self.DOMAIN3:
            module = registry.load_plugin(plugin)
            assert module.loaded, f"{plugin} failed to load: {module.load_error}"

    def test_domain4_capabilities_loads(self):
        """Domain 4 capabilities & mapping plugins should load"""
        registry = PluginStabilityRegistry()
        for plugin in self.DOMAIN4:
            module = registry.load_plugin(plugin)
            assert module.loaded, f"{plugin} failed to load: {module.load_error}"

    def test_domain5_knowledge_utilities_loads(self):
        """Domain 5 knowledge & utilities plugins should load"""
        registry = PluginStabilityRegistry()
        for plugin in self.DOMAIN5:
            module = registry.load_plugin(plugin)
            assert module.loaded, f"{plugin} failed to load: {module.load_error}"


class TestPhase4CCompletion:
    """Final validation tests for Phase 4C"""

    def test_all_30_plugins_integrated(self):
        """All 30 plugins should integrate successfully"""
        engine = StabilityIntegrationEngine()
        results = engine.initialize()

        assert len(results) == 30
        failed = [k for k, v in results.items() if not v]
        assert len(failed) == 0, f"Failed to integrate: {failed}"

    def test_observability_collection_works(self):
        """Observability should collect events"""
        engine = StabilityIntegrationEngine()
        engine.initialize()

        # Execute something to generate events
        def test_func():
            return "ok"

        engine.execute("docker_control", test_func)

        export = engine.get_lane_d_export()
        assert export["observability"]["total_events"] > 0

    def test_metrics_export_complete(self):
        """Metrics export should have all required fields"""
        engine = StabilityIntegrationEngine()
        engine.initialize()

        metrics = engine.get_metrics()

        required_fields = [
            "total_executions",
            "successful_executions",
            "failed_executions",
            "success_rate",
            "fallback_activations",
            "errors_by_category",
            "errors_by_plugin",
            "last_updated",
        ]

        for field in required_fields:
            assert field in metrics, f"Missing field: {field}"
