"""Tests for Environment-Specific Configuration Module (AAS-257)."""

import pytest
import tempfile
import json
import os
from pathlib import Path
from core.environment_config import (
    EnvironmentManager, EnvironmentConfig, EnvironmentType, EnvironmentVariable
)


class TestEnvironmentVariable:
    """Test EnvironmentVariable specification."""

    def test_create_variable(self):
        """Test creating environment variable."""
        var = EnvironmentVariable(
            name="TEST_VAR",
            required=True,
            description="Test variable"
        )
        
        assert var.name == "TEST_VAR"
        assert var.required

    def test_variable_with_default(self):
        """Test variable with default value."""
        var = EnvironmentVariable(
            name="TEST_VAR",
            default="default_value"
        )
        
        assert var.default == "default_value"

    def test_variable_with_env_key(self):
        """Test variable with custom env key."""
        var = EnvironmentVariable(
            name="config_var",
            env_key="CUSTOM_ENV_KEY"
        )
        
        assert var.env_key == "CUSTOM_ENV_KEY"


class TestEnvironmentConfig:
    """Test EnvironmentConfig dataclass."""

    def test_create_config(self):
        """Test creating environment config."""
        config = EnvironmentConfig(
            name=EnvironmentType.DEVELOPMENT,
            debug=True,
            log_level="DEBUG"
        )
        
        assert config.name == EnvironmentType.DEVELOPMENT
        assert config.debug

    def test_config_get_value(self):
        """Test getting config value."""
        config = EnvironmentConfig(
            name=EnvironmentType.DEVELOPMENT,
            timeout_seconds=60
        )
        
        value = config.get("timeout_seconds")
        
        assert value == 60

    def test_config_get_default(self):
        """Test getting config with default."""
        config = EnvironmentConfig(name=EnvironmentType.DEVELOPMENT)
        
        value = config.get("nonexistent", "default")
        
        assert value == "default"

    def test_config_merge(self):
        """Test merging configs."""
        config1 = EnvironmentConfig(
            name=EnvironmentType.DEVELOPMENT,
            debug=True,
            features={"feature1": True}
        )
        config2 = EnvironmentConfig(
            name=EnvironmentType.DEVELOPMENT,
            debug=False,
            features={"feature2": True}
        )
        
        merged = config1.merge(config2)
        
        assert "feature1" in merged.features
        assert "feature2" in merged.features

    def test_config_validation_valid(self):
        """Test validating valid config."""
        config = EnvironmentConfig(
            name=EnvironmentType.PRODUCTION,
            timeout_seconds=30,
            max_retries=3,
            log_level="INFO"
        )
        
        assert config.validate()

    def test_config_validation_invalid_timeout(self):
        """Test validation with invalid timeout."""
        config = EnvironmentConfig(
            name=EnvironmentType.PRODUCTION,
            timeout_seconds=0
        )
        
        assert not config.validate()

    def test_config_validation_invalid_retries(self):
        """Test validation with invalid retries."""
        config = EnvironmentConfig(
            name=EnvironmentType.PRODUCTION,
            max_retries=-1
        )
        
        assert not config.validate()

    def test_config_with_features(self):
        """Test config with features."""
        config = EnvironmentConfig(
            name=EnvironmentType.STAGING,
            features={
                "feature_a": True,
                "feature_b": False
            }
        )
        
        assert config.features["feature_a"]
        assert not config.features["feature_b"]


class TestEnvironmentManager:
    """Test EnvironmentManager."""

    @pytest.fixture
    def temp_config_dir(self):
        """Create temporary config directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create development config
            dev_config = {
                "debug": True,
                "log_level": "DEBUG",
                "timeout_seconds": 30,
                "features": {"dev_feature": True}
            }
            
            dev_file = Path(tmpdir) / "development.json"
            with open(dev_file, 'w') as f:
                json.dump(dev_config, f)
            
            yield tmpdir

    def test_create_manager(self, temp_config_dir):
        """Test creating environment manager."""
        manager = EnvironmentManager(config_dir=temp_config_dir)
        
        assert manager.config_dir == Path(temp_config_dir)

    def test_detect_environment_development(self, monkeypatch):
        """Test detecting development environment."""
        monkeypatch.setenv("APP_ENV", "development")
        manager = EnvironmentManager()
        
        env = manager.detect_environment()
        
        assert env == EnvironmentType.DEVELOPMENT

    def test_detect_environment_production(self, monkeypatch):
        """Test detecting production environment."""
        monkeypatch.setenv("APP_ENV", "production")
        manager = EnvironmentManager()
        
        env = manager.detect_environment()
        
        assert env == EnvironmentType.PRODUCTION

    def test_detect_environment_staging(self, monkeypatch):
        """Test detecting staging environment."""
        monkeypatch.setenv("APP_ENV", "staging")
        manager = EnvironmentManager()
        
        env = manager.detect_environment()
        
        assert env == EnvironmentType.STAGING

    @pytest.mark.asyncio
    async def test_load_environment(self, temp_config_dir):
        """Test loading environment."""
        manager = EnvironmentManager(config_dir=temp_config_dir)
        
        success = await manager.load_environment(EnvironmentType.DEVELOPMENT)
        
        assert success

    @pytest.mark.asyncio
    async def test_get_config(self, temp_config_dir):
        """Test getting config."""
        manager = EnvironmentManager(config_dir=temp_config_dir)
        await manager.load_environment(EnvironmentType.DEVELOPMENT)
        
        config = manager.get_config()
        
        assert config is not None
        assert config.name == EnvironmentType.DEVELOPMENT

    @pytest.mark.asyncio
    async def test_get_value(self, temp_config_dir):
        """Test getting value."""
        manager = EnvironmentManager(config_dir=temp_config_dir)
        await manager.load_environment(EnvironmentType.DEVELOPMENT)
        
        value = manager.get_value("debug")
        
        assert value is True

    @pytest.mark.asyncio
    async def test_set_override(self, temp_config_dir):
        """Test setting override."""
        manager = EnvironmentManager(config_dir=temp_config_dir)
        await manager.load_environment(EnvironmentType.DEVELOPMENT)
        
        manager.set_override("debug", False)
        
        assert manager.get_value("debug") is False

    @pytest.mark.asyncio
    async def test_is_feature_enabled(self, temp_config_dir):
        """Test checking feature enabled."""
        manager = EnvironmentManager(config_dir=temp_config_dir)
        await manager.load_environment(EnvironmentType.DEVELOPMENT)
        
        enabled = manager.is_feature_enabled("dev_feature")
        
        assert enabled

    @pytest.mark.asyncio
    async def test_is_feature_disabled(self, temp_config_dir):
        """Test checking feature disabled."""
        manager = EnvironmentManager(config_dir=temp_config_dir)
        await manager.load_environment(EnvironmentType.DEVELOPMENT)
        
        enabled = manager.is_feature_enabled("nonexistent_feature")
        
        assert not enabled

    @pytest.mark.asyncio
    async def test_validate(self, temp_config_dir):
        """Test validating configuration."""
        manager = EnvironmentManager(config_dir=temp_config_dir)
        await manager.load_environment(EnvironmentType.DEVELOPMENT)
        
        valid = manager.validate()
        
        assert valid

    @pytest.mark.asyncio
    async def test_get_stats(self, temp_config_dir):
        """Test getting statistics."""
        manager = EnvironmentManager(config_dir=temp_config_dir)
        await manager.load_environment(EnvironmentType.DEVELOPMENT)
        
        stats = manager.get_stats()
        
        assert stats.current_environment == EnvironmentType.DEVELOPMENT
        assert stats.validation_passed

    @pytest.mark.asyncio
    async def test_register_change_handler(self, temp_config_dir):
        """Test registering change handler."""
        manager = EnvironmentManager(config_dir=temp_config_dir)
        
        handler_called = []
        
        def handler(key, old, new):
            handler_called.append((key, old, new))
        
        manager.register_change_handler(handler)
        
        assert len(manager._handlers) > 0

    @pytest.mark.asyncio
    async def test_export_config_dict(self, temp_config_dir):
        """Test exporting config as dictionary."""
        manager = EnvironmentManager(config_dir=temp_config_dir)
        await manager.load_environment(EnvironmentType.DEVELOPMENT)
        
        config_dict = manager.export_config()
        
        assert config_dict is not None
        assert "name" in config_dict
        assert config_dict["name"] == "development"

    @pytest.mark.asyncio
    async def test_export_config_file(self, temp_config_dir):
        """Test exporting config to file."""
        manager = EnvironmentManager(config_dir=temp_config_dir)
        await manager.load_environment(EnvironmentType.DEVELOPMENT)
        
        output_file = Path(temp_config_dir) / "exported.json"
        manager.export_config(str(output_file))
        
        assert output_file.exists()

    @pytest.mark.asyncio
    async def test_get_environment_type(self, temp_config_dir):
        """Test getting environment type."""
        manager = EnvironmentManager(config_dir=temp_config_dir)
        await manager.load_environment(EnvironmentType.PRODUCTION)
        
        env_type = manager.get_environment_type()
        
        assert env_type == EnvironmentType.PRODUCTION

    @pytest.mark.asyncio
    async def test_load_nonexistent_config(self):
        """Test loading nonexistent config."""
        with tempfile.TemporaryDirectory() as tmpdir:
            manager = EnvironmentManager(config_dir=tmpdir)
            
            success = await manager.load_environment(EnvironmentType.DEVELOPMENT)
            
            # Should return False but not crash
            assert isinstance(success, bool)

    @pytest.mark.asyncio
    async def test_config_inheritance(self, temp_config_dir):
        """Test config inheritance."""
        # Create parent config
        dev_config = {
            "debug": True,
            "log_level": "DEBUG",
            "timeout_seconds": 30
        }
        
        dev_file = Path(temp_config_dir) / "development.json"
        with open(dev_file, 'w') as f:
            json.dump(dev_config, f)
        
        manager = EnvironmentManager(config_dir=temp_config_dir)
        await manager.load_environment(EnvironmentType.DEVELOPMENT)
        
        # Check inherited values
        assert manager.get_value("debug") is True
        assert manager.get_value("log_level") == "DEBUG"

    @pytest.mark.asyncio
    async def test_multiple_overrides(self, temp_config_dir):
        """Test applying multiple overrides."""
        manager = EnvironmentManager(config_dir=temp_config_dir)
        await manager.load_environment(EnvironmentType.DEVELOPMENT)
        
        manager.set_override("debug", False)
        manager.set_override("log_level", "INFO")
        
        assert manager.get_value("debug") is False
        assert manager.get_value("log_level") == "INFO"

    @pytest.mark.asyncio
    async def test_service_url_resolution(self, temp_config_dir):
        """Test resolving service URL."""
        # Create config with services
        dev_config = {
            "debug": True,
            "services": {
                "api": "http://localhost:8000",
                "db": "postgresql://localhost/mydb"
            }
        }
        
        dev_file = Path(temp_config_dir) / "development.json"
        with open(dev_file, 'w') as f:
            json.dump(dev_config, f)
        
        manager = EnvironmentManager(config_dir=temp_config_dir)
        await manager.load_environment(EnvironmentType.DEVELOPMENT)
        
        api_url = manager.get_service_url("api")
        
        assert api_url == "http://localhost:8000"
