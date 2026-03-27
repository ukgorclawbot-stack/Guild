"""
Configuration management for the Unified Automation Framework.

Uses Pydantic for schema enforcement and `pyyaml` for loading.
"""

import os
import yaml
from typing import Dict, Any, Optional, List
from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path
from loguru import logger


class CapabilityDiscoveryConfig(BaseSettings):
    statistical_threshold: float = 2.0
    confidence_threshold: float = 0.7
    monitoring_window_size: int = 10


class TransferEngineConfig(BaseSettings):
    similarity_threshold: float = 0.6
    adaptation_confidence: float = 0.8
    max_adaptation_attempts: int = 3


class DiscoveryEngineConfig(BaseSettings):
    validation_threshold: float = 0.75
    catalog_search_limit: int = 50
    recommendation_count: int = 5


class CapabilityDiscoveryGroup(BaseSettings):
    behavior_monitor: CapabilityDiscoveryConfig = Field(default_factory=CapabilityDiscoveryConfig)
    transfer_engine: TransferEngineConfig = Field(default_factory=TransferEngineConfig)
    discovery_engine: DiscoveryEngineConfig = Field(default_factory=DiscoveryEngineConfig)


class PluginGlobalConfig(BaseSettings):
    auto_discover: bool = True
    auto_start: bool = True
    timeout_seconds: int = 30


class ZyteRepoDiscoveryPluginConfig(BaseSettings):
    enabled: bool = True
    timeout: int = 30
    retries: int = 3
    cache_ttl_days: int = 30
    scheduled_discovery: Dict[str, Any] = Field(
        default_factory=lambda: {
            "enabled": False,
            "frequency": "weekly",
            "criteria": {
                "language": "python",
                "topics": ["automation", "orchestration"],
                "min_stars": 50,
            },
        }
    )


class AIAssistantPluginConfig(BaseSettings):
    enabled: bool = True
    model: str = "gpt-4"
    max_tokens: int = 4096


class ImitationLearningPluginConfig(BaseSettings):
    enabled: bool = True
    recording_interval_ms: int = 100
    auto_train: bool = False


class HomeServerPluginConfig(BaseSettings):
    enabled: bool = False
    host: str = "localhost"
    port: int = 8123


class HomeAssistantIntegrationPluginConfig(BaseSettings):
    enabled: bool = False
    ha_url: str = "http://localhost:8123"
    ha_token: str = ""
    sync_interval: int = 30
    entity_filter: str = ""


class SkyvernAutomationPluginConfig(BaseSettings):
    enabled: bool = False
    skyvern_url: str = "http://localhost:8000"
    skyvern_api_key: str = ""
    model: str = "gpt-4v"
    timeout: int = 60


class AirflowOrchestrationPluginConfig(BaseSettings):
    enabled: bool = False
    airflow_url: str = "http://localhost:8080"
    airflow_user: str = "airflow"
    airflow_password: str = "airflow"
    dags_folder: str = "./dags"


class PluginGroup(BaseSettings):
    global_settings: PluginGlobalConfig = Field(default_factory=PluginGlobalConfig, alias="plugins") # Alias for top-level 'plugins' key
    zyte_repo_discovery: ZyteRepoDiscoveryPluginConfig = Field(default_factory=ZyteRepoDiscoveryPluginConfig)
    ai_assistant: AIAssistantPluginConfig = Field(default_factory=AIAssistantPluginConfig)
    imitation_learning: ImitationLearningPluginConfig = Field(default_factory=ImitationLearningPluginConfig)
    home_server: HomeServerPluginConfig = Field(default_factory=HomeServerPluginConfig)
    home_assistant_integration: HomeAssistantIntegrationPluginConfig = Field(default_factory=HomeAssistantIntegrationPluginConfig)
    skyvern_automation: SkyvernAutomationPluginConfig = Field(default_factory=SkyvernAutomationPluginConfig)
    airflow_orchestration: AirflowOrchestrationPluginConfig = Field(default_factory=AirflowOrchestrationPluginConfig)


class AASConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix='AAS_', env_file='.env', extra='allow')

    # System settings
    max_recursive_depth: int = 5
    resource_limit_cpu_percent: float = 80.0
    resource_limit_memory_mb: int = 8192
    safety_check_interval: int = 10
    enable_performance_logging: bool = True
    enable_safety_tests: bool = True
    log_level: str = "INFO"
    log_file: Optional[str] = "aas_hub.log"
    aas_plugin_timeout: int = 30
    aas_compatibility_check: bool = True
    daily_budget_usd: float = 10.0
    ipc_port: int = 8899
    artifact_dir: str = "artifacts/handoff"

    # Strategy settings
    max_strategies_in_repository: int = 1000
    strategy_synthesis_threshold: float = 0.7
    performance_improvement_threshold: float = 0.05

    # Nested configurations
    capability_discovery: CapabilityDiscoveryGroup = Field(default_factory=CapabilityDiscoveryGroup)
    plugins: PluginGroup = Field(default_factory=PluginGroup)


# Global config instance
_config: Optional[AASConfig] = None

def load_config(config_path: Path = Path("config.yaml")) -> AASConfig:
    """Load configuration from file, environment, and .env, with Pydantic validation."""
    global _config
    
    file_config = {}
    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                file_config = yaml.safe_load(f) or {}
            logger.info(f"Loaded configuration from {config_path}")
        except Exception as e:
            logger.error(f"Failed to load config.yaml: {e}. Falling back to defaults/env vars.")

    try:
        _config = AASConfig.model_validate(file_config) # Use model_validate for dicts
        logger.info("Configuration validated by Pydantic.")
    except ValidationError as e:
        logger.critical(f"FATAL: Invalid configuration. Pydantic validation failed: {e}")
        raise RuntimeError(f"Invalid configuration: {e}") from e
    except Exception as e:
        logger.critical(f"FATAL: Unexpected error during config validation: {e}")
        raise RuntimeError(f"Unexpected config error: {e}") from e

    return _config

def get_config() -> AASConfig:
    """Get the globally loaded configuration."""
    if _config is None:
        return load_config()
    return _config
