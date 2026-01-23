"""Configuration Hot-Reload Module - Dynamically reload configuration.

Monitors configuration files and applies changes without restart.
Part of AAS-251 infrastructure enhancement.
"""

import json
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional, Callable, List, Any
from loguru import logger


@dataclass
class ConfigChange:
    """Represents a configuration change."""
    key: str
    old_value: Any
    new_value: Any
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class ReloadResult:
    """Result of configuration reload."""
    success: bool
    timestamp: datetime = field(default_factory=datetime.now)
    changes: List[ConfigChange] = field(default_factory=list)
    error: Optional[str] = None
    duration_ms: float = 0.0


class ConfigurationHotReload:
    """Manages dynamic configuration reloading."""

    def __init__(self, config_file: Optional[str] = None):
        """Initialize hot reload manager.
        
        Args:
            config_file: Path to configuration file
        """
        self.config_file = Path(config_file) if config_file else None
        self._config: Dict = {}
        self._last_reload: Optional[datetime] = None
        self._reload_history: List[ReloadResult] = []
        self._watchers: Dict[str, Callable] = {}
        self._file_mtime: Optional[float] = None
        self._enabled = True

    def load_config(self, config_file: Optional[str] = None) -> bool:
        """Load configuration from file.
        
        Args:
            config_file: Path to configuration file
            
        Returns:
            Success status
        """
        try:
            if config_file:
                self.config_file = Path(config_file)
            
            if not self.config_file or not self.config_file.exists():
                logger.error(f"Configuration file not found: {self.config_file}")
                return False
            
            with open(self.config_file, 'r') as f:
                if self.config_file.suffix == '.json':
                    self._config = json.load(f)
                else:
                    # Simple key=value format
                    self._config = {}
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith('#'):
                            key, value = line.split('=', 1)
                            self._config[key.strip()] = value.strip()
            
            self._file_mtime = self.config_file.stat().st_mtime
            logger.info(f"Loaded configuration: {self.config_file}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to load configuration: {e}")
            return False

    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value.
        
        Args:
            key: Configuration key
            default: Default value
            
        Returns:
            Configuration value
        """
        return self._config.get(key, default)

    def set(self, key: str, value: Any) -> None:
        """Set configuration value.
        
        Args:
            key: Configuration key
            value: Configuration value
        """
        self._config[key] = value

    def reload_if_modified(self) -> Optional[ReloadResult]:
        """Reload config if file has been modified.
        
        Returns:
            Reload result if reloaded, None otherwise
        """
        if not self._enabled or not self.config_file:
            return None
        
        try:
            current_mtime = self.config_file.stat().st_mtime
            
            if self._file_mtime and current_mtime != self._file_mtime:
                return self.reload_config()
            
        except Exception as e:
            logger.error(f"Error checking file modification: {e}")
        
        return None

    def reload_config(self) -> ReloadResult:
        """Reload configuration from file.
        
        Returns:
            Reload result
        """
        start_time = time.time()
        result = ReloadResult(success=False)
        
        try:
            old_config = self._config.copy()
            
            if not self.load_config():
                result.error = "Failed to load configuration"
                return result
            
            # Detect changes
            changes = []
            
            for key in set(list(old_config.keys()) + list(self._config.keys())):
                old_value = old_config.get(key)
                new_value = self._config.get(key)
                
                if old_value != new_value:
                    changes.append(ConfigChange(key, old_value, new_value))
            
            result.changes = changes
            result.success = True
            
            # Notify watchers
            for key, callback in self._watchers.items():
                if any(c.key == key for c in changes):
                    try:
                        matching_change = next(c for c in changes if c.key == key)
                        callback(matching_change)
                    except Exception as e:
                        logger.error(f"Error calling watcher for {key}: {e}")
            
            self._last_reload = datetime.now()
            logger.info(f"Configuration reloaded: {len(changes)} changes")
            
        except Exception as e:
            logger.error(f"Error reloading configuration: {e}")
            result.error = str(e)
        
        result.duration_ms = (time.time() - start_time) * 1000
        self._reload_history.append(result)
        
        return result

    def watch_key(self, key: str, callback: Callable[[ConfigChange], None]) -> None:
        """Watch a configuration key for changes.
        
        Args:
            key: Configuration key to watch
            callback: Callback function
        """
        self._watchers[key] = callback
        logger.debug(f"Watching key: {key}")

    def unwatch_key(self, key: str) -> bool:
        """Stop watching a configuration key.
        
        Args:
            key: Configuration key
            
        Returns:
            Success status
        """
        if key in self._watchers:
            del self._watchers[key]
            return True
        return False

    def get_config(self) -> Dict:
        """Get entire configuration.
        
        Returns:
            Configuration dictionary
        """
        return self._config.copy()

    def update_config(self, updates: Dict) -> None:
        """Update configuration with multiple values.
        
        Args:
            updates: Dictionary of updates
        """
        self._config.update(updates)

    def save_config(self, config_file: Optional[str] = None) -> bool:
        """Save configuration to file.
        
        Args:
            config_file: Optional file path
            
        Returns:
            Success status
        """
        try:
            if config_file:
                self.config_file = Path(config_file)
            
            if not self.config_file:
                logger.error("No configuration file specified")
                return False
            
            self.config_file.parent.mkdir(parents=True, exist_ok=True)
            
            with open(self.config_file, 'w') as f:
                if self.config_file.suffix == '.json':
                    json.dump(self._config, f, indent=2)
                else:
                    for key, value in self._config.items():
                        f.write(f"{key}={value}\n")
            
            self._file_mtime = self.config_file.stat().st_mtime
            logger.info(f"Configuration saved: {self.config_file}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to save configuration: {e}")
            return False

    def get_reload_history(self, limit: int = 10) -> List[ReloadResult]:
        """Get reload history.
        
        Args:
            limit: Number of recent reloads to return
            
        Returns:
            List of reload results
        """
        return self._reload_history[-limit:]

    def enable_hot_reload(self) -> None:
        """Enable hot reload."""
        self._enabled = True
        logger.info("Hot reload enabled")

    def disable_hot_reload(self) -> None:
        """Disable hot reload."""
        self._enabled = False
        logger.info("Hot reload disabled")

    def is_hot_reload_enabled(self) -> bool:
        """Check if hot reload is enabled.
        
        Returns:
            Enabled status
        """
        return self._enabled

    def get_stats(self) -> Dict:
        """Get statistics.
        
        Returns:
            Statistics dictionary
        """
        successful_reloads = sum(1 for r in self._reload_history if r.success)
        failed_reloads = sum(1 for r in self._reload_history if not r.success)
        total_changes = sum(len(r.changes) for r in self._reload_history)
        
        return {
            "total_reloads": len(self._reload_history),
            "successful": successful_reloads,
            "failed": failed_reloads,
            "total_changes": total_changes,
            "watched_keys": len(self._watchers),
            "config_keys": len(self._config),
            "enabled": self._enabled
        }

    def clear_history(self) -> int:
        """Clear reload history.
        
        Returns:
            Number of entries cleared
        """
        count = len(self._reload_history)
        self._reload_history.clear()
        return count
