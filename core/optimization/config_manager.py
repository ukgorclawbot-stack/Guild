"""
Configuration management system for AAS optimization parameters.

This module provides hot-reloadable configuration management with validation
and profile support as required by Requirements 6.1, 6.2, 6.3, 6.4.
"""

import json
import os
import threading
import time
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import Dict, Any, Optional, List, Callable
from datetime import datetime, timezone
import yaml
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)

try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler
except Exception:  # pragma: no cover - optional dependency

    class FileSystemEventHandler:  # type: ignore
        def __init__(self, *args, **kwargs):
            pass

    class Observer:  # type: ignore
        def schedule(self, *args, **kwargs):
            return None

        def start(self):
            return None

        def stop(self):
            return None

        def join(self, *args, **kwargs):
            return None


@dataclass
class CacheConfiguration:
    """Cache configuration model."""

    cache_type: str  # 'intelligence', 'api_response', 'plugin_data'
    ttl_seconds: int
    max_size_mb: int
    eviction_policy: str  # 'lru', 'lfu', 'adaptive'
    compression_enabled: bool
    predictive_loading: bool


@dataclass
class CommunicationProtocol:
    """Communication protocol configuration model."""

    protocol_type: str  # 'grpc', 'http', 'direct'
    endpoint: str
    serialization: str  # 'protobuf', 'json', 'binary'
    compression: bool
    encryption: bool
    connection_pool_size: int
    enabled: bool = True


@dataclass
class BatchProcessingConfig:
    """Batch processing configuration."""

    max_batch_size: int = 25
    timeout_seconds: int = 30
    similarity_threshold: float = 0.8
    enabled: bool = True


@dataclass
class ScalingPolicy:
    """Auto-scaling policy configuration."""

    metric_name: str
    scale_up_threshold: float
    scale_down_threshold: float
    min_instances: int
    max_instances: int
    cooldown_seconds: int


@dataclass
class MonitoringConfiguration:
    """Monitoring system configuration."""

    collection_interval_seconds: float = 5.0
    retention_days: int = 30
    alert_thresholds: Dict[str, float] = field(default_factory=dict)
    enabled_metrics: List[str] = field(default_factory=list)


@dataclass
class OptimizationConfiguration:
    """Complete optimization configuration model."""

    communication_protocols: List[CommunicationProtocol] = field(default_factory=list)
    cache_configurations: List[CacheConfiguration] = field(default_factory=list)
    batch_processing_config: BatchProcessingConfig = field(
        default_factory=BatchProcessingConfig
    )
    scaling_policies: List[ScalingPolicy] = field(default_factory=list)
    monitoring_config: MonitoringConfiguration = field(
        default_factory=MonitoringConfiguration
    )

    # Profile information
    profile_name: str = "default"
    environment: str = "development"  # development, staging, production

    # Metadata
    version: str = "1.0.0"
    last_updated: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class ConfigurationValidator:
    """Validates optimization configuration parameters."""

    @staticmethod
    def validate_cache_config(config: CacheConfiguration) -> List[str]:
        """Validate cache configuration."""
        errors = []

        if config.cache_type not in ["intelligence", "api_response", "plugin_data"]:
            errors.append(f"Invalid cache_type: {config.cache_type}")

        if config.ttl_seconds <= 0:
            errors.append("ttl_seconds must be positive")

        if config.max_size_mb <= 0:
            errors.append("max_size_mb must be positive")

        if config.eviction_policy not in ["lru", "lfu", "adaptive"]:
            errors.append(f"Invalid eviction_policy: {config.eviction_policy}")

        return errors

    @staticmethod
    def validate_communication_protocol(config: CommunicationProtocol) -> List[str]:
        """Validate communication protocol configuration."""
        errors = []

        if config.protocol_type not in ["grpc", "http", "direct"]:
            errors.append(f"Invalid protocol_type: {config.protocol_type}")

        if not config.endpoint:
            errors.append("endpoint cannot be empty")

        if config.serialization not in ["protobuf", "json", "binary"]:
            errors.append(f"Invalid serialization: {config.serialization}")

        if config.connection_pool_size <= 0:
            errors.append("connection_pool_size must be positive")

        if not isinstance(config.enabled, bool):
            errors.append("enabled must be a boolean")

        return errors

    @staticmethod
    def validate_batch_config(config: BatchProcessingConfig) -> List[str]:
        """Validate batch processing configuration."""
        errors = []

        if config.max_batch_size <= 0:
            errors.append("max_batch_size must be positive")

        if config.timeout_seconds <= 0:
            errors.append("timeout_seconds must be positive")

        if not 0.0 <= config.similarity_threshold <= 1.0:
            errors.append("similarity_threshold must be between 0.0 and 1.0")

        return errors

    @staticmethod
    def validate_scaling_policy(config: ScalingPolicy) -> List[str]:
        """Validate scaling policy configuration."""
        errors = []

        if not config.metric_name:
            errors.append("metric_name cannot be empty")

        if config.scale_up_threshold <= config.scale_down_threshold:
            errors.append(
                "scale_up_threshold must be greater than scale_down_threshold"
            )

        if config.min_instances <= 0:
            errors.append("min_instances must be positive")

        if config.max_instances < config.min_instances:
            errors.append("max_instances must be >= min_instances")

        if config.cooldown_seconds < 0:
            errors.append("cooldown_seconds cannot be negative")

        return errors

    @staticmethod
    def validate_monitoring_config(config: MonitoringConfiguration) -> List[str]:
        """Validate monitoring configuration."""
        errors = []

        if config.collection_interval_seconds <= 0:
            errors.append("collection_interval_seconds must be positive")

        if config.retention_days <= 0:
            errors.append("retention_days must be positive")

        return errors


class ConfigurationFileHandler(FileSystemEventHandler):
    """Handles configuration file changes for hot reloading."""

    def __init__(self, config_manager):
        self.config_manager = config_manager
        self.last_reload = 0
        self.reload_debounce = 1.0  # seconds

    def on_modified(self, event):
        if event.is_directory:
            return

        # Debounce rapid file changes
        now = time.time()
        if now - self.last_reload < self.reload_debounce:
            return

        if event.src_path == str(self.config_manager.config_file):
            print(f"Configuration file changed: {event.src_path}")
            self.config_manager._reload_configuration()
            self.last_reload = now


class OptimizationConfigManager(LifecycleStateMixin):
    """
    Configuration management system for optimization parameters.

    Provides hot-reloadable configuration with validation and profile support.
    Implements Requirements 6.1, 6.2, 6.3, 6.4, 6.5.
    """

    def __init__(self, config_file: str = "config/optimization.yaml"):
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.config_file = Path(config_file)
        self.config_file.parent.mkdir(parents=True, exist_ok=True)

        # Configuration state
        self.config: OptimizationConfiguration = OptimizationConfiguration()
        self.config_lock = threading.RLock()

        # Change callbacks
        self.change_callbacks: List[Callable[[OptimizationConfiguration], None]] = []

        # File watcher for hot reloading
        self.observer: Optional[Observer] = None
        self.file_handler: Optional[ConfigurationFileHandler] = None

        # Load initial configuration
        self._load_configuration()

        # Start file watching (opt-out for unstable environments)
        if os.getenv("AAS_CONFIG_WATCH_ENABLED", "true").strip().lower() in {
            "1",
            "true",
            "yes",
            "on",
        }:
            self._start_file_watching()
        else:
            print("Config watch disabled (AAS_CONFIG_WATCH_ENABLED=0)")
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        payload = (
            StatusPayloadBuilder(service_name="OptimizationConfigManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(HealthStatus.HEALTHY)
            .with_metric("profile_name", self.config.profile_name)
            .with_metric("environment", self.config.environment)
            .with_metric("protocol_configs", len(self.config.communication_protocols))
            .with_metric("cache_configs", len(self.config.cache_configurations))
            .with_metric("callbacks_registered", len(self.change_callbacks))
            .build()
        )
        payload["type"] = "OptimizationConfigManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        checks = {
            "config_loaded": self.config is not None,
            "config_lock_ready": self.config_lock is not None,
            "callbacks_registry_accessible": isinstance(self.change_callbacks, list),
            "config_file_path_set": bool(str(self.config_file)),
        }
        is_healthy = all(checks.values())
        status = HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY
        return HealthCheckResult(
            status=status,
            is_healthy=is_healthy,
            message=f"OptimizationConfigManager profile={self.config.profile_name}",
            checks=checks,
        )

    def register_change_callback(
        self, callback: Callable[[OptimizationConfiguration], None]
    ):
        """Register a callback to be called when configuration changes."""
        self.change_callbacks.append(callback)

    def get_configuration(self) -> OptimizationConfiguration:
        """Get current configuration (thread-safe)."""
        with self.config_lock:
            return self.config

    def update_configuration(self, updates: Dict[str, Any]) -> List[str]:
        """
        Update configuration with validation.

        Returns list of validation errors, empty if successful.
        """
        with self.config_lock:
            # Create updated configuration
            config_dict = asdict(self.config)
            config_dict.update(updates)
            config_dict["last_updated"] = datetime.now(timezone.utc).isoformat()

            # Normalize nested configuration structures
            if "communication_protocols" in config_dict:
                config_dict["communication_protocols"] = [
                    CommunicationProtocol(**proto) if isinstance(proto, dict) else proto
                    for proto in config_dict["communication_protocols"]
                ]

            if "cache_configurations" in config_dict:
                config_dict["cache_configurations"] = [
                    CacheConfiguration(**cache) if isinstance(cache, dict) else cache
                    for cache in config_dict["cache_configurations"]
                ]

            if "batch_processing_config" in config_dict:
                batch_config = config_dict["batch_processing_config"]
                if isinstance(batch_config, dict):
                    config_dict["batch_processing_config"] = BatchProcessingConfig(
                        **batch_config
                    )

            if "scaling_policies" in config_dict:
                config_dict["scaling_policies"] = [
                    ScalingPolicy(**policy) if isinstance(policy, dict) else policy
                    for policy in config_dict["scaling_policies"]
                ]

            if "monitoring_config" in config_dict:
                monitor_config = config_dict["monitoring_config"]
                if isinstance(monitor_config, dict):
                    config_dict["monitoring_config"] = MonitoringConfiguration(
                        **monitor_config
                    )

            try:
                # Reconstruct configuration object
                new_config = OptimizationConfiguration(**config_dict)

                # Validate new configuration
                errors = self._validate_configuration(new_config)
                if errors:
                    return errors

                compat_errors = self._enforce_compatibility_window(
                    self.config, new_config
                )
                if compat_errors:
                    return compat_errors

                # Apply configuration
                old_config = self.config
                self.config = new_config

                # Save to file
                self._save_configuration()

                # Log configuration impact
                self._log_configuration_impact(old_config, new_config)

                # Notify callbacks
                for callback in self.change_callbacks:
                    try:
                        callback(new_config)
                    except Exception as e:
                        print(f"Error in configuration change callback: {e}")

                return []

            except Exception as e:
                return [f"Configuration update error: {str(e)}"]

    def load_profile(self, profile_name: str) -> List[str]:
        """Load a specific configuration profile."""
        profile_file = self.config_file.parent / f"optimization_{profile_name}.yaml"

        if not profile_file.exists():
            return [f"Profile file not found: {profile_file}"]

        try:
            with open(profile_file, "r") as f:
                profile_data = yaml.safe_load(f)

            # Validate and apply profile
            errors = self.update_configuration(profile_data)
            if not errors:
                print(f"Loaded configuration profile: {profile_name}")

            return errors

        except Exception as e:
            return [f"Error loading profile {profile_name}: {str(e)}"]

    def create_profile(
        self, profile_name: str, environment: str = "development"
    ) -> str:
        """Create a new configuration profile."""
        profile_file = self.config_file.parent / f"optimization_{profile_name}.yaml"

        # Create profile configuration
        profile_config = asdict(self.get_configuration())
        profile_config["profile_name"] = profile_name
        profile_config["environment"] = environment

        try:
            with open(profile_file, "w") as f:
                yaml.dump(profile_config, f, default_flow_style=False, indent=2)

            return f"Created profile: {profile_file}"

        except Exception as e:
            return f"Error creating profile: {str(e)}"

    def get_cache_config(self, cache_type: str) -> Optional[CacheConfiguration]:
        """Get cache configuration by type."""
        with self.config_lock:
            for cache_config in self.config.cache_configurations:
                # Handle both dict and object formats
                if isinstance(cache_config, dict):
                    if cache_config.get("cache_type") == cache_type:
                        return CacheConfiguration(**cache_config)
                else:
                    if cache_config.cache_type == cache_type:
                        return cache_config
        return None

    def get_protocol_config(
        self, protocol_type: str
    ) -> Optional[CommunicationProtocol]:
        """Get communication protocol configuration by type."""
        with self.config_lock:
            for protocol_config in self.config.communication_protocols:
                # Handle both dict and object formats
                if isinstance(protocol_config, dict):
                    if protocol_config.get("protocol_type") == protocol_type:
                        return CommunicationProtocol(**protocol_config)
                else:
                    if protocol_config.protocol_type == protocol_type:
                        return protocol_config
        return None

    def _load_configuration(self):
        """Load configuration from file."""
        if not self.config_file.exists():
            # Create default configuration
            self._create_default_configuration()
            return

        try:
            with open(self.config_file, "r") as f:
                if self.config_file.suffix.lower() == ".yaml":
                    config_data = yaml.safe_load(f)
                else:
                    config_data = json.load(f)

            if config_data is None:
                raise ValueError("Configuration file is empty")
            if not isinstance(config_data, dict):
                raise ValueError("Configuration payload must be an object")

            # Convert nested dictionaries to dataclass objects
            if "communication_protocols" in config_data:
                config_data["communication_protocols"] = [
                    CommunicationProtocol(**proto) if isinstance(proto, dict) else proto
                    for proto in config_data["communication_protocols"]
                ]

            if "cache_configurations" in config_data:
                config_data["cache_configurations"] = [
                    CacheConfiguration(**cache) if isinstance(cache, dict) else cache
                    for cache in config_data["cache_configurations"]
                ]

            if "batch_processing_config" in config_data:
                batch_config = config_data["batch_processing_config"]
                if isinstance(batch_config, dict):
                    config_data["batch_processing_config"] = BatchProcessingConfig(
                        **batch_config
                    )

            if "scaling_policies" in config_data:
                config_data["scaling_policies"] = [
                    ScalingPolicy(**policy) if isinstance(policy, dict) else policy
                    for policy in config_data["scaling_policies"]
                ]

            if "monitoring_config" in config_data:
                monitor_config = config_data["monitoring_config"]
                if isinstance(monitor_config, dict):
                    config_data["monitoring_config"] = MonitoringConfiguration(
                        **monitor_config
                    )

            # Reconstruct configuration object
            self.config = OptimizationConfiguration(**config_data)
            print(f"Loaded configuration from {self.config_file}")

        except Exception as e:
            print(f"Error loading configuration: {e}")
            # Keep current in-memory config on transient parse/read errors to avoid
            # flapping back to defaults during hot-reload races.
            if not self.config_file.exists():
                self._create_default_configuration()

    def _save_configuration(self):
        """Save current configuration to file."""
        try:
            config_data = asdict(self.config)

            temp_file = self.config_file.with_suffix(self.config_file.suffix + ".tmp")
            with open(temp_file, "w") as f:
                if self.config_file.suffix.lower() == ".yaml":
                    yaml.dump(config_data, f, default_flow_style=False, indent=2)
                else:
                    json.dump(config_data, f, indent=2)
            temp_file.replace(self.config_file)

        except Exception as e:
            print(f"Error saving configuration: {e}")

    def _create_default_configuration(self):
        """Create default optimization configuration."""
        self.config = OptimizationConfiguration(
            communication_protocols=[
                CommunicationProtocol(
                    protocol_type="grpc",
                    endpoint="localhost:50051",
                    serialization="protobuf",
                    compression=True,
                    encryption=True,
                    connection_pool_size=10,
                ),
                CommunicationProtocol(
                    protocol_type="http",
                    endpoint="http://localhost:8001",
                    serialization="json",
                    compression=True,
                    encryption=False,
                    connection_pool_size=20,
                ),
            ],
            cache_configurations=[
                CacheConfiguration(
                    cache_type="intelligence",
                    ttl_seconds=300,  # 5 minutes
                    max_size_mb=512,
                    eviction_policy="adaptive",
                    compression_enabled=True,
                    predictive_loading=True,
                ),
                CacheConfiguration(
                    cache_type="api_response",
                    ttl_seconds=60,
                    max_size_mb=256,
                    eviction_policy="lru",
                    compression_enabled=True,
                    predictive_loading=False,
                ),
            ],
            batch_processing_config=BatchProcessingConfig(
                max_batch_size=25,
                timeout_seconds=30,
                similarity_threshold=0.8,
                enabled=True,
            ),
            scaling_policies=[
                ScalingPolicy(
                    metric_name="cpu_usage",
                    scale_up_threshold=80.0,
                    scale_down_threshold=30.0,
                    min_instances=1,
                    max_instances=5,
                    cooldown_seconds=300,
                )
            ],
            monitoring_config=MonitoringConfiguration(
                collection_interval_seconds=5.0,
                retention_days=30,
                alert_thresholds={
                    "cpu_usage": 90.0,
                    "memory_usage": 85.0,
                    "error_rate": 5.0,
                },
                enabled_metrics=[
                    "cpu_usage",
                    "memory_usage",
                    "network_latency",
                    "throughput",
                ],
            ),
        )

        self._save_configuration()
        print(f"Created default configuration: {self.config_file}")

    def _validate_configuration(self, config: OptimizationConfiguration) -> List[str]:
        """Validate complete configuration."""
        errors = []

        # Validate cache configurations
        for cache_config in config.cache_configurations:
            errors.extend(ConfigurationValidator.validate_cache_config(cache_config))

        # Validate communication protocols
        for protocol_config in config.communication_protocols:
            errors.extend(
                ConfigurationValidator.validate_communication_protocol(protocol_config)
            )

        # Validate batch processing
        errors.extend(
            ConfigurationValidator.validate_batch_config(config.batch_processing_config)
        )

        # Validate scaling policies
        for scaling_policy in config.scaling_policies:
            errors.extend(
                ConfigurationValidator.validate_scaling_policy(scaling_policy)
            )

        # Validate monitoring configuration
        errors.extend(
            ConfigurationValidator.validate_monitoring_config(config.monitoring_config)
        )

        return errors

    def _enforce_compatibility_window(
        self,
        old_config: OptimizationConfiguration,
        new_config: OptimizationConfiguration,
    ) -> List[str]:
        """Ensure legacy protocols remain enabled for the compatibility window."""
        try:
            from core.optimization.compatibility_manager import (
                CompatibilityWindowManager,
            )
        except Exception:
            return []

        manager = CompatibilityWindowManager()
        errors: List[str] = []

        def _enabled(proto: CommunicationProtocol) -> bool:
            return bool(getattr(proto, "enabled", True))

        old_map = {p.protocol_type: p for p in old_config.communication_protocols}
        new_map = {p.protocol_type: p for p in new_config.communication_protocols}

        for proto, config in new_map.items():
            if _enabled(config) and not _enabled(old_map.get(proto, config)):
                manager.record_upgrade(proto)

        for proto, old in old_map.items():
            new = new_map.get(proto)
            if _enabled(old) and (new is None or not _enabled(new)):
                ok, grace_until = manager.can_disable(proto)
                if not ok:
                    errors.append(
                        f"Cannot disable protocol '{proto}' until {grace_until} (compatibility window)."
                    )

        return errors

    def _reload_configuration(self):
        """Reload configuration from file (hot reload)."""
        print("Hot reloading configuration...")
        old_config = self.config

        try:
            self._load_configuration()

            # Validate reloaded configuration
            errors = self._validate_configuration(self.config)
            if errors:
                print(f"Configuration validation errors: {errors}")
                self.config = old_config  # Rollback
                return

            compat_errors = self._enforce_compatibility_window(old_config, self.config)
            if compat_errors:
                print(f"Compatibility window errors: {compat_errors}")
                self.config = old_config
                return

            # Log configuration impact
            self._log_configuration_impact(old_config, self.config)

            # Notify callbacks
            for callback in self.change_callbacks:
                try:
                    callback(self.config)
                except Exception as e:
                    print(f"Error in configuration change callback: {e}")

            print("Configuration hot reloaded successfully")

        except Exception as e:
            print(f"Error during hot reload: {e}")
            self.config = old_config  # Rollback

    def _log_configuration_impact(
        self,
        old_config: OptimizationConfiguration,
        new_config: OptimizationConfiguration,
    ):
        """Log configuration changes and their impact."""
        changes = []

        # Check for significant changes
        if (
            old_config.monitoring_config.collection_interval_seconds
            != new_config.monitoring_config.collection_interval_seconds
        ):
            changes.append(
                f"Monitoring interval: {old_config.monitoring_config.collection_interval_seconds}s -> {new_config.monitoring_config.collection_interval_seconds}s"
            )

        if len(old_config.cache_configurations) != len(new_config.cache_configurations):
            changes.append(
                f"Cache configurations: {len(old_config.cache_configurations)} -> {len(new_config.cache_configurations)}"
            )

        if (
            old_config.batch_processing_config.max_batch_size
            != new_config.batch_processing_config.max_batch_size
        ):
            changes.append(
                f"Batch size: {old_config.batch_processing_config.max_batch_size} -> {new_config.batch_processing_config.max_batch_size}"
            )

        if changes:
            impact_log = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "profile": new_config.profile_name,
                "environment": new_config.environment,
                "changes": changes,
            }

            # Log to file for audit purposes (Requirement 6.5)
            log_file = self.config_file.parent / "configuration_impact.log"
            try:
                with open(log_file, "a") as f:
                    f.write(json.dumps(impact_log) + "\n")
            except Exception as e:
                print(f"Error logging configuration impact: {e}")

            print(f"Configuration impact: {changes}")

    def _start_file_watching(self):
        """Start watching configuration file for changes."""
        try:
            self.file_handler = ConfigurationFileHandler(self)
            self.observer = Observer()
            self.observer.schedule(
                self.file_handler, str(self.config_file.parent), recursive=False
            )
            self.observer.start()
            print(f"Started watching configuration file: {self.config_file}")

        except Exception as e:
            print(f"Error starting file watcher: {e}")

    def stop_file_watching(self):
        """Stop watching configuration file."""
        if self.observer:
            self.observer.stop()
            self.observer.join()
            print("Stopped configuration file watching")

    def get_current_config(self) -> Optional[OptimizationConfiguration]:
        """Get current configuration (alias for get_configuration)."""
        return self.get_configuration()

    def update_config(self, updates: Dict[str, Any]) -> bool:
        """Update configuration and return success status."""
        errors = self.update_configuration(updates)
        return len(errors) == 0

    @property
    def last_reload_time(self) -> Optional[datetime]:
        """Get the last reload time."""
        if hasattr(self, "_last_reload_time"):
            return self._last_reload_time
        return None

    @property
    def hot_reload_enabled(self) -> bool:
        """Check if hot reload is enabled."""
        return self.observer is not None and self.observer.is_alive()


# Global configuration manager instance (lazy to avoid import-time side effects)
_config_manager_instance: Optional[OptimizationConfigManager] = None


def get_config_manager() -> OptimizationConfigManager:
    global _config_manager_instance
    if _config_manager_instance is None:
        _config_manager_instance = OptimizationConfigManager()
    return _config_manager_instance


class _ConfigManagerProxy:
    def __getattr__(self, name: str) -> Any:
        return getattr(get_config_manager(), name)

    def __repr__(self) -> str:
        return repr(get_config_manager())


config_manager = _ConfigManagerProxy()
