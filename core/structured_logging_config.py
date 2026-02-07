"""
Configuration for Structured Logging System

This module provides configuration management for the structured logging
system, allowing flexible setup across different environments.
"""

import os
from pathlib import Path
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field


@dataclass
class StructuredLoggingConfig:
    """Configuration for structured logging system"""

    # Log file settings
    log_file: Optional[str] = None
    log_directory: str = "logs"
    log_file_prefix: str = "aas_structured"

    # Rotation and retention
    rotation: str = "10 MB"
    retention: str = "7 days"
    compression: str = "gz"

    # Output format
    json_format: bool = True
    enable_console: bool = True
    console_format: str = (
        "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {extra[agent_id]:<15} | {extra[workflow_id]:<20} | {message}"
    )

    # Log levels
    log_level: str = "INFO"
    file_log_level: str = "DEBUG"
    console_log_level: str = "INFO"

    # Performance monitoring
    enable_performance_tracking: bool = True
    performance_metrics_interval: int = 60  # seconds

    # Agent and workflow tracking
    enable_agent_tracking: bool = True
    enable_workflow_tracking: bool = True
    enable_communication_logging: bool = True

    # Error handling
    enable_error_correlation: bool = True
    max_error_stack_depth: int = 10

    # Integration settings
    enable_guild_integration: bool = True
    enable_guild_auto_logging: bool = True

    # Filtering and sampling
    enable_sampling: bool = False
    sampling_rate: float = 0.1  # 10% sampling
    filter_patterns: List[str] = field(default_factory=list)

    # Security and privacy
    sanitize_sensitive_data: bool = True
    sensitive_patterns: List[str] = field(
        default_factory=lambda: ["password", "token", "key", "secret", "credential"]
    )

    # Additional fields to include in all logs
    global_fields: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        """Post-initialization setup"""
        # Set default log file if not specified
        if not self.log_file:
            log_dir = Path(self.log_directory)
            log_dir.mkdir(parents=True, exist_ok=True)
            self.log_file = str(log_dir / f"{self.log_file_prefix}.log")

        # Add environment-specific global fields
        self.global_fields.setdefault(
            "environment", os.getenv("AAS_ENVIRONMENT", "development")
        )
        self.global_fields.setdefault("hostname", os.getenv("HOSTNAME", "localhost"))
        self.global_fields.setdefault("process_id", os.getpid())


def load_config_from_file(config_file: str) -> StructuredLoggingConfig:
    """Load configuration from a file"""
    import json
    import yaml

    config_path = Path(config_file)

    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_file}")

    # Read file based on extension
    with open(config_path, "r") as f:
        if config_path.suffix.lower() in [".yaml", ".yml"]:
            config_data = yaml.safe_load(f)
        elif config_path.suffix.lower() == ".json":
            config_data = json.load(f)
        else:
            raise ValueError(f"Unsupported config file format: {config_path.suffix}")

    return StructuredLoggingConfig(**config_data)


def load_config_from_env() -> StructuredLoggingConfig:
    """Load configuration from environment variables"""
    config = StructuredLoggingConfig()

    # Override with environment variables
    if os.getenv("AAS_LOG_FILE"):
        config.log_file = os.getenv("AAS_LOG_FILE")

    if os.getenv("AAS_LOG_LEVEL"):
        config.log_level = os.getenv("AAS_LOG_LEVEL")

    if os.getenv("AAS_LOG_JSON"):
        config.json_format = os.getenv("AAS_LOG_JSON").lower() == "true"

    if os.getenv("AAS_LOG_CONSOLE"):
        config.enable_console = os.getenv("AAS_LOG_CONSOLE").lower() == "true"

    if os.getenv("AAS_LOG_ROTATION"):
        config.rotation = os.getenv("AAS_LOG_ROTATION")

    if os.getenv("AAS_LOG_RETENTION"):
        config.retention = os.getenv("AAS_LOG_RETENTION")

    if os.getenv("AAS_LOG_PERFORMANCE"):
        config.enable_performance_tracking = (
            os.getenv("AAS_LOG_PERFORMANCE").lower() == "true"
        )

    if os.getenv("AAS_LOG_GUILD_INTEGRATION"):
        config.enable_guild_integration = (
            os.getenv("AAS_LOG_GUILD_INTEGRATION").lower() == "true"
        )

    return config


def get_default_config() -> StructuredLoggingConfig:
    """Get default configuration for the current environment"""
    # Try to load from environment first
    env_config = load_config_from_env()

    # Check for config file in common locations
    config_files = [
        "config/logging.yaml",
        "config/logging.yml",
        "config/logging.json",
        ".aas_logging.yaml",
        ".aas_logging.json",
    ]

    for config_file in config_files:
        if os.path.exists(config_file):
            try:
                file_config = load_config_from_file(config_file)
                # Merge configurations (environment takes precedence)
                return file_config
            except Exception:
                continue

    return env_config


# Preset configurations for different environments
def get_development_config() -> StructuredLoggingConfig:
    """Configuration for development environment"""
    return StructuredLoggingConfig(
        log_level="DEBUG",
        enable_console=True,
        json_format=True,
        rotation="5 MB",
        retention="3 days",
        enable_performance_tracking=True,
        enable_agent_tracking=True,
        enable_workflow_tracking=True,
        enable_communication_logging=True,
        global_fields={"environment": "development", "debug_mode": True},
    )


def get_production_config() -> StructuredLoggingConfig:
    """Configuration for production environment"""
    return StructuredLoggingConfig(
        log_level="INFO",
        enable_console=False,
        json_format=True,
        rotation="100 MB",
        retention="30 days",
        enable_performance_tracking=True,
        enable_agent_tracking=True,
        enable_workflow_tracking=True,
        enable_communication_logging=False,  # Reduce noise in production
        sanitize_sensitive_data=True,
        global_fields={"environment": "production", "debug_mode": False},
    )


def get_testing_config() -> StructuredLoggingConfig:
    """Configuration for testing environment"""
    return StructuredLoggingConfig(
        log_file="logs/test_structured.log",
        log_level="DEBUG",
        enable_console=True,
        json_format=False,  # More readable for tests
        rotation="1 MB",
        retention="1 day",
        enable_performance_tracking=False,  # Reduce overhead in tests
        enable_agent_tracking=True,
        enable_workflow_tracking=True,
        enable_communication_logging=True,
        global_fields={"environment": "testing", "test_mode": True},
    )


def get_config_for_environment(environment: str) -> StructuredLoggingConfig:
    """Get configuration for a specific environment"""
    environment = environment.lower()

    if environment == "development" or environment == "dev":
        return get_development_config()
    elif environment == "production" or environment == "prod":
        return get_production_config()
    elif environment == "testing" or environment == "test":
        return get_testing_config()
    else:
        return get_default_config()


if __name__ == "__main__":
    # Demo configuration loading
    print("=== Structured Logging Configuration Demo ===\n")

    # Default configuration
    default_config = get_default_config()
    print("Default Configuration:")
    print(f"  Log file: {default_config.log_file}")
    print(f"  Log level: {default_config.log_level}")
    print(f"  JSON format: {default_config.json_format}")
    print(f"  Console output: {default_config.enable_console}")
    print(f"  Rotation: {default_config.rotation}")
    print(f"  Retention: {default_config.retention}")
    print()

    # Development configuration
    dev_config = get_development_config()
    print("Development Configuration:")
    print(f"  Log level: {dev_config.log_level}")
    print(f"  Console output: {dev_config.enable_console}")
    print(f"  Performance tracking: {dev_config.enable_performance_tracking}")
    print()

    # Production configuration
    prod_config = get_production_config()
    print("Production Configuration:")
    print(f"  Log level: {prod_config.log_level}")
    print(f"  Console output: {prod_config.enable_console}")
    print(f"  Communication logging: {prod_config.enable_communication_logging}")
    print(f"  Sensitive data sanitization: {prod_config.sanitize_sensitive_data}")
    print()

    # Environment-specific configuration
    os.environ["AAS_ENVIRONMENT"] = "production"
    os.environ["AAS_LOG_LEVEL"] = "DEBUG"
    os.environ["AAS_LOG_CONSOLE"] = "true"

    env_config = load_config_from_env()
    print("Environment-based Configuration:")
    print(f"  Environment: {env_config.global_fields.get('environment')}")
    print(f"  Log level: {env_config.log_level}")
    print(f"  Console output: {env_config.enable_console}")
    print(f"  Log file: {env_config.log_file}")

    print("\nConfiguration demo complete!")
