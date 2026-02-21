"""Property-based tests for optimization config management."""

import importlib.util
import os
import sys
import tempfile
from pathlib import Path

from hypothesis import given, settings, strategies as st

_ROOT = Path(__file__).resolve().parents[2]
_CONFIG_PATH = _ROOT / "core" / "optimization" / "config_manager.py"

_config_spec = importlib.util.spec_from_file_location(
    "optimization_config_manager", _CONFIG_PATH
)
_config_module = importlib.util.module_from_spec(_config_spec)
assert _config_spec and _config_spec.loader
sys.modules[_config_spec.name] = _config_module
_config_spec.loader.exec_module(_config_module)

OptimizationConfigManager = _config_module.OptimizationConfigManager
ScalingPolicy = _config_module.ScalingPolicy


# Feature: optimization-plan, Property 27: Hot Configuration Reloading
@given(batch_size=st.integers(min_value=1, max_value=50))
@settings(max_examples=20, deadline=None)
def test_hot_configuration_reloading_property(batch_size: int):
    with tempfile.TemporaryDirectory() as temp_dir:
        config_file = Path(temp_dir) / "optimization.yaml"
        manager = OptimizationConfigManager(config_file=str(config_file))
        errors = manager.update_configuration(
            {"batch_processing_config": {"max_batch_size": batch_size}}
        )
        assert not errors
        assert (
            manager.get_configuration().batch_processing_config.max_batch_size
            == batch_size
        )
        manager.stop_file_watching()


# Feature: optimization-plan, Property 28: Configuration Validation
def test_configuration_validation_property():
    with tempfile.TemporaryDirectory() as temp_dir:
        config_file = Path(temp_dir) / "optimization.yaml"
        manager = OptimizationConfigManager(config_file=str(config_file))
        bad_policy = ScalingPolicy(
            metric_name="cpu",
            scale_up_threshold=30.0,
            scale_down_threshold=40.0,
            min_instances=1,
            max_instances=2,
            cooldown_seconds=0,
        )
        errors = manager.update_configuration({"scaling_policies": [bad_policy]})
        assert errors
        manager.stop_file_watching()


# Feature: optimization-plan, Property 29: Configuration Profile Support
@given(
    profile=st.text(
        min_size=1,
        max_size=8,
        alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd")),
    )
)
@settings(max_examples=10, deadline=None)
def test_configuration_profile_support_property(profile: str):
    with tempfile.TemporaryDirectory() as temp_dir:
        config_file = Path(temp_dir) / "optimization.yaml"
        manager = OptimizationConfigManager(config_file=str(config_file))
        message = manager.create_profile(profile_name=profile)
        assert "Created profile" in message
        errors = manager.load_profile(profile)
        assert not errors
        manager.stop_file_watching()


# Feature: optimization-plan, Property 30: Configuration Impact Logging
def test_configuration_impact_logging_property():
    with tempfile.TemporaryDirectory() as temp_dir:
        config_file = Path(temp_dir) / "optimization.yaml"
        manager = OptimizationConfigManager(config_file=str(config_file))
        manager.update_configuration(
            {"batch_processing_config": {"max_batch_size": 42}}
        )
        log_file = Path(temp_dir) / "configuration_impact.log"
        assert log_file.exists()
        manager.stop_file_watching()


def test_hot_reload_ignores_transient_invalid_file_without_reset():
    with tempfile.TemporaryDirectory() as temp_dir:
        prev_watch = os.environ.get("AAS_CONFIG_WATCH_ENABLED")
        os.environ["AAS_CONFIG_WATCH_ENABLED"] = "0"
        try:
            config_file = Path(temp_dir) / "optimization.yaml"
            manager = OptimizationConfigManager(config_file=str(config_file))
            errors = manager.update_configuration(
                {"batch_processing_config": {"max_batch_size": 32}}
            )
            assert not errors
            assert (
                manager.get_configuration().batch_processing_config.max_batch_size == 32
            )

            # Simulate a transient write race where the file watcher observes an empty file.
            config_file.write_text("", encoding="utf-8")
            manager._reload_configuration()

            assert (
                manager.get_configuration().batch_processing_config.max_batch_size == 32
            )
        finally:
            if prev_watch is None:
                os.environ.pop("AAS_CONFIG_WATCH_ENABLED", None)
            else:
                os.environ["AAS_CONFIG_WATCH_ENABLED"] = prev_watch
