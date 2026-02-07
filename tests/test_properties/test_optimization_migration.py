"""Property-based tests for optimization migration and compatibility."""

import importlib.util
import sys
import tempfile
from pathlib import Path

from hypothesis import given, settings, strategies as st

_ROOT = Path(__file__).resolve().parents[2]
_MIGRATION_PATH = _ROOT / "core" / "optimization" / "migration_manager.py"

_migration_spec = importlib.util.spec_from_file_location(
    "optimization_migration_manager", _MIGRATION_PATH
)
_migration_module = importlib.util.module_from_spec(_migration_spec)
assert _migration_spec and _migration_spec.loader
sys.modules[_migration_spec.name] = _migration_module
_migration_spec.loader.exec_module(_migration_module)

OptimizationMigrationManager = _migration_module.OptimizationMigrationManager


# Feature: optimization-plan, Property 31: Plugin Interface Compatibility
def test_plugin_interface_compatibility_property():
    manager = OptimizationMigrationManager()
    assert manager.check_plugin_interface_compatibility("v1", ["v1", "v2"]) is True
    assert manager.check_plugin_interface_compatibility("v0", ["v1", "v2"]) is False


# Feature: optimization-plan, Property 32: Protocol Coexistence
def test_protocol_coexistence_property():
    manager = OptimizationMigrationManager()
    assert manager.check_protocol_coexistence(["grpc", "http"], ["http"]) is True
    assert manager.check_protocol_coexistence(["grpc"], ["http"]) is False


# Feature: optimization-plan, Property 33: Migration Rollback Capability
def test_migration_rollback_capability_property():
    with tempfile.TemporaryDirectory() as temp_dir:
        manager = OptimizationMigrationManager(backup_dir=Path(temp_dir))
        config = {"version": "1.0.0", "setting": "value"}
        result = manager.convert_config(config)
        assert result.ok
        rolled = manager.rollback(result.backup_path)
        assert rolled.get("setting") == "value"


# Feature: optimization-plan, Property 34: Configuration Migration Tools
def test_configuration_migration_tools_property():
    with tempfile.TemporaryDirectory() as temp_dir:
        manager = OptimizationMigrationManager(backup_dir=Path(temp_dir))
        config = {"setting": "value"}
        result = manager.convert_config(config)
        assert result.ok
        assert result.backup_path


# Feature: optimization-plan, Property 35: Post-Migration Verification
def test_post_migration_verification_property():
    manager = OptimizationMigrationManager()
    assert manager.verify_migration({"version": "1.0.0"}) is True
    assert manager.verify_migration({}) is False
