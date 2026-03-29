"""
Plugin Stability Integration Layer

Phase 4C: Integrates the 30 plugin-specific stability wrappers with the core
stability framework for unified error handling, fallback strategies, and
observability across all AaroneousAutomationSuite plugins.

Features:
- Auto-discovery of plugin stability wrappers
- Unified execution with plugin-specific error classification
- Automatic fallback strategy activation
- Lane D observability metrics collection
- Policy gate integration for sensitive operations

Author: OpenCode Integration Framework
Date: March 28, 2026
"""

import importlib
import importlib.util
import json
import logging
import os
import random
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Type
from dataclasses import dataclass, field, asdict
from datetime import datetime

from core.chaos_engine import get_chaos_engine, FailureMode

from core.stability_framework import (
    ResilienceEngine,
    ResilienceConfig,
    ErrorClassifier,
    DefaultErrorClassifier,
    ErrorClassification,
    ErrorCategory,
    ErrorSeverity,
    ObservabilityCollector,
    ObservabilityEvent,
    PolicyGate,
    ConfigurationSchema,
    get_observability_collector,
    get_policy_gate,
)

logger = logging.getLogger(__name__)

# All 30 Phase 4B wrapped plugins
WRAPPED_PLUGINS = [
    # Domain 1: Infrastructure
    "docker_control",
    "ngrok_plugin",
    "go2rtc",
    "home_server",
    "hive_bridge",
    "swarm_coordinator",
    # Domain 2: Web & Automation
    "playwright_automation",
    "skyvern_automation",
    "n8n",
    "airflow_orchestration",
    "flow_launcher",
    "rustdesk",
    # Domain 3: AI/LM Services
    "llm_router",
    "lm_studio_control",
    "maelstrom",
    "maelstrom_service_adapter",
    "merlin_service_adapter",
    "myfortress_service_adapter",
    # Domain 4: Capabilities & Mapping
    "capability_miner",
    "capability_registry",
    "discovery_engine",
    "plugin_capability_mapper",
    "plugin_intent_router",
    "plugin_inventory",
    # Domain 5: Knowledge & Utilities
    "knowledge_ingest",
    "vector_store",
    "observability",
    "notification_hub",
    "resource_broker",
    "scheduler",
]


@dataclass
class PluginStabilityModule:
    """Container for a plugin's stability components"""

    plugin_name: str
    error_classifier: Optional[Any] = None
    fallback_strategies: Optional[Any] = None
    resilience_config: Optional[Any] = None
    stability_wrapper: Optional[Any] = None
    loaded: bool = False
    load_error: Optional[str] = None


@dataclass
class StabilityMetrics:
    """Aggregated stability metrics for reporting"""

    total_executions: int = 0
    successful_executions: int = 0
    failed_executions: int = 0
    fallback_activations: int = 0
    retries_attempted: int = 0
    circuit_breaker_trips: int = 0
    errors_by_category: Dict[str, int] = field(default_factory=dict)
    errors_by_plugin: Dict[str, int] = field(default_factory=dict)
    # Per-plugin overrides for ResilienceConfig
    plugin_configs: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    # Optimization log for Phase 7
    optimization_history: List[Dict[str, Any]] = field(default_factory=list)
    # Historical data for Phase 4G (timestamp -> success_rate)
    history: List[Dict[str, Any]] = field(default_factory=list)
    last_updated: str = field(default_factory=lambda: datetime.utcnow().isoformat())


class PluginStabilityRegistry:
    """
    Registry for plugin stability wrappers.

    Auto-discovers and loads stability modules from plugin core/ directories,
    providing a unified interface for executing plugin operations with
    error handling, fallbacks, and observability.
    """

    def __init__(self, plugins_root: str = "plugins"):
        self.plugins_root = Path(plugins_root)
        self.modules: Dict[str, PluginStabilityModule] = {}
        self.metrics = StabilityMetrics()
        self.observability = get_observability_collector()
        self.policy_gate = get_policy_gate()
        self._default_classifier = DefaultErrorClassifier()

    def discover_plugins(self) -> List[str]:
        """
        Discover all plugins with stability wrappers.

        Returns:
            List of plugin names with stability modules
        """
        discovered = []

        for plugin_name in WRAPPED_PLUGINS:
            core_dir = self.plugins_root / plugin_name / "core"
            if core_dir.exists() and core_dir.is_dir():
                # Check for required files
                required_files = [
                    "error_classifier.py",
                    "fallback_strategies.py",
                    "resilience_config.py",
                    "stability_wrapper.py",
                ]
                if all((core_dir / f).exists() for f in required_files):
                    discovered.append(plugin_name)
                    logger.debug(f"Discovered stability wrapper for: {plugin_name}")

        logger.info(f"Discovered {len(discovered)} plugins with stability wrappers")
        return discovered

    def load_plugin(self, plugin_name: str) -> PluginStabilityModule:
        """
        Load a plugin's stability modules.

        Args:
            plugin_name: Name of the plugin to load

        Returns:
            PluginStabilityModule with loaded components
        """
        if plugin_name in self.modules:
            return self.modules[plugin_name]

        module = PluginStabilityModule(plugin_name=plugin_name)
        core_path = self.plugins_root / plugin_name / "core"

        try:
            # Load error classifier
            module.error_classifier = self._load_module(
                core_path / "error_classifier.py",
                f"plugins.{plugin_name}.core.error_classifier",
            )

            # Load fallback strategies
            module.fallback_strategies = self._load_module(
                core_path / "fallback_strategies.py",
                f"plugins.{plugin_name}.core.fallback_strategies",
            )

            # Load resilience config
            module.resilience_config = self._load_module(
                core_path / "resilience_config.py",
                f"plugins.{plugin_name}.core.resilience_config",
            )

            # Load stability wrapper
            module.stability_wrapper = self._load_module(
                core_path / "stability_wrapper.py",
                f"plugins.{plugin_name}.core.stability_wrapper",
            )

            module.loaded = True
            logger.info(f"Loaded stability modules for: {plugin_name}")

        except Exception as e:
            module.load_error = str(e)
            logger.error(f"Failed to load stability modules for {plugin_name}: {e}")

        self.modules[plugin_name] = module
        return module

    def _load_module(self, file_path: Path, module_name: str) -> Any:
        """Load a Python module from file path"""
        if not file_path.exists():
            raise FileNotFoundError(f"Module not found: {file_path}")

        # Ensure proper package structure by adding __init__.py if needed
        core_dir = file_path.parent
        init_file = core_dir / "__init__.py"
        if not init_file.exists():
            init_file.touch()

        # Add parent paths to sys.path for import resolution
        import sys

        plugin_root = str(core_dir.parent.parent)
        if plugin_root not in sys.path:
            sys.path.insert(0, plugin_root)

        spec = importlib.util.spec_from_file_location(module_name, file_path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Cannot load spec for: {file_path}")

        module = importlib.util.module_from_spec(spec)

        # Add module to sys.modules so relative imports work
        sys.modules[module_name] = module

        spec.loader.exec_module(module)
        return module

    def load_all_plugins(self) -> Dict[str, bool]:
        """
        Load all discovered plugins.

        Returns:
            Dict mapping plugin names to load success status
        """
        results = {}
        discovered = self.discover_plugins()

        for plugin_name in discovered:
            module = self.load_plugin(plugin_name)
            results[plugin_name] = module.loaded

        loaded_count = sum(1 for v in results.values() if v)
        logger.info(f"Loaded {loaded_count}/{len(results)} plugin stability modules")
        return results

    def get_classifier(self, plugin_name: str) -> ErrorClassifier:
        """
        Get the error classifier for a plugin.

        Falls back to default classifier if plugin-specific not available.
        """
        module = self.modules.get(plugin_name)

        if module and module.error_classifier:
            # Try to get ErrorClassifier class name from module
            # Mapping from plugin name to class name (e.g., docker_control -> DockerControlErrorClassifier)
            parts = plugin_name.split("_")
            class_name = "".join(p.capitalize() for p in parts) + "ErrorClassifier"

            classifier_class = getattr(module.error_classifier, class_name, None)

            # Fallback to generic "ErrorClassifier" if specific name not found
            if not classifier_class:
                classifier_class = getattr(
                    module.error_classifier, "ErrorClassifier", None
                )

            if classifier_class:
                try:
                    return classifier_class()
                except Exception as e:
                    logger.warning(
                        f"Failed to instantiate classifier for {plugin_name}: {e}"
                    )

        return self._default_classifier

    def get_fallback(self, plugin_name: str, operation: str) -> Dict[str, Any]:
        """
        Get fallback value for a plugin operation.

        Args:
            plugin_name: Name of the plugin
            operation: Operation type (e.g., "query", "execute", "connect")

        Returns:
            Safe fallback value (never None)
        """
        module = self.modules.get(plugin_name)

        if module and module.fallback_strategies:
            # Try to get FallbackStrategies class from module
            strategies_class = getattr(
                module.fallback_strategies, "FallbackStrategies", None
            )
            if strategies_class:
                try:
                    get_fallback = getattr(strategies_class, "get_fallback", None)
                    if get_fallback:
                        result = get_fallback(operation)
                        if result is not None:
                            return result
                except Exception as e:
                    logger.warning(f"Fallback strategy error for {plugin_name}: {e}")

        # Default fallback
        return {
            "status": "fallback",
            "plugin": plugin_name,
            "operation": operation,
            "data": [],
            "message": "Using default fallback due to error",
        }

    def get_resilience_config(self, plugin_name: str) -> ResilienceConfig:
        """
        Get resilience configuration for a plugin.

        Checks for user overrides in self.metrics.plugin_configs,
        then plugin-specific modules, then defaults.
        """
        # User overrides
        overrides = self.metrics.plugin_configs.get(plugin_name, {})
        if overrides:
            return ResilienceConfig(
                max_retries=overrides.get("max_retries", 3),
                timeout_seconds=overrides.get("timeout_seconds", 30.0),
                initial_backoff_seconds=overrides.get("initial_backoff_seconds", 1.0),
            )

        module = self.modules.get(plugin_name)

        if module and module.resilience_config:
            # Try to get config factory from module
            create_config = getattr(
                module.resilience_config, "create_resilience_config", None
            )
            if create_config:
                try:
                    config = create_config()
                    if isinstance(config, ResilienceConfig):
                        return config
                    # If it's a custom config class, extract values
                    return ResilienceConfig(
                        max_retries=getattr(config, "max_retries", 3),
                        timeout_seconds=getattr(config, "timeout", 30.0),
                        initial_backoff_seconds=getattr(config, "retry_delay", 1.0),
                    )
                except Exception as e:
                    logger.warning(f"Config error for {plugin_name}: {e}")

        return ResilienceConfig()


class StabilityIntegrationEngine:
    """
    Main integration engine for executing plugin operations with stability.

    Combines:
    - Plugin-specific error classification
    - Automatic fallback strategies
    - Resilience configuration
    - Observability metrics collection
    - Policy gate integration
    """

    def __init__(self, registry: Optional[PluginStabilityRegistry] = None):
        self.registry = registry or PluginStabilityRegistry()
        self.observability = get_observability_collector()
        self.policy_gate = get_policy_gate()
        self.metrics = StabilityMetrics()
        self.persistence_path = Path("config/stability_metrics.json")
        self._load_persistence()

    def _load_persistence(self):
        """Load metrics from disk if available"""
        if self.persistence_path.exists():
            try:
                with open(self.persistence_path, "r") as f:
                    data = json.load(f)
                    self.metrics.total_executions = data.get("total_executions", 0)
                    self.metrics.successful_executions = data.get(
                        "successful_executions", 0
                    )
                    self.metrics.failed_executions = data.get("failed_executions", 0)
                    self.metrics.fallback_activations = data.get(
                        "fallback_activations", 0
                    )
                    self.metrics.retries_attempted = data.get("retries_attempted", 0)
                    self.metrics.circuit_breaker_trips = data.get(
                        "circuit_breaker_trips", 0
                    )
                    self.metrics.errors_by_category = data.get("errors_by_category", {})
                    self.metrics.errors_by_plugin = data.get("errors_by_plugin", {})
                    self.metrics.plugin_configs = data.get("plugin_configs", {})
                    self.metrics.optimization_history = data.get(
                        "optimization_history", []
                    )
                    self.metrics.history = data.get("history", [])
                    self.metrics.last_updated = data.get(
                        "last_updated", datetime.utcnow().isoformat()
                    )
                logger.info(f"Loaded stability metrics from {self.persistence_path}")
            except Exception as e:
                logger.error(f"Failed to load stability metrics: {e}")

    def _save_persistence(self):
        """Save metrics to disk, including history and config"""
        try:
            # Update history (Phase 4G) - record current success rate if it changed
            now = datetime.utcnow()
            timestamp = now.isoformat()

            success_rate = (
                self.metrics.successful_executions / self.metrics.total_executions
                if self.metrics.total_executions > 0
                else 0.0
            )

            # Record a historical point every 5 mins max or when first point
            if not self.metrics.history or (
                datetime.fromisoformat(self.metrics.history[-1]["timestamp"])
                < now.replace(minute=now.minute - 5)
            ):
                self.metrics.history.append(
                    {
                        "timestamp": timestamp,
                        "success_rate": success_rate,
                        "total_executions": self.metrics.total_executions,
                    }
                )
                # Keep last 100 points
                self.metrics.history = self.metrics.history[-100:]

            self.persistence_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.persistence_path, "w") as f:
                json.dump(asdict(self.metrics), f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save stability metrics: {e}")

    def update_plugin_config(self, plugin_name: str, config: Dict[str, Any]):
        """Update a plugin's resilience config override"""
        if "max_retries" in config or "timeout_seconds" in config:
            self.metrics.plugin_configs[plugin_name] = config
            self._save_persistence()
            logger.info(f"Stability config updated for {plugin_name}")

    def reset_metrics(self):
        """Reset all stability metrics"""
        self.metrics = StabilityMetrics()
        self._save_persistence()
        logger.info("Stability metrics have been reset.")

    def run_stress_test(self, plugin_name: str, iterations: int = 10) -> Dict[str, Any]:
        """
        Phase 5B: Stress test a plugin by injecting failures.
        Validates stability wrappers and resilience logic.
        """
        chaos = get_chaos_engine()
        # Configure chaos to fail 50% of the time with various modes
        chaos.configure_fault(
            plugin_name,
            probability=0.5,
            mode=random.choice(
                [FailureMode.TIMEOUT, FailureMode.NETWORK_ERROR, FailureMode.API_ERROR]
            ),
        )

        results = {
            "plugin": plugin_name,
            "iterations": iterations,
            "success": 0,
            "failure": 0,
            "fallback_used": 0,
            "errors": [],
        }

        logger.info(f"Starting stability stress test for {plugin_name}...")

        # We need a dummy function that 'succeeds' when not failing via chaos
        def dummy_op(*args, **kwargs):
            return {"status": "ok", "plugin": plugin_name}

        for i in range(iterations):
            try:
                # Wrap dummy_op with chaos then pass to stability engine
                # Note: Stability engine will use the plugin's actual wrapper if available,
                # but for stress testing we use stable_execute directly on a dummy.
                result = self.execute(
                    plugin_name,
                    chaos.inject,
                    plugin_name,
                    dummy_op,
                    operation="stress_test",
                )

                if isinstance(result, dict) and result.get("status") == "fallback":
                    results["fallback_used"] += 1
                else:
                    results["success"] += 1
            except Exception as e:
                results["failure"] += 1
                results["errors"].append(str(e))

            # Small delay between stress iterations
            time.sleep(0.05)

        chaos.clear_faults(plugin_name)
        logger.info(f"Stress test complete: {results}")
        return results

    def auto_tune_plugin(self, plugin_name: str) -> Dict[str, Any]:
        """
        Phase 7A: Automated Stability Optimization.
        Analyzes failures and stress test results to auto-tune
        retries and timeouts.
        """
        # 1. Run a baseline stress test (baseline data)
        stress_results = self.run_stress_test(plugin_name, iterations=20)

        current_config = self.metrics.plugin_configs.get(
            plugin_name, {"max_retries": 3, "timeout_seconds": 30}
        )

        new_config = current_config.copy()
        reason = "Stability optimization complete."

        # 2. Heuristic tuning logic (Agentic Simulation)
        # If failures are high relative to fallbacks, increase retries
        if stress_results["failure"] > 5:
            new_config["max_retries"] = min(8, new_config.get("max_retries", 3) + 2)
            reason = f"High failure rate ({stress_results['failure']}/20) detected. Increasing retries to {new_config['max_retries']}."

        # If error categories show many timeouts, increase timeout
        plugin_errors = self.metrics.errors_by_plugin.get(plugin_name, 0)
        if plugin_errors > 10:
            new_config["timeout_seconds"] = min(
                120, new_config.get("timeout_seconds", 30) + 15
            )
            reason += f" High historical error count ({plugin_errors}). Extending timeout to {new_config['timeout_seconds']}s."

        # 3. Apply and log
        if new_config != current_config:
            self.update_plugin_config(plugin_name, new_config)
            opt_entry = {
                "timestamp": datetime.utcnow().isoformat(),
                "plugin": plugin_name,
                "old_config": current_config,
                "new_config": new_config,
                "reason": reason,
            }
            self.metrics.optimization_history.append(opt_entry)
            self.metrics.optimization_history = self.metrics.optimization_history[-50:]
            self._save_persistence()

        return {
            "plugin": plugin_name,
            "optimized": new_config != current_config,
            "config": new_config,
            "reason": reason,
            "stress_test_summary": stress_results,
        }

    def initialize(self) -> Dict[str, bool]:
        """
        Initialize the integration engine by loading all plugins.

        Returns:
            Dict mapping plugin names to load status
        """
        return self.registry.load_all_plugins()

    def execute(
        self,
        plugin_name: str,
        func: Callable,
        *args,
        operation: str = "execute",
        use_fallback: bool = True,
        check_policy: bool = False,
        **kwargs,
    ) -> Any:
        """
        Execute a plugin operation with full stability support.

        Args:
            plugin_name: Name of the plugin
            func: Function to execute
            operation: Operation type for fallback selection
            use_fallback: Whether to use fallback on failure
            check_policy: Whether to check policy gate before execution
            **kwargs: Additional arguments for the function

        Returns:
            Result from function or fallback value
        """
        self.metrics.total_executions += 1
        context = {
            "plugin_name": plugin_name,
            "function_name": getattr(func, "__name__", "unknown"),
            "operation": operation,
            "timestamp": datetime.utcnow().isoformat(),
        }

        # Policy gate check
        if check_policy:
            allowed, reason = self.policy_gate.check_policy(
                action=operation,
                resource=plugin_name,
                context=context,
            )
            if not allowed:
                self._record_event(
                    "policy_denied",
                    plugin_name,
                    operation,
                    ErrorSeverity.HIGH,
                    ErrorCategory.POLICY_VIOLATION,
                )
                raise PermissionError(f"Policy denied: {reason}")

        # Get plugin-specific components
        classifier = self.registry.get_classifier(plugin_name)
        config = self.registry.get_resilience_config(plugin_name)

        # Create resilience engine with plugin-specific classifier
        engine = ResilienceEngine(error_classifier=classifier, config=config)

        # Define fallback function
        fallback_func = None
        if use_fallback:

            def fallback_func(*args, **kwargs):
                self.metrics.fallback_activations += 1
                self._record_event(
                    "fallback_activated",
                    plugin_name,
                    operation,
                    ErrorSeverity.MEDIUM,
                    ErrorCategory.UNKNOWN,
                )
                return self.registry.get_fallback(plugin_name, operation)

        try:
            result = engine.execute_with_resilience(
                func,
                *args,
                context=context,
                fallback_func=fallback_func,
                **kwargs,
            )
            self.metrics.successful_executions += 1
            self._record_event(
                "execution_success",
                plugin_name,
                operation,
                ErrorSeverity.INFO,
                ErrorCategory.UNKNOWN,
            )
            self._save_persistence()
            return result

        except Exception as e:
            self.metrics.failed_executions += 1
            self._save_persistence()

            # Classify error for metrics
            try:
                # Check if classify expects context
                import inspect

                sig = inspect.signature(classifier.classify)
                if "context" in sig.parameters:
                    classification = classifier.classify(e, context=context)
                else:
                    classification = classifier.classify(e)

                category_key = classification.category.value
                self.metrics.errors_by_category[category_key] = (
                    self.metrics.errors_by_category.get(category_key, 0) + 1
                )
                self.metrics.errors_by_plugin[plugin_name] = (
                    self.metrics.errors_by_plugin.get(plugin_name, 0) + 1
                )

                self._record_event(
                    "execution_failed",
                    plugin_name,
                    operation,
                    classification.severity,
                    classification.category,
                    {
                        "error": str(e),
                        "classification": classification.remediation_hint,
                    },
                )
            except Exception as classification_err:
                logger.error(
                    f"Classification failed for {plugin_name}: {classification_err}"
                )
                # Fallback to default classification if specific fails
                classification = self.registry._default_classifier.classify(e, context)

            # Re-raise if no fallback available
            if not use_fallback:
                raise RuntimeError(f"Plugin {plugin_name} execution failed: {e}") from e

            # Return fallback (increment counter if fallback_func wasn't already called)
            self.metrics.fallback_activations += 1
            self._record_event(
                "fallback_activated",
                plugin_name,
                operation,
                ErrorSeverity.MEDIUM,
                ErrorCategory.UNKNOWN,
            )
            return self.registry.get_fallback(plugin_name, operation)

    def _record_event(
        self,
        event_type: str,
        plugin_name: str,
        operation: str,
        severity: ErrorSeverity,
        category: ErrorCategory,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """Record an observability event"""
        # Threshold-based Alerting (Phase 4E)
        if event_type == "execution_failed":
            plugin_errors = self.metrics.errors_by_plugin.get(plugin_name, 0)
            if plugin_errors >= 5:
                logger.warning(
                    f"Stability Alert: Plugin '{plugin_name}' has reached {plugin_errors} failures!"
                )
                if metadata is None:
                    metadata = {}
                metadata["stability_alert"] = "high_failure_count"

        event = ObservabilityEvent(
            event_type=event_type,
            severity=severity,
            plugin_name=plugin_name,
            function_name=operation,
            category=category,
            metadata=metadata or {},
        )
        self.observability.record_event(event)

    def get_metrics(self) -> Dict[str, Any]:
        """Get current stability metrics"""
        self.metrics.last_updated = datetime.utcnow().isoformat()
        return {
            "total_executions": self.metrics.total_executions,
            "successful_executions": self.metrics.successful_executions,
            "failed_executions": self.metrics.failed_executions,
            "success_rate": (
                self.metrics.successful_executions / self.metrics.total_executions
                if self.metrics.total_executions > 0
                else 0.0
            ),
            "fallback_activations": self.metrics.fallback_activations,
            "retries_attempted": self.metrics.retries_attempted,
            "circuit_breaker_trips": self.metrics.circuit_breaker_trips,
            "errors_by_category": self.metrics.errors_by_category,
            "errors_by_plugin": self.metrics.errors_by_plugin,
            "last_updated": self.metrics.last_updated,
        }

    def get_lane_d_export(self) -> Dict[str, Any]:
        """Export metrics for Lane D analysis"""
        return {
            "stability_metrics": self.get_metrics(),
            "observability": self.observability.export_for_lane_d(),
            "plugins_loaded": len(self.registry.modules),
            "plugins_available": len(WRAPPED_PLUGINS),
        }


# Global integration engine instance
_integration_engine: Optional[StabilityIntegrationEngine] = None


def get_integration_engine() -> StabilityIntegrationEngine:
    """Get the global stability integration engine"""
    global _integration_engine
    if _integration_engine is None:
        _integration_engine = StabilityIntegrationEngine()
    return _integration_engine


def stable_execute(
    plugin_name: str,
    func: Callable,
    *args,
    operation: str = "execute",
    **kwargs,
) -> Any:
    """
    Convenience function for executing with stability.

    Usage:
        from core.plugin_stability_integration import stable_execute

        result = stable_execute(
            "docker_control",
            docker_start_container,
            container_id="abc123",
            operation="start_container",
        )
    """
    engine = get_integration_engine()
    return engine.execute(plugin_name, func, *args, operation=operation, **kwargs)


def initialize_stability() -> Dict[str, bool]:
    """
    Initialize the stability integration system.

    Call this at application startup to load all plugin stability wrappers.

    Returns:
        Dict mapping plugin names to load status
    """
    engine = get_integration_engine()
    return engine.initialize()
