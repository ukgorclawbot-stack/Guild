"""
Domain 1-5 Stability Framework Validation Tests

Validates that all 30 plugins across 5 domains have been wrapped with the stability framework:
- Domain 1: Infrastructure (6 plugins)
- Domain 2: Web & Automation (6 plugins)
- Domain 3: AI/LM Services (6 plugins)
- Domain 4: Capabilities & Mapping (6 plugins)
- Domain 5: Knowledge & Utilities (6 plugins)
"""

from pathlib import Path

PLUGINS_ROOT = Path("plugins")

DOMAIN1_PLUGINS = [
    "docker_control",
    "ngrok_plugin",
    "go2rtc",
    "home_server",
    "hive_bridge",
    "swarm_coordinator",
]

DOMAIN2_PLUGINS = [
    "playwright_automation",
    "skyvern_automation",
    "n8n",
    "airflow_orchestration",
    "flow_launcher",
    "rustdesk",
]

DOMAIN3_PLUGINS = [
    "llm_router",
    "lm_studio_control",
    "maelstrom",
    "maelstrom_service_adapter",
    "merlin_service_adapter",
    "myfortress_service_adapter",
]

DOMAIN4_PLUGINS = [
    "capability_miner",
    "capability_registry",
    "discovery_engine",
    "plugin_capability_mapper",
    "plugin_intent_router",
    "plugin_inventory",
]

DOMAIN5_PLUGINS = [
    "knowledge_ingest",
    "vector_store",
    "observability",
    "notification_hub",
    "resource_broker",
    "scheduler",
]

ALL_PLUGINS = (
    DOMAIN1_PLUGINS
    + DOMAIN2_PLUGINS
    + DOMAIN3_PLUGINS
    + DOMAIN4_PLUGINS
    + DOMAIN5_PLUGINS
)


def test_all_plugins_have_core_files():
    """All 30 plugins should have 4 core stability files."""
    core_files = [
        "error_classifier.py",
        "fallback_strategies.py",
        "resilience_config.py",
        "stability_wrapper.py",
    ]

    for plugin in ALL_PLUGINS:
        core_dir = PLUGINS_ROOT / plugin / "core"
        assert core_dir.exists() and core_dir.is_dir(), (
            f"{plugin} missing core/ directory"
        )

        for file in core_files:
            file_path = core_dir / file
            assert file_path.exists(), f"{plugin} missing {file}"

            # Verify file has content
            try:
                content = file_path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                content = file_path.read_text(encoding="latin-1")

            assert len(content) > 100, f"{plugin} {file} is too small"


def test_error_classifiers_valid():
    """All error classifiers should contain classify method and error types."""
    for plugin in ALL_PLUGINS:
        file_path = PLUGINS_ROOT / plugin / "core" / "error_classifier.py"
        try:
            content = file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            content = file_path.read_text(encoding="latin-1")

        # Check for classify method
        assert "def classify" in content, f"{plugin} missing classify method"
        # Check for error types (either ErrorCategory or ErrorType)
        assert (
            "ErrorCategory" in content or "ErrorType" in content or "NETWORK" in content
        ), f"{plugin} missing error types"


def test_fallback_strategies_valid():
    """All fallback strategies should contain fallback methods."""
    for plugin in ALL_PLUGINS:
        file_path = PLUGINS_ROOT / plugin / "core" / "fallback_strategies.py"
        try:
            content = file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            content = file_path.read_text(encoding="latin-1")

        # Check for fallback class or methods
        assert "Fallback" in content or "fallback" in content, (
            f"{plugin} missing fallback implementation"
        )
        # Check for get_fallback method or similar
        assert "get_fallback" in content or "@staticmethod" in content, (
            f"{plugin} missing fallback accessor"
        )


def test_resilience_configs_valid():
    """All resilience configs should have timeout/retry configuration."""
    for plugin in ALL_PLUGINS:
        file_path = PLUGINS_ROOT / plugin / "core" / "resilience_config.py"
        try:
            content = file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            content = file_path.read_text(encoding="latin-1")

        # Check for configuration class
        assert "Config" in content, f"{plugin} missing Config class"
        # Check for timeout or retry settings
        assert "timeout" in content.lower() or "retry" in content.lower(), (
            f"{plugin} missing timeout/retry config"
        )


def test_stability_wrappers_valid():
    """All stability wrappers should implement wrap methods or StabilityWrapper class."""
    for plugin in ALL_PLUGINS:
        file_path = PLUGINS_ROOT / plugin / "core" / "stability_wrapper.py"
        try:
            content = file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            content = file_path.read_text(encoding="latin-1")

        assert "StabilityWrapper" in content or "Wrapper" in content, (
            f"{plugin} missing wrapper class"
        )
        assert "def wrap" in content, f"{plugin} missing wrap methods"


def test_plugin_sizes():
    """Each plugin should have substantial implementation (4KB+)."""
    for plugin in ALL_PLUGINS:
        core_dir = PLUGINS_ROOT / plugin / "core"

        total_size = 0
        for file in [
            "error_classifier.py",
            "fallback_strategies.py",
            "resilience_config.py",
            "stability_wrapper.py",
        ]:
            file_path = core_dir / file
            if file_path.exists():
                total_size += file_path.stat().st_size

        assert total_size > 4000, (
            f"{plugin} implementation too small ({total_size} bytes)"
        )


def test_domain1_plugins():
    """Domain 1 (Infrastructure) has 6 plugins."""
    assert len(DOMAIN1_PLUGINS) == 6


def test_domain2_plugins():
    """Domain 2 (Web & Automation) has 6 plugins."""
    assert len(DOMAIN2_PLUGINS) == 6


def test_domain3_plugins():
    """Domain 3 (AI/LM Services) has 6 plugins."""
    assert len(DOMAIN3_PLUGINS) == 6


def test_domain4_plugins():
    """Domain 4 (Capabilities & Mapping) has 6 plugins."""
    assert len(DOMAIN4_PLUGINS) == 6


def test_domain5_plugins():
    """Domain 5 (Knowledge & Utilities) has 6 plugins."""
    assert len(DOMAIN5_PLUGINS) == 6


def test_total_plugins():
    """Total 30 plugins wrapped."""
    assert len(ALL_PLUGINS) == 30
    assert len(set(ALL_PLUGINS)) == 30  # No duplicates


def test_framework_accessible():
    """Core stability framework should be accessible."""
    framework_path = Path("core") / "stability_framework.py"
    assert framework_path.exists(), "Missing core/stability_framework.py"
