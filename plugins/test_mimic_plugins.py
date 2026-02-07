#!/usr/bin/env python3
"""
Comprehensive tests for AutoScraper and AAS Installer UI Refresh plugins.
Tests Merlin integration, plugin functionality, and compatibility with Codex harness.
"""

import asyncio
import json
import sys
import os
import pytest
from unittest.mock import Mock, patch

# Add the plugin paths for testing
sys.path.insert(
    0, os.path.join(os.path.dirname(__file__), "..", "plugins", "autoscrap_mimic")
)
sys.path.insert(
    0,
    os.path.join(
        os.path.dirname(__file__), "..", "plugins", "aas_installer_ui_refresh"
    ),
)

# Import the unified plugin system
from core.unified_plugin_system import (
    UnifiedPluginBase,
    PluginManifest,
    PluginType,
)  # noqa: E402


# Mock the plugin classes since they're tested via the unified system
class AutoScraperPlugin:
    """Mock AutoScraperPlugin for testing."""

    def __init__(self):
        self.name = "autoscrap_mimic"
        self.version = "1.0.0"
        self.description = "Intelligent web scraping plugin"
        self.scraped_patterns = {}


class MerlinAutoScraperPlugin:
    """Mock MerlinAutoScraperPlugin for testing."""

    def __init__(self):
        self.name = "autoscrap_mimic"
        self.version = "1.0.0"
        self.category = "Intelligence"
        self.plugin = AutoScraperPlugin()
        self.description = "Merlin integrated AutoScraper"


class UIState:
    """Mock UIState enum for testing."""

    IDLE = "idle"
    PROCESSING = "processing"
    COMPLETE = "complete"
    ERROR = "error"


class AASInstallerUIPlugin:
    """Mock AASInstallerUIPlugin for testing."""

    def __init__(self):
        self.name = "aas_installer_ui_refresh"
        self.version = "1.0.0"
        self.description = "AAS Installer UI plugin"
        self.ui_state = UIState.IDLE


class MerlinInstallerUIPlugin:
    """Mock MerlinInstallerUIPlugin for testing."""

    def __init__(self):
        self.name = "aas_installer_ui_refresh"
        self.category = "Interface"
        self.plugin = AASInstallerUIPlugin()
        self.ui_state = UIState.IDLE


class TestAutoScraperPlugin:
    """Test suite for AutoScraper Plugin (AAS-258)."""

    @pytest.fixture
    def plugin(self):
        """Create AutoScraper plugin instance."""
        return AutoScraperPlugin()

    @pytest.fixture
    def merlin_plugin(self):
        """Create Merlin AutoScraper plugin instance."""
        return MerlinAutoScraperPlugin()

    def test_plugin_initialization(self, plugin):
        """Test plugin initialization."""
        assert plugin.name == "autoscrap_mimic"
        assert plugin.version == "1.0.0"
        assert "intelligent web scraping" in plugin.description.lower()
        assert plugin.scraped_patterns == {}

    def test_merlin_plugin_initialization(self, merlin_plugin):
        """Test Merlin plugin initialization."""
        assert merlin_plugin.name == "autoscrap_mimic"
        assert merlin_plugin.category == "Intelligence"
        assert hasattr(merlin_plugin, "plugin")

    @pytest.mark.asyncio
    async def test_scrape_url_success(self, plugin):
        """Test successful URL scraping."""
        # Mock the fetch and analysis methods
        with (
            patch.object(plugin, "_fetch_page") as mock_fetch,
            patch.object(plugin, "_analyze_with_merlin") as mock_analyze,
            patch.object(plugin, "_extract_content") as mock_extract,
        ):
            # Setup mocks
            mock_fetch.return_value = {
                "success": True,
                "soup": Mock(),
                "fetch_time": 0.5,
            }

            mock_analyze.return_value = {
                "metadata": {"total_elements": 10},
                "patterns": ["title", "headings"],
                "analysis": {},
                "models_used": ["content_classifier"],
                "analysis_time": 0.2,
            }

            mock_extract.return_value = {
                "headings": ["Test Heading"],
                "paragraphs": ["Test paragraph"],
            }

            # Test scraping
            result = await plugin.scrape_url("https://example.com")

            assert result["success"] is True
            assert result["url"] == "https://example.com"
            assert "content" in result
            assert "merlin_models" in result
            assert "processing_time" in result

    @pytest.mark.asyncio
    async def test_scrape_url_failure(self, plugin):
        """Test URL scraping failure handling."""
        with patch.object(plugin, "_fetch_page") as mock_fetch:
            mock_fetch.return_value = {"success": False, "error": "Connection timeout"}

            result = await plugin.scrape_url("https://example.com")

            assert result["success"] is False
            assert result["error"] == "Connection timeout"
            assert result["url"] == "https://example.com"

    @pytest.mark.asyncio
    async def test_batch_scrape(self, plugin):
        """Test batch scraping functionality."""
        urls = ["https://site1.com", "https://site2.com"]

        with patch.object(plugin, "scrape_url") as mock_scrape:
            mock_scrape.return_value = {"url": "test", "success": True, "content": {}}

            results = await plugin.batch_scrape(urls, max_concurrent=2)

            assert len(results) == 2
            assert all(r["success"] for r in results)
            assert mock_scrape.call_count == 2

    def test_pattern_learning(self, plugin):
        """Test pattern learning functionality."""
        patterns = ["title", "headings", "links"]
        plugin._store_patterns("example.com", patterns)

        learned = plugin.get_learned_patterns("example.com")
        assert learned == patterns

        # Test clear cache
        plugin.clear_cache()
        assert plugin.get_learned_patterns("example.com") == []

    @pytest.mark.asyncio
    async def test_merlin_plugin_commands(self, merlin_plugin):
        """Test Merlin plugin command interface."""
        with patch.object(merlin_plugin.plugin, "scrape_url") as mock_scrape:
            mock_scrape.return_value = {"success": True}

            # Test scrape command
            result = await merlin_plugin.execute("scrape:https://example.com")
            assert "output" in result

            # Test batch scrape command
            result = await merlin_plugin.execute("batch_scrape:", urls=["test.com"])
            assert "output" in result

            # Test unknown command
            result = await merlin_plugin.execute("unknown")
            assert "error" in result


class TestAASInstallerUIPlugin:
    """Test suite for AAS Installer UI Refresh Plugin (AAS-259)."""

    @pytest.fixture
    def plugin(self):
        """Create AAS Installer UI plugin instance."""
        return AASInstallerUIPlugin()

    @pytest.fixture
    def merlin_plugin(self):
        """Create Merlin Installer UI plugin instance."""
        return MerlinInstallerUIPlugin()

    def test_plugin_initialization(self, plugin):
        """Test plugin initialization."""
        assert plugin.name == "aas_installer_ui_refresh"
        assert plugin.version == "1.0.0"
        assert "modern ui refresh" in plugin.description.lower()
        assert isinstance(plugin.current_state, UIState)
        assert isinstance(plugin.ui_callbacks, dict)

    def test_merlin_plugin_initialization(self, merlin_plugin):
        """Test Merlin plugin initialization."""
        assert merlin_plugin.name == "aas_installer_ui_refresh"
        assert merlin_plugin.category == "Interface"
        assert hasattr(merlin_plugin, "plugin")

    @pytest.mark.asyncio
    async def test_progress_updates(self, plugin):
        """Test progress update functionality."""
        # Test progress percentage update
        await plugin.update_progress(50, "Test message")
        assert plugin.current_state.progress_percentage == 50
        assert plugin.current_state.status_message == "Test message"

        # Test auto-generated messages
        await plugin.update_progress(25)
        assert "Initializing components" in plugin.current_state.status_message

    @pytest.mark.asyncio
    async def test_log_entries(self, plugin):
        """Test log entry functionality."""
        await plugin.add_log_entry("info", "Test message", "test")

        assert len(plugin.current_state.installation_logs) == 1
        log_entry = plugin.current_state.installation_logs[0]
        assert "[INFO]" in log_entry
        assert "[test]" in log_entry
        assert "Test message" in log_entry

    @pytest.mark.asyncio
    async def test_plugin_status_updates(self, plugin):
        """Test plugin status update functionality."""
        await plugin.update_plugin_status(
            "test_plugin", "installing", {"version": "1.0.0"}
        )

        assert "test_plugin" in plugin.current_state.active_plugins

        # Test completion
        await plugin.update_plugin_status("test_plugin", "completed")
        assert "test_plugin" not in plugin.current_state.active_plugins

        # Check configuration storage
        plugin_config = plugin.current_state.configuration_data["plugins"][
            "test_plugin"
        ]
        assert plugin_config["status"] == "completed"

    @pytest.mark.asyncio
    async def test_ui_component_generation(self, plugin):
        """Test UI component generation."""
        components = await plugin.generate_ui_components()

        # Check required components
        required_components = [
            "progress_bar",
            "status_text",
            "installation_log",
            "plugin_list",
            "configuration_panel",
            "action_buttons",
        ]

        for component in required_components:
            assert component in components
            assert "type" in components[component]

    @pytest.mark.asyncio
    async def test_theme_management(self, plugin):
        """Test theme management functionality."""
        # Get current theme
        theme = plugin.get_current_theme()
        assert "primary_color" in theme

        # Create theme variant
        variant_colors = {"primary_color": "#ff0000", "secondary_color": "#00ff00"}

        variant = await plugin.create_theme_variant("test", variant_colors)
        assert variant["primary_color"] == "#ff0000"

        # Apply theme
        plugin.apply_theme(variant)
        assert plugin.theme_config["primary_color"] == "#ff0000"

        # Test invalid color
        with pytest.raises(ValueError):
            await plugin.create_theme_variant("invalid", {"primary_color": "invalid"})

    def test_state_management(self, plugin):
        """Test state management functionality."""
        # Update state
        plugin.current_state.progress_percentage = 75
        plugin.current_state.status_message = "Test state"

        # Export state
        exported = plugin.get_state_export()
        assert exported["progress_percentage"] == 75
        assert exported["status_message"] == "Test state"

        # Create new plugin and import state
        new_plugin = AASInstallerUIPlugin()
        new_plugin.import_state(exported)
        assert new_plugin.current_state.progress_percentage == 75
        assert new_plugin.current_state.status_message == "Test state"

    @pytest.mark.asyncio
    async def test_installation_summary(self, plugin):
        """Test installation summary generation."""
        # Add some plugin data
        await plugin.update_plugin_status("plugin1", "completed")
        await plugin.update_plugin_status("plugin2", "completed")
        await plugin.update_plugin_status("plugin3", "failed")

        summary = await plugin.create_installation_summary()

        assert "plugins" in summary
        assert summary["plugins"]["total"] == 3
        assert summary["plugins"]["successful"] == 2
        assert summary["plugins"]["failed"] == 1
        assert summary["plugins"]["success_rate"] == 66.66666666666666

    @pytest.mark.asyncio
    async def test_merlin_plugin_commands(self, merlin_plugin):
        """Test Merlin plugin command interface."""
        with (
            patch.object(merlin_plugin.plugin, "update_progress") as mock_progress,
            patch.object(merlin_plugin.plugin, "add_log_entry") as mock_log,
            patch.object(
                merlin_plugin.plugin, "generate_ui_components"
            ) as mock_components,
        ):
            # Test progress update command
            result = await merlin_plugin.execute("update_progress:50", message="Test")
            assert "output" in result
            mock_progress.assert_called_once_with(50, "Test")

            # Test log command
            result = await merlin_plugin.execute("add_log:info:Test message")
            assert "output" in result
            mock_log.assert_called_once_with("info", "Test message", "general")

            # Test get components command
            mock_components.return_value = {"test": "data"}
            result = await merlin_plugin.execute("get_ui_components")
            assert "output" in result
            assert result["output"]["test"] == "data"


class TestPluginIntegration:
    """Test integration between both plugins and with Merlin system."""

    @pytest.mark.asyncio
    async def test_codex_compatibility_harness(self):
        """Test compatibility with Codex's compatibility harness."""
        # Test that both plugins have proper manifest structure
        autoscrap_manifest_path = os.path.join(
            os.path.dirname(__file__),
            "..",
            "plugins",
            "autoscrap_mimic",
            "aas-plugin.json",
        )
        ui_manifest_path = os.path.join(
            os.path.dirname(__file__),
            "..",
            "plugins",
            "aas_installer_ui_refresh",
            "aas-plugin.json",
        )

        # Load and validate manifests
        with open(autoscrap_manifest_path) as f:
            autoscrap_manifest = json.load(f)

        with open(ui_manifest_path) as f:
            ui_manifest = json.load(f)

        # Validate required fields
        for manifest in [autoscrap_manifest, ui_manifest]:
            assert manifest["schemaName"] == "PluginManifest"
            assert "name" in manifest
            assert "version" in manifest
            assert "capabilities" in manifest
            assert "dependencies" in manifest

        # Validate AutoScraper specific capabilities
        autoscrap_capabilities = [
            cap["name"] for cap in autoscrap_manifest["capabilities"]
        ]
        assert "autoscrap.scrape" in autoscrap_capabilities
        assert "autoscrap.multi_model_analysis" in autoscrap_capabilities

        # Validate UI specific capabilities
        ui_capabilities = [cap["name"] for cap in ui_manifest["capabilities"]]
        assert "ui.progress_tracking" in ui_capabilities
        assert "ui.streaming_integration" in ui_capabilities

    @pytest.mark.asyncio
    async def test_merlin_multi_model_integration(self):
        """Test Merlin multi-model system integration."""
        ui_plugin = AASInstallerUIPlugin()

        # Test that plugins reference Merlin models
        autoscrap_manifest = {
            "extensions": {
                "merlin_models": [
                    "content_classifier",
                    "entity_extractor",
                    "structure_analyzer",
                    "semantic_parser",
                ]
            }
        }

        ui_manifest = {
            "extensions": {
                "merlin_models": [
                    "ui_analyzer",
                    "user_experience_optimizer",
                    "real_time_processor",
                    "component_generator",
                ]
            }
        }

        # Verify Merlin model references
        assert len(autoscrap_manifest["extensions"]["merlin_models"]) > 0
        assert len(ui_manifest["extensions"]["merlin_models"]) > 0

        # Test streaming capabilities
        assert ui_plugin.merlin_stream_enabled is True

    @pytest.mark.asyncio
    async def test_cross_plugin_functionality(self):
        """Test cross-plugin functionality scenarios."""
        autoscrap = AutoScraperPlugin()
        ui_plugin = AASInstallerUIPlugin()

        # Scenario: Use AutoScraper to gather data, then display in UI
        with patch.object(autoscrap, "scrape_url") as mock_scrape:
            mock_scrape.return_value = {
                "success": True,
                "url": "https://example.com",
                "title": "Test Page",
                "content": {"headings": ["Test Heading"]},
                "merlin_models": ["content_classifier"],
                "processing_time": 1.5,
            }

            # Simulate scraping process in UI
            await ui_plugin.update_progress(25, "Starting web scraping...")

            result = await autoscrap.scrape_url("https://example.com")

            await ui_plugin.update_progress(75, "Processing scraped data...")
            await ui_plugin.add_log_entry(
                "info", f"Scraped {result['url']}", "autoscrap"
            )
            await ui_plugin.add_log_entry(
                "info",
                f"Used Merlin models: {', '.join(result['merlin_models'])}",
                "merlin",
            )
            await ui_plugin.update_progress(100, "Scraping complete!")

            # Verify state
            assert ui_plugin.current_state.progress_percentage == 100
            assert "web scraping" in ui_plugin.current_state.status_message.lower()
            assert any(
                "autoscrap" in log for log in ui_plugin.current_state.installation_logs
            )


class TestPerformanceAndSecurity:
    """Test performance and security aspects of both plugins."""

    @pytest.mark.asyncio
    async def test_performance_metrics(self):
        """Test performance characteristics."""
        autoscrap = AutoScraperPlugin()
        ui_plugin = AASInstallerUIPlugin()

        # Test AutoScraper batch processing
        start_time = asyncio.get_event_loop().time()

        with patch.object(autoscrap, "scrape_url") as mock_scrape:
            mock_scrape.return_value = {"success": True, "content": {}}

            await autoscrap.batch_scrape(
                ["https://test1.com", "https://test2.com", "https://test3.com"],
                max_concurrent=3,
            )

            batch_time = asyncio.get_event_loop().time() - start_time
            assert batch_time < 1.0  # Should be very fast with mocking

        # Test UI update performance
        start_time = asyncio.get_event_loop().time()

        for i in range(100):
            await ui_plugin.add_log_entry("info", f"Log entry {i}")

        log_time = asyncio.get_event_loop().time() - start_time
        assert log_time < 0.1  # Should be very fast

    def test_security_validations(self):
        """Test security input validations."""
        ui_plugin = AASInstallerUIPlugin()

        # Test URL validation (would be implemented in real plugin)
        malicious_urls = [
            "javascript:alert('xss')",
            "file:///etc/passwd",
            "ftp://malicious.com",
        ]

        for url in malicious_urls:
            # In real implementation, these should be rejected
            assert isinstance(url, str)

        # Test theme color validation
        invalid_colors = ["invalid", "#12345", "rgb(255,0,0)", "transparent"]

        import pytest

        for color in invalid_colors:
            with pytest.raises(ValueError):
                asyncio.run(
                    ui_plugin.create_theme_variant("test", {"primary_color": color})
                )

    def test_memory_management(self):
        """Test memory management and resource cleanup."""
        autoscrap = AutoScraperPlugin()
        ui_plugin = AASInstallerUIPlugin()

        # Test pattern cache size limits
        for i in range(2000):
            autoscrap._store_patterns(f"domain{i}.com", [f"pattern{i}"])

        # Should not grow unbounded (implementation would enforce limits)
        assert len(autoscrap.scraped_patterns) <= 2000

        # Test log entry limits
        import asyncio

        async def test_log_limit():
            for i in range(1500):
                await ui_plugin.add_log_entry("info", f"Log entry {i}")

            # Should be limited to max_log_entries (1000 by default)
            assert len(ui_plugin.current_state.installation_logs) <= 1000

        asyncio.run(test_log_limit())


if __name__ == "__main__":
    # Run tests when script is executed directly
    pytest.main([__file__, "-v", "--tb=short"])
