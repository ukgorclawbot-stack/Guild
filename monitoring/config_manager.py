"""
Centralized Observability Configuration Manager - Phase 3.5.1

This module provides unified configuration management for all observability
components (Prometheus, Grafana, Alertmanager, SLOs, etc.).

Features:
- Single source of truth for observability configuration
- Environment variable overrides
- Validation and schema checking
- Hot-reload support
- Configuration versioning
"""

import os
import json
from pathlib import Path
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
import threading
from enum import Enum

# Use PyYAML if available, otherwise use JSON fallback
try:
    import ruamel.yaml as yaml
except ImportError:
    try:
        from ruamel import yaml
    except ImportError:
        yaml = None


class ConfigSource(Enum):
    """Configuration source tracking."""
    FILE = "file"
    ENVIRONMENT = "environment"
    DEFAULT = "default"


@dataclass
class PrometheusConfig:
    """Prometheus server configuration."""
    port: int = 9090
    external_url: str = "http://localhost:9090"
    retention_time: str = "100d"
    retention_size: str = "50GB"
    scrape_interval: str = "15s"
    scrape_timeout: str = "10s"
    evaluation_interval: str = "15s"
    
    # HA configuration
    replicas: int = 1
    quorum: int = 1
    
    def __post_init__(self):
        """Apply environment overrides."""
        self.port = int(os.getenv("PROMETHEUS_PORT", self.port))
        self.retention_time = os.getenv("PROMETHEUS_RETENTION_TIME", self.retention_time)


@dataclass
class AlertmanagerConfig:
    """Alertmanager configuration."""
    port: int = 9093
    external_url: str = "http://localhost:9093"
    group_wait: str = "30s"
    group_interval: str = "5m"
    repeat_interval: str = "4h"
    
    def __post_init__(self):
        """Apply environment overrides."""
        self.port = int(os.getenv("ALERTMANAGER_PORT", self.port))


@dataclass
class GrafanaConfig:
    """Grafana configuration."""
    port: int = 3000
    root_url: str = "http://localhost:3000"
    admin_user: str = "admin"
    admin_password_env: str = "GRAFANA_ADMIN_PASSWORD"
    
    def __post_init__(self):
        """Apply environment overrides."""
        self.port = int(os.getenv("GRAFANA_PORT", self.port))
        self.admin_user = os.getenv("GRAFANA_ADMIN_USER", self.admin_user)


@dataclass
class SLOConfig:
    """SLO target configuration."""
    # Availability
    availability_target: float = 0.999
    availability_window: str = "30d"
    
    # Latency
    latency_target: float = 0.95
    latency_p95_ms: int = 250
    latency_window: str = "30d"
    
    # Durability
    durability_target: float = 0.9999
    durability_window: str = "90d"
    
    # Cluster
    cluster_node_availability: float = 0.95
    cluster_replication_lag_ms: int = 1000
    
    # Burn rates
    fast_burn_window: str = "5m"
    fast_burn_threshold: float = 5.0
    slow_burn_window: str = "1h"
    slow_burn_threshold: float = 2.0
    
    def __post_init__(self):
        """Apply environment overrides."""
        self.availability_target = float(os.getenv("SLO_AVAILABILITY_TARGET", self.availability_target))
        self.latency_target = float(os.getenv("SLO_LATENCY_TARGET", self.latency_target))
        self.latency_p95_ms = int(os.getenv("SLO_LATENCY_P95_MS", self.latency_p95_ms))
        self.durability_target = float(os.getenv("SLO_DURABILITY_TARGET", self.durability_target))


@dataclass
class HAConfig:
    """High Availability configuration."""
    prometheus_replicas: int = 2
    prometheus_quorum: int = 1
    alertmanager_cluster: bool = False
    grafana_ha: bool = False
    
    def __post_init__(self):
        """Apply environment overrides."""
        self.prometheus_replicas = int(os.getenv("PROMETHEUS_REPLICAS", self.prometheus_replicas))


@dataclass
class SecurityConfig:
    """Security configuration."""
    tls_enabled: bool = False
    auth_enabled: bool = False
    allow_external: bool = False
    
    def __post_init__(self):
        """Apply environment overrides."""
        self.tls_enabled = os.getenv("OBSERVABILITY_TLS_ENABLED", "false").lower() == "true"
        self.auth_enabled = os.getenv("OBSERVABILITY_AUTH_ENABLED", "false").lower() == "true"


@dataclass
class ObservabilityConfig:
    """Complete observability configuration."""
    prometheus: PrometheusConfig = field(default_factory=PrometheusConfig)
    alertmanager: AlertmanagerConfig = field(default_factory=AlertmanagerConfig)
    grafana: GrafanaConfig = field(default_factory=GrafanaConfig)
    slos: SLOConfig = field(default_factory=SLOConfig)
    high_availability: HAConfig = field(default_factory=HAConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)
    
    # Metadata
    config_version: str = "1.0.0"
    phase: str = "3.5.1"
    last_updated: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ObservabilityConfigManager:
    """
    Centralized configuration manager for observability components.
    
    Features:
    - Load from YAML file
    - Environment variable overrides
    - Validation
    - Hot-reload support
    """
    
    def __init__(self, config_file: str = "config/observability.yaml"):
        """Initialize configuration manager."""
        self.config_file = Path(config_file)
        self.config: Optional[ObservabilityConfig] = None
        self.config_lock = threading.RLock()
        self.load_config()
        
    def load_config(self) -> ObservabilityConfig:
        """Load configuration from file with environment overrides."""
        with self.config_lock:
            if self.config_file.exists():
                try:
                    with open(self.config_file, 'r') as f:
                        content = f.read()
                        if yaml is not None:
                            raw_config = yaml.safe_load(content)
                        else:
                            # YAML not available, try JSON fallback
                            try:
                                raw_config = json.loads(content)
                            except json.JSONDecodeError:
                                # If not JSON, parse simple YAML subset manually
                                print("⚠️  YAML library not available, using JSON fallback")
                                raw_config = self._parse_simple_yaml(content)
                    
                    # Extract component configs
                    prometheus_data = raw_config.get('prometheus', {})
                    alertmanager_data = raw_config.get('alertmanager', {})
                    grafana_data = raw_config.get('grafana', {})
                    slo_data = raw_config.get('slos', {})
                    ha_data = raw_config.get('high_availability', {})
                    security_data = raw_config.get('security', {})
                    
                    # Build configuration with proper nesting
                    self.config = ObservabilityConfig(
                        prometheus=self._build_prometheus_config(prometheus_data),
                        alertmanager=self._build_alertmanager_config(alertmanager_data),
                        grafana=self._build_grafana_config(grafana_data),
                        slos=self._build_slo_config(slo_data),
                        high_availability=self._build_ha_config(ha_data),
                        security=self._build_security_config(security_data),
                        config_version=raw_config.get('metadata', {}).get('config_version', '1.0.0'),
                        phase=raw_config.get('metadata', {}).get('phase', '3.5.1'),
                    )
                    
                    print(f"✅ Loaded observability config from {self.config_file}")
                    
                except Exception as e:
                    print(f"⚠️  Error loading config file: {e}")
                    print("Using default configuration...")
                    self.config = ObservabilityConfig()
            else:
                print(f"⚠️  Config file not found: {self.config_file}")
                print("Using default configuration...")
                self.config = ObservabilityConfig()
                
            return self.config
    
    def _build_prometheus_config(self, data: Dict[str, Any]) -> PrometheusConfig:
        """Build Prometheus configuration from nested data."""
        server = data.get('server', {})
        storage = data.get('storage', {})
        scrape = data.get('scrape', {})
        
        return PrometheusConfig(
            port=server.get('port', 9090),
            external_url=server.get('external_url', 'http://localhost:9090'),
            retention_time=storage.get('retention_time', '100d'),
            retention_size=storage.get('retention_size', '50GB'),
            scrape_interval=scrape.get('global_interval', '15s'),
            scrape_timeout=scrape.get('global_timeout', '10s'),
            evaluation_interval=scrape.get('evaluation_interval', '15s'),
        )
    
    def _build_alertmanager_config(self, data: Dict[str, Any]) -> AlertmanagerConfig:
        """Build Alertmanager configuration from nested data."""
        server = data.get('server', {})
        routing = data.get('routing', {})
        
        return AlertmanagerConfig(
            port=server.get('port', 9093),
            external_url=server.get('external_url', 'http://localhost:9093'),
            group_wait=routing.get('group_wait', '30s'),
            group_interval=routing.get('group_interval', '5m'),
            repeat_interval=routing.get('repeat_interval', '4h'),
        )
    
    def _build_grafana_config(self, data: Dict[str, Any]) -> GrafanaConfig:
        """Build Grafana configuration from nested data."""
        server = data.get('server', {})
        security = data.get('security', {})
        
        return GrafanaConfig(
            port=server.get('port', 3000),
            root_url=server.get('root_url', 'http://localhost:3000'),
            admin_user=security.get('admin_user', 'admin'),
            admin_password_env=security.get('admin_password_env', 'GRAFANA_ADMIN_PASSWORD'),
        )
    
    def _build_slo_config(self, data: Dict[str, Any]) -> SLOConfig:
        """Build SLO configuration from nested data."""
        availability = data.get('availability', {})
        latency = data.get('latency', {})
        durability = data.get('durability', {})
        cluster = data.get('cluster', {})
        burn_rates = data.get('burn_rates', {})
        
        return SLOConfig(
            availability_target=availability.get('target', 0.999),
            availability_window=availability.get('measurement_window', '30d'),
            latency_target=latency.get('target', 0.95),
            latency_p95_ms=latency.get('p95_threshold_ms', 250),
            latency_window=latency.get('measurement_window', '30d'),
            durability_target=durability.get('target', 0.9999),
            durability_window=durability.get('measurement_window', '90d'),
            cluster_node_availability=cluster.get('node_availability', 0.95),
            cluster_replication_lag_ms=cluster.get('replication_lag_ms', 1000),
            fast_burn_window=burn_rates.get('fast_window', '5m'),
            fast_burn_threshold=burn_rates.get('fast_threshold', 5.0),
            slow_burn_window=burn_rates.get('slow_window', '1h'),
            slow_burn_threshold=burn_rates.get('slow_threshold', 2.0),
        )
    
    def _build_ha_config(self, data: Dict[str, Any]) -> HAConfig:
        """Build HA configuration from nested data."""
        prometheus = data.get('prometheus', {})
        alertmanager = data.get('alertmanager', {})
        grafana = data.get('grafana', {})
        
        return HAConfig(
            prometheus_replicas=prometheus.get('replicas', 2),
            prometheus_quorum=prometheus.get('quorum', 1),
            alertmanager_cluster=alertmanager.get('cluster', {}).get('enabled', False),
            grafana_ha=grafana.get('database', {}).get('type') != 'sqlite3',
        )
    
    def _build_security_config(self, data: Dict[str, Any]) -> SecurityConfig:
        """Build security configuration from nested data."""
        tls = data.get('tls', {})
        auth = data.get('auth', {})
        network = data.get('network', {})
        
        return SecurityConfig(
            tls_enabled=tls.get('enabled', False),
            auth_enabled=auth.get('enabled', False),
            allow_external=network.get('allow_external_access', False),
        )
    
    def get_config(self) -> ObservabilityConfig:
        """Get current configuration."""
        with self.config_lock:
            if self.config is None:
                self.load_config()
            return self.config
    
    def reload_config(self) -> ObservabilityConfig:
        """Reload configuration from file."""
        return self.load_config()
    
    def validate_config(self) -> List[str]:
        """Validate configuration and return list of errors."""
        errors = []
        config = self.get_config()
        
        # Validate Prometheus
        if config.prometheus.port < 1024 or config.prometheus.port > 65535:
            errors.append(f"Invalid Prometheus port: {config.prometheus.port}")
        
        # Validate SLO targets
        if not (0.0 <= config.slos.availability_target <= 1.0):
            errors.append(f"Invalid availability target: {config.slos.availability_target}")
        
        if not (0.0 <= config.slos.latency_target <= 1.0):
            errors.append(f"Invalid latency target: {config.slos.latency_target}")
        
        if config.slos.latency_p95_ms <= 0:
            errors.append(f"Invalid P95 latency: {config.slos.latency_p95_ms}")
        
        # Validate HA configuration
        if config.high_availability.prometheus_replicas < 1:
            errors.append(f"Invalid Prometheus replicas: {config.high_availability.prometheus_replicas}")
        
        if config.high_availability.prometheus_quorum > config.high_availability.prometheus_replicas:
            errors.append("Quorum cannot exceed number of replicas")
        
        return errors
    
    def get_prometheus_url(self) -> str:
        """Get Prometheus URL."""
        return self.get_config().prometheus.external_url
    
    def get_grafana_url(self) -> str:
        """Get Grafana URL."""
        return self.get_config().grafana.root_url
    
    def get_slo_targets(self) -> Dict[str, float]:
        """Get all SLO targets as a dictionary."""
        slos = self.get_config().slos
        return {
            'availability': slos.availability_target,
            'latency': slos.latency_target,
            'durability': slos.durability_target,
            'cluster_nodes': slos.cluster_node_availability,
        }
    
    def export_config(self, output_file: Optional[str] = None) -> str:
        """Export current configuration to YAML."""
        config_dict = asdict(self.get_config())
        yaml_content = yaml.dump(config_dict, default_flow_style=False, sort_keys=False)
        
        if output_file:
            with open(output_file, 'w') as f:
                f.write(yaml_content)
            print(f"✅ Exported config to {output_file}")
        
        return yaml_content


# Global configuration manager instance
_config_manager: Optional[ObservabilityConfigManager] = None


def get_config_manager() -> ObservabilityConfigManager:
    """Get the global configuration manager instance."""
    global _config_manager
    if _config_manager is None:
        _config_manager = ObservabilityConfigManager()
    return _config_manager


def get_config() -> ObservabilityConfig:
    """Get the current observability configuration."""
    return get_config_manager().get_config()


if __name__ == "__main__":
    # Test configuration loading
    print("=" * 80)
    print("Observability Configuration Manager - Test")
    print("=" * 80)
    
    manager = ObservabilityConfigManager()
    config = manager.get_config()
    
    print("\n📊 Configuration Loaded:")
    print(f"  Prometheus: {config.prometheus.external_url}")
    print(f"  Grafana: {config.grafana.root_url}")
    print(f"  SLO Availability: {config.slos.availability_target * 100}%")
    print(f"  SLO Latency P95: {config.slos.latency_p95_ms}ms")
    print(f"  HA Replicas: {config.high_availability.prometheus_replicas}")
    
    print("\n✅ Validating configuration...")
    errors = manager.validate_config()
    if errors:
        print(f"❌ Validation errors found:")
        for error in errors:
            print(f"  - {error}")
    else:
        print("✅ Configuration valid!")
    
    print("\n📋 SLO Targets:")
    for name, target in manager.get_slo_targets().items():
        print(f"  {name}: {target * 100}%")
