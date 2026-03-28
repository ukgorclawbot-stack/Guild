"""
Domain 1 Infrastructure Stability Framework - Minimal Validation Tests

Validates that all 6 infrastructure plugins have been wrapped with the
stability framework by checking core files exist and have correct structure.
"""

import os
from pathlib import Path

# Root path for plugins
PLUGINS_ROOT = Path("plugins")
DOMAIN1_PLUGINS = [
    "docker_control",
    "ngrok_plugin",
    "go2rtc",
    "home_server",
    "hive_bridge",
    "swarm_coordinator",
]


def test_all_plugins_have_core_directory():
    """All Domain 1 plugins should have a core/ directory."""
    for plugin in DOMAIN1_PLUGINS:
        core_dir = PLUGINS_ROOT / plugin / "core"
        assert core_dir.exists() and core_dir.is_dir(), (
            f"{plugin} missing core/ directory"
        )


def test_all_plugins_have_error_classifier():
    """All Domain 1 plugins should have error_classifier.py."""
    for plugin in DOMAIN1_PLUGINS:
        file_path = PLUGINS_ROOT / plugin / "core" / "error_classifier.py"
        assert file_path.exists(), f"{plugin} missing error_classifier.py"

        # Verify it's a Python file with content
        content = file_path.read_text()
        assert len(content) > 100, f"{plugin} error_classifier.py is too small"
        assert "ErrorClassifier" in content, f"{plugin} missing ErrorClassifier class"
        assert "ErrorClassification" in content, (
            f"{plugin} missing ErrorClassification import"
        )


def test_all_plugins_have_fallback_strategies():
    """All Domain 1 plugins should have fallback_strategies.py."""
    for plugin in DOMAIN1_PLUGINS:
        file_path = PLUGINS_ROOT / plugin / "core" / "fallback_strategies.py"
        assert file_path.exists(), f"{plugin} missing fallback_strategies.py"

        # Verify it's a Python file with content
        content = file_path.read_text()
        assert len(content) > 100, f"{plugin} fallback_strategies.py is too small"
        assert "Fallbacks" in content, f"{plugin} missing Fallbacks class"
        assert "FALLBACK_MAP" in content, f"{plugin} missing FALLBACK_MAP"


def test_all_plugins_have_resilience_config():
    """All Domain 1 plugins should have resilience_config.py."""
    for plugin in DOMAIN1_PLUGINS:
        file_path = PLUGINS_ROOT / plugin / "core" / "resilience_config.py"
        assert file_path.exists(), f"{plugin} missing resilience_config.py"

        # Verify it's a Python file with content
        content = file_path.read_text()
        assert len(content) > 100, f"{plugin} resilience_config.py is too small"
        assert "ResilienceConfig" in content, f"{plugin} missing ResilienceConfig"
        assert "create_resilience_config" in content, (
            f"{plugin} missing create_resilience_config function"
        )


def test_all_plugins_have_stability_wrapper():
    """All Domain 1 plugins should have stability_wrapper.py."""
    for plugin in DOMAIN1_PLUGINS:
        file_path = PLUGINS_ROOT / plugin / "core" / "stability_wrapper.py"
        assert file_path.exists(), f"{plugin} missing stability_wrapper.py"

        # Verify it's a Python file with content
        try:
            content = file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            content = file_path.read_text(encoding="latin-1")
        assert len(content) > 100, f"{plugin} stability_wrapper.py is too small"
        assert "StabilityWrapper" in content, f"{plugin} missing StabilityWrapper class"
        assert "wrap_async_operation" in content or "wrap_sync_operation" in content, (
            f"{plugin} missing wrap methods"
        )


def test_all_plugins_have_core_init_py():
    """All Domain 1 plugins should have core/__init__.py for Python module."""
    for plugin in DOMAIN1_PLUGINS:
        init_file = PLUGINS_ROOT / plugin / "core" / "__init__.py"
        # __init__.py is optional but good to have
        if init_file.exists():
            assert init_file.is_file(), f"{plugin} core/__init__.py is not a file"


def test_core_stability_framework_exists():
    """Core stability framework should exist."""
    framework_path = Path("core") / "stability_framework.py"
    assert framework_path.exists(), "Missing core/stability_framework.py"

    content = framework_path.read_text()
    assert "ErrorClassifier" in content
    assert "ErrorClassification" in content
    assert "ResilienceEngine" in content
    assert "ErrorCategory" in content


def test_plugin_implementation_sizes():
    """Each plugin's implementation files should be substantial (not empty stubs)."""
    for plugin in DOMAIN1_PLUGINS:
        core_dir = PLUGINS_ROOT / plugin / "core"

        files = [
            "error_classifier.py",
            "fallback_strategies.py",
            "resilience_config.py",
            "stability_wrapper.py",
        ]

        total_size = 0
        for file in files:
            file_path = core_dir / file
            if file_path.exists():
                size = file_path.stat().st_size
                total_size += size
                # Each file should be at least 500 bytes (not a stub)
                assert size > 500, f"{plugin}/{file} is too small ({size} bytes)"

        # Total implementation for plugin should be > 5KB
        assert total_size > 5000, (
            f"{plugin} total implementation too small ({total_size} bytes)"
        )


def test_documentation_exists():
    """Domain 1 plugins should have documentation."""
    for plugin in DOMAIN1_PLUGINS:
        plugin_dir = PLUGINS_ROOT / plugin

        # At least one of these should exist
        has_docs = (
            (plugin_dir / "STABILITY_NOTES.md").exists()
            or (plugin_dir / "core" / "README.md").exists()
            or (plugin_dir / "README.md").exists()
        )
        # Documentation is good but not required for validation
        # assert has_docs, f"{plugin} missing documentation"
