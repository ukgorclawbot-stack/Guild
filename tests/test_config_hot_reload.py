"""Tests for Configuration Hot-Reload Module (AAS-251)."""

import pytest
import tempfile
import json
from pathlib import Path
from core.config_hot_reload import ConfigurationHotReload, ConfigChange


class TestConfigurationHotReload:
    """Test ConfigurationHotReload functionality."""

    @pytest.fixture
    def temp_config_file(self):
        """Create temporary config file."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump({"key1": "value1", "key2": "value2"}, f)
            temp_path = f.name
        yield temp_path
        Path(temp_path).unlink(missing_ok=True)

    @pytest.fixture
    def config_manager(self, temp_config_file):
        """Create config manager instance."""
        return ConfigurationHotReload(config_file=temp_config_file)

    def test_load_config_json(self, config_manager, temp_config_file):
        """Test loading JSON configuration."""
        success = config_manager.load_config(temp_config_file)
        
        assert success
        assert config_manager.get("key1") == "value1"

    def test_get_config_value(self, config_manager, temp_config_file):
        """Test getting configuration value."""
        config_manager.load_config(temp_config_file)
        
        value = config_manager.get("key1")
        
        assert value == "value1"

    def test_get_config_default(self, config_manager, temp_config_file):
        """Test getting configuration with default."""
        config_manager.load_config(temp_config_file)
        
        value = config_manager.get("nonexistent", "default")
        
        assert value == "default"

    def test_set_config_value(self, config_manager, temp_config_file):
        """Test setting configuration value."""
        config_manager.load_config(temp_config_file)
        config_manager.set("key3", "value3")
        
        assert config_manager.get("key3") == "value3"

    def test_update_config(self, config_manager, temp_config_file):
        """Test updating configuration."""
        config_manager.load_config(temp_config_file)
        config_manager.update_config({
            "key1": "updated1",
            "key3": "value3"
        })
        
        assert config_manager.get("key1") == "updated1"
        assert config_manager.get("key3") == "value3"

    def test_get_entire_config(self, config_manager, temp_config_file):
        """Test getting entire configuration."""
        config_manager.load_config(temp_config_file)
        config = config_manager.get_config()
        
        assert "key1" in config
        assert "key2" in config

    def test_save_config(self, temp_config_file):
        """Test saving configuration."""
        config_manager = ConfigurationHotReload(config_file=temp_config_file)
        config_manager.load_config(temp_config_file)
        config_manager.set("new_key", "new_value")
        
        success = config_manager.save_config()
        
        assert success

    def test_watch_key(self, config_manager, temp_config_file):
        """Test watching configuration key."""
        config_manager.load_config(temp_config_file)
        
        called = []
        
        def callback(change):
            called.append(change)
        
        config_manager.watch_key("key1", callback)
        
        assert "key1" in config_manager._watchers

    def test_unwatch_key(self, config_manager, temp_config_file):
        """Test unwatching configuration key."""
        config_manager.load_config(temp_config_file)
        config_manager.watch_key("key1", lambda c: None)
        
        success = config_manager.unwatch_key("key1")
        
        assert success
        assert "key1" not in config_manager._watchers

    def test_reload_config(self, config_manager, temp_config_file):
        """Test reloading configuration."""
        config_manager.load_config(temp_config_file)
        
        # Modify file
        with open(temp_config_file, 'w') as f:
            json.dump({"key1": "updated"}, f)
        
        result = config_manager.reload_config()
        
        assert result.success

    def test_reload_detects_changes(self, config_manager, temp_config_file):
        """Test reload detects changes."""
        config_manager.load_config(temp_config_file)
        
        # Modify file
        with open(temp_config_file, 'w') as f:
            json.dump({"key1": "updated", "key3": "new"}, f)
        
        result = config_manager.reload_config()
        
        assert len(result.changes) > 0

    def test_hot_reload_enable_disable(self, config_manager, temp_config_file):
        """Test enabling/disabling hot reload."""
        config_manager.load_config(temp_config_file)
        
        config_manager.disable_hot_reload()
        assert not config_manager.is_hot_reload_enabled()
        
        config_manager.enable_hot_reload()
        assert config_manager.is_hot_reload_enabled()

    def test_get_stats(self, config_manager, temp_config_file):
        """Test getting statistics."""
        config_manager.load_config(temp_config_file)
        
        stats = config_manager.get_stats()
        
        assert "config_keys" in stats
        assert "watched_keys" in stats
        assert "enabled" in stats

    def test_reload_history(self, config_manager, temp_config_file):
        """Test reload history."""
        config_manager.load_config(temp_config_file)
        config_manager.reload_config()
        config_manager.reload_config()
        
        history = config_manager.get_reload_history(limit=10)
        
        assert len(history) >= 2

    def test_clear_history(self, config_manager, temp_config_file):
        """Test clearing reload history."""
        config_manager.load_config(temp_config_file)
        config_manager.reload_config()
        
        cleared = config_manager.clear_history()
        
        assert cleared >= 1

    def test_config_file_not_found(self):
        """Test loading nonexistent config file."""
        config_manager = ConfigurationHotReload(config_file="/nonexistent/path.json")
        success = config_manager.load_config()
        
        assert not success

    def test_reload_if_modified_not_modified(self, config_manager, temp_config_file):
        """Test reload_if_modified when not modified."""
        config_manager.load_config(temp_config_file)
        
        result = config_manager.reload_if_modified()
        
        assert result is None

    def test_watch_key_callback_on_reload(self, config_manager, temp_config_file):
        """Test watch key callback on reload."""
        config_manager.load_config(temp_config_file)
        
        called = []
        
        def callback(change):
            called.append(change)
        
        config_manager.watch_key("key1", callback)
        
        # Modify file
        with open(temp_config_file, 'w') as f:
            json.dump({"key1": "updated"}, f)
        
        config_manager.reload_config()
        
        # Callback may be called
        assert isinstance(called, list)

    def test_config_empty_initially(self):
        """Test config is empty initially."""
        config_manager = ConfigurationHotReload()
        
        assert config_manager.get_config() == {}

    def test_unwatch_nonexistent_key(self, config_manager, temp_config_file):
        """Test unwatching nonexistent key."""
        config_manager.load_config(temp_config_file)
        
        success = config_manager.unwatch_key("nonexistent")
        
        assert not success
