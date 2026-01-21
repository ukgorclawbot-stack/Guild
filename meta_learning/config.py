"""Configuration management for the meta-learning system."""

import os
import yaml
from typing import Dict, Any, Optional
from dataclasses import dataclass, asdict, field
from pathlib import Path


@dataclass
class MetaLearningConfig:
    """Main configuration for the meta-learning system."""
    
    # System settings
    max_recursive_depth: int = 5
    resource_limit_cpu_percent: float = 80.0
    resource_limit_memory_mb: int = 8192
    safety_check_interval: int = 10
    
    # Strategy settings
    max_strategies_in_repository: int = 1000
    strategy_synthesis_threshold: float = 0.7
    performance_improvement_threshold: float = 0.05
    
    # Logging settings
    log_level: str = "INFO"
    log_file: Optional[str] = "meta_learning.log"
    enable_performance_logging: bool = True
    
    # AAS Integration settings
    aas_plugin_timeout: int = 30
    aas_compatibility_check: bool = True
    
    # Testing settings
    property_test_iterations: int = 100
    enable_safety_tests: bool = True

    # Capability discovery settings
    capability_discovery: Dict[str, Any] = field(
        default_factory=lambda: {
            "behavior_monitor": {
                "statistical_threshold": 2.0,
                "confidence_threshold": 0.7,
                "monitoring_window_size": 10,
            },
            "transfer_engine": {
                "similarity_threshold": 0.6,
                "adaptation_confidence": 0.8,
                "max_adaptation_attempts": 3,
            },
            "discovery_engine": {
                "validation_threshold": 0.75,
                "catalog_search_limit": 50,
                "recommendation_count": 5,
            },
        }
    )

    # Plugin system settings
    plugins: Dict[str, Any] = field(default_factory=dict)


class ConfigManager:
    """Manages configuration loading and validation."""
    
    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path or "config.yaml"
        self._config = None
    
    def load_config(self) -> MetaLearningConfig:
        """Load configuration from file or use defaults."""
        if os.path.exists(self.config_path):
            with open(self.config_path, 'r') as f:
                config_dict = yaml.safe_load(f)
            self._config = MetaLearningConfig(**config_dict)
        else:
            self._config = MetaLearningConfig()
            self.save_config()  # Save default config
        
        return self._config
    
    def save_config(self) -> None:
        """Save current configuration to file."""
        if self._config is None:
            self._config = MetaLearningConfig()
        
        config_dict = asdict(self._config)
        with open(self.config_path, 'w') as f:
            yaml.dump(config_dict, f, default_flow_style=False)
    
    def get_config(self) -> MetaLearningConfig:
        """Get current configuration."""
        if self._config is None:
            return self.load_config()
        return self._config
    
    def update_config(self, updates: Dict[str, Any]) -> None:
        """Update configuration with new values."""
        if self._config is None:
            self.load_config()
        
        for key, value in updates.items():
            if hasattr(self._config, key):
                setattr(self._config, key, value)
        
        self.save_config()


# Global config manager instance
config_manager = ConfigManager()


def get_config() -> MetaLearningConfig:
    """Get the global configuration."""
    return config_manager.get_config()
