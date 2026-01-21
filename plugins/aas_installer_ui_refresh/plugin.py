# AAS Installer UI Refresh Plugin for AAS-259
import asyncio
import json
import logging
import time
from typing import Dict, List, Any, Callable
from dataclasses import dataclass, asdict
from enum import Enum

logger = logging.getLogger(__name__)


class UIComponent(Enum):
    """UI component types that can be refreshed."""

    PROGRESS_BAR = "progress_bar"
    STATUS_TEXT = "status_text"
    INSTALLATION_LOG = "installation_log"
    PLUGIN_LIST = "plugin_list"
    CONFIGURATION_PANEL = "configuration_panel"
    ACTION_BUTTONS = "action_buttons"


@dataclass
class UIState:
    """Current state of the installer UI."""

    current_step: str = "initializing"
    progress_percentage: float = 0.0
    status_message: str = "Ready to install"
    active_plugins: List[str] = None
    installation_logs: List[str] = None
    configuration_data: Dict[str, Any] = None
    available_actions: List[str] = None
    timestamp: float = 0.0

    def __post_init__(self):
        if self.active_plugins is None:
            self.active_plugins = []
        if self.installation_logs is None:
            self.installation_logs = []
        if self.configuration_data is None:
            self.configuration_data = {}
        if self.available_actions is None:
            self.available_actions = []
        self.timestamp = time.time()


class AASInstallerUIPlugin:
    """
    Modern UI refresh plugin for AAS Installer with enhanced UX.
    Integrates with Merlin's streaming capabilities for real-time updates.
    """

    def __init__(self):
        self.name = "aas_installer_ui_refresh"
        self.version = "1.0.0"
        self.description = "Modern UI refresh for AAS Installer with enhanced UX and Merlin integration"
        self.current_state = UIState()
        self.ui_callbacks: Dict[UIComponent, List[Callable]] = {}
        self.merlin_stream_enabled = True
        self.theme_config = {
            "primary_color": "#007acc",
            "secondary_color": "#f0f0f0",
            "accent_color": "#ff6b35",
            "background_color": "#ffffff",
            "text_color": "#333333",
            "success_color": "#28a745",
            "error_color": "#dc3545",
            "warning_color": "#ffc107",
        }

    def register_ui_callback(
        self, component: UIComponent, callback: Callable[[UIState], None]
    ) -> None:
        """Register a callback for UI component updates."""
        if component not in self.ui_callbacks:
            self.ui_callbacks[component] = []
        self.ui_callbacks[component].append(callback)
        logger.info(f"Registered callback for {component.value}")

    async def update_progress(self, percentage: float, message: str = None) -> None:
        """Update installation progress with visual feedback."""
        self.current_state.progress_percentage = max(0, min(100, percentage))

        if message:
            self.current_state.status_message = message
        else:
            # Auto-generate progress messages based on percentage
            if percentage < 10:
                self.current_state.status_message = "Starting installation..."
            elif percentage < 25:
                self.current_state.status_message = "Initializing components..."
            elif percentage < 50:
                self.current_state.status_message = "Installing core dependencies..."
            elif percentage < 75:
                self.current_state.status_message = "Configuring plugins..."
            elif percentage < 90:
                self.current_state.status_message = "Finalizing setup..."
            elif percentage < 100:
                self.current_state.status_message = "Almost done..."
            else:
                self.current_state.status_message = "Installation complete!"

        await self._notify_ui_update(UIComponent.PROGRESS_BAR)
        await self._notify_ui_update(UIComponent.STATUS_TEXT)

        # Stream to Merlin if enabled
        if self.merlin_stream_enabled:
            await self._stream_to_merlin(
                "progress_update",
                {
                    "percentage": self.current_state.progress_percentage,
                    "message": self.current_state.status_message,
                },
            )

    async def add_log_entry(
        self, level: str, message: str, category: str = "general"
    ) -> None:
        """Add a log entry with categorization and timestamp."""
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] [{level.upper()}] [{category}] {message}"

        self.current_state.installation_logs.append(log_entry)

        # Keep logs manageable (last 1000 entries)
        if len(self.current_state.installation_logs) > 1000:
            self.current_state.installation_logs = self.current_state.installation_logs[
                -1000:
            ]

        await self._notify_ui_update(UIComponent.INSTALLATION_LOG)

        # Stream critical logs to Merlin
        if level.lower() in ["error", "warning"] and self.merlin_stream_enabled:
            await self._stream_to_merlin(
                "log_entry",
                {
                    "level": level,
                    "message": message,
                    "category": category,
                    "timestamp": timestamp,
                },
            )

    async def update_plugin_status(
        self, plugin_name: str, status: str, details: Dict[str, Any] = None
    ) -> None:
        """Update plugin installation status with detailed information."""
        if (
            status == "installing"
            and plugin_name not in self.current_state.active_plugins
        ):
            self.current_state.active_plugins.append(plugin_name)
        elif status in ["completed", "failed", "skipped"]:
            if plugin_name in self.current_state.active_plugins:
                self.current_state.active_plugins.remove(plugin_name)

        # Store plugin status in configuration
        if "plugins" not in self.current_state.configuration_data:
            self.current_state.configuration_data["plugins"] = {}

        self.current_state.configuration_data["plugins"][plugin_name] = {
            "status": status,
            "timestamp": time.time(),
            "details": details or {},
        }

        await self._notify_ui_update(UIComponent.PLUGIN_LIST)
        await self._notify_ui_update(UIComponent.CONFIGURATION_PANEL)

        # Stream plugin updates to Merlin
        if self.merlin_stream_enabled:
            await self._stream_to_merlin(
                "plugin_update",
                {"plugin": plugin_name, "status": status, "details": details},
            )

    async def update_configuration(
        self, config_data: Dict[str, Any], section: str = "general"
    ) -> None:
        """Update installer configuration with section organization."""
        if section not in self.current_state.configuration_data:
            self.current_state.configuration_data[section] = {}

        self.current_state.configuration_data[section].update(config_data)
        await self._notify_ui_update(UIComponent.CONFIGURATION_PANEL)

    async def set_available_actions(self, actions: List[str]) -> None:
        """Update available actions for the user."""
        self.current_state.available_actions = actions
        await self._notify_ui_update(UIComponent.ACTION_BUTTONS)

    async def create_theme_variant(
        self, theme_name: str, colors: Dict[str, str]
    ) -> Dict[str, str]:
        """Create a new theme variant with validation."""
        # Validate color format
        for color_name, color_value in colors.items():
            if not color_value.startswith("#") or len(color_value) != 7:
                raise ValueError(
                    f"Invalid color format for {color_name}: {color_value}"
                )

        # Create theme variant
        variant = self.theme_config.copy()
        variant.update(colors)

        return variant

    def get_current_theme(self) -> Dict[str, str]:
        """Get the current theme configuration."""
        return self.theme_config.copy()

    def apply_theme(self, theme_data: Dict[str, str]) -> None:
        """Apply a new theme to the UI."""
        self.theme_config.update(theme_data)
        logger.info(f"Applied new theme: {len(theme_data)} colors updated")

    async def generate_ui_components(self) -> Dict[str, Any]:
        """
        Generate UI component definitions with modern design patterns.
        Returns structured data for UI rendering.
        """
        components = {
            "progress_bar": {
                "type": "progress",
                "value": self.current_state.progress_percentage,
                "show_percentage": True,
                "animated": True,
                "color_scheme": {
                    "background": self.theme_config["secondary_color"],
                    "fill": self.theme_config["primary_color"],
                    "text": self.theme_config["text_color"],
                },
            },
            "status_text": {
                "type": "text",
                "content": self.current_state.status_message,
                "style": "heading",
                "color": self.theme_config["text_color"],
                "alignment": "center",
            },
            "installation_log": {
                "type": "log_viewer",
                "entries": self.current_state.installation_logs,
                "max_entries": 500,
                "auto_scroll": True,
                "filter_options": ["all", "error", "warning", "info"],
                "color_coding": {
                    "error": self.theme_config["error_color"],
                    "warning": self.theme_config["warning_color"],
                    "info": self.theme_config["primary_color"],
                },
            },
            "plugin_list": {
                "type": "list",
                "items": self._format_plugin_list(),
                "sortable": True,
                "filterable": True,
                "status_indicators": True,
                "progress_bars": True,
            },
            "configuration_panel": {
                "type": "accordion",
                "sections": self._format_configuration_sections(),
                "collapsible": True,
                "searchable": True,
            },
            "action_buttons": {
                "type": "button_group",
                "buttons": self._format_action_buttons(),
                "layout": "horizontal",
                "responsive": True,
            },
        }

        return components

    async def _notify_ui_update(self, component: UIComponent) -> None:
        """Notify all registered callbacks about UI updates."""
        if component in self.ui_callbacks:
            for callback in self.ui_callbacks[component]:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        await callback(self.current_state)
                    else:
                        callback(self.current_state)
                except Exception as e:
                    logger.error(f"UI callback error for {component.value}: {str(e)}")

    async def _stream_to_merlin(self, event_type: str, data: Dict[str, Any]) -> None:
        """Stream UI updates to Merlin's multi-model system."""
        try:
            # Simulate Merlin streaming - in real implementation, this would
            # connect to Merlin's streaming API for real-time processing
            # Here you would send to Merlin's streaming endpoint
            logger.info(
                f"Merlin stream: {event_type} - {json.dumps(data, default=str)}"
            )

        except Exception as e:
            logger.error(f"Failed to stream to Merlin: {str(e)}")

    def _format_plugin_list(self) -> List[Dict[str, Any]]:
        """Format plugin list for UI display."""
        plugins = []
        plugin_data = self.current_state.configuration_data.get("plugins", {})

        for plugin_name, plugin_info in plugin_data.items():
            status = plugin_info.get("status", "unknown")

            # Determine status display
            if status == "completed":
                status_display = "✅ Installed"
                status_color = self.theme_config["success_color"]
            elif status == "installing":
                status_display = "⏳ Installing"
                status_color = self.theme_config["primary_color"]
            elif status == "failed":
                status_display = "❌ Failed"
                status_color = self.theme_config["error_color"]
            else:
                status_display = "⏸️ Pending"
                status_color = self.theme_config["secondary_color"]

            plugins.append(
                {
                    "name": plugin_name,
                    "status": status_display,
                    "status_color": status_color,
                    "timestamp": plugin_info.get("timestamp", 0),
                    "details": plugin_info.get("details", {}),
                    "is_active": plugin_name in self.current_state.active_plugins,
                }
            )

        return sorted(plugins, key=lambda x: x["timestamp"], reverse=True)

    def _format_configuration_sections(self) -> List[Dict[str, Any]]:
        """Format configuration data into accordion sections."""
        sections = []

        for section_name, section_data in self.current_state.configuration_data.items():
            if section_name == "plugins":
                continue  # Plugins handled separately

            section = {
                "title": section_name.replace("_", " ").title(),
                "content": self._format_config_content(section_data),
                "icon": self._get_section_icon(section_name),
                "expanded": section_name == "general",
            }
            sections.append(section)

        return sections

    def _format_config_content(self, config_data: Any) -> str:
        """Format configuration content for display."""
        if isinstance(config_data, dict):
            content = []
            for key, value in config_data.items():
                content.append(f"{key}: {json.dumps(value, default=str)}")
            return "\n".join(content)
        else:
            return str(config_data)

    def _get_section_icon(self, section_name: str) -> str:
        """Get icon for configuration section."""
        icon_map = {
            "general": "⚙️",
            "network": "🌐",
            "security": "🔒",
            "performance": "⚡",
            "logging": "📝",
            "plugins": "🔌",
        }
        return icon_map.get(section_name, "📁")

    def _format_action_buttons(self) -> List[Dict[str, Any]]:
        """Format action buttons for UI display."""
        buttons = []

        action_config = {
            "install": {
                "text": "Install",
                "color": self.theme_config["primary_color"],
                "primary": True,
            },
            "configure": {
                "text": "Configure",
                "color": self.theme_config["secondary_color"],
                "primary": False,
            },
            "reset": {
                "text": "Reset",
                "color": self.theme_config["warning_color"],
                "primary": False,
            },
            "cancel": {
                "text": "Cancel",
                "color": self.theme_config["error_color"],
                "primary": False,
            },
            "retry": {
                "text": "Retry",
                "color": self.theme_config["primary_color"],
                "primary": True,
            },
            "view_logs": {
                "text": "View Logs",
                "color": self.theme_config["secondary_color"],
                "primary": False,
            },
        }

        for action in self.current_state.available_actions:
            if action in action_config:
                button_config = action_config[action].copy()
                button_config["action"] = action
                button_config["enabled"] = True
                buttons.append(button_config)

        return buttons

    def get_state_export(self) -> Dict[str, Any]:
        """Export current state for serialization."""
        return asdict(self.current_state)

    def import_state(self, state_data: Dict[str, Any]) -> None:
        """Import state from serialized data."""
        try:
            self.current_state = UIState(**state_data)
            logger.info("State imported successfully")
        except Exception as e:
            logger.error(f"Failed to import state: {str(e)}")

    async def create_installation_summary(self) -> Dict[str, Any]:
        """Create a comprehensive installation summary."""
        plugin_data = self.current_state.configuration_data.get("plugins", {})

        total_plugins = len(plugin_data)
        successful_plugins = len(
            [p for p in plugin_data.values() if p.get("status") == "completed"]
        )
        failed_plugins = len(
            [p for p in plugin_data.values() if p.get("status") == "failed"]
        )

        return {
            "installation_time": self.current_state.timestamp,
            "total_steps": len(self.current_state.installation_logs),
            "plugins": {
                "total": total_plugins,
                "successful": successful_plugins,
                "failed": failed_plugins,
                "success_rate": (
                    (successful_plugins / total_plugins * 100)
                    if total_plugins > 0
                    else 0
                ),
            },
            "final_status": self.current_state.status_message,
            "configuration_size": len(str(self.current_state.configuration_data)),
        }

    async def export_theme_package(self) -> Dict[str, Any]:
        """Export theme and UI configuration as a package."""
        return {
            "theme": self.theme_config,
            "ui_components": await self.generate_ui_components(),
            "version": self.version,
            "export_timestamp": time.time(),
            "compatibility": {"merlin_version": "0.1.0+", "aas_version": "2.0.0+"},
        }


def get_plugin():
    """Plugin entry point for AAS plugin system."""
    return AASInstallerUIPlugin()


# Merlin plugin interface compatibility
class MerlinInstallerUIPlugin:
    """Merlin-compatible wrapper for Installer UI."""

    def __init__(self):
        self.plugin = AASInstallerUIPlugin()
        self.name = "aas_installer_ui_refresh"
        self.description = "Modern UI refresh for AAS Installer with enhanced UX"
        self.category = "Interface"

    async def execute(self, query: str, **kwargs):
        """Execute UI command for Merlin."""
        if query.startswith("update_progress:"):
            try:
                percentage = float(query.split(":")[1])
                message = kwargs.get("message")
                await self.plugin.update_progress(percentage, message)
                return {"output": "Progress updated successfully"}
            except Exception as e:
                return {"error": f"Failed to update progress: {str(e)}"}

        elif query.startswith("add_log:"):
            try:
                parts = query.split(":", 2)
                level = parts[1] if len(parts) > 1 else "info"
                message = parts[2] if len(parts) > 2 else "Log message"
                category = kwargs.get("category", "general")
                await self.plugin.add_log_entry(level, message, category)
                return {"output": "Log entry added"}
            except Exception as e:
                return {"error": f"Failed to add log entry: {str(e)}"}

        elif query == "get_ui_components":
            components = await self.plugin.generate_ui_components()
            return {"output": components}

        elif query == "get_summary":
            summary = await self.plugin.create_installation_summary()
            return {"output": summary}

        else:
            return {
                "error": "Unknown command. Use 'update_progress:<value>', 'add_log:<level>:<message>', 'get_ui_components', or 'get_summary'"
            }


def get_merlin_plugin():
    """Merlin plugin entry point."""
    return MerlinInstallerUIPlugin()
