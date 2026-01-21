"""
AAS Installer UI Refresh Plugin for AAS-259
Modern UI refresh for AAS Installer with enhanced UX and Merlin streaming integration.

This plugin provides:
- Real-time progress tracking with visual feedback
- Dynamic theme customization and variant creation
- Modern UI component generation with responsive design
- Merlin streaming for real-time updates
- Advanced state management with serialization support
"""

from .plugin import (
    AASInstallerUIPlugin,
    get_plugin,
    MerlinInstallerUIPlugin,
    get_merlin_plugin,
)
from .plugin import UIState, UIComponent

__version__ = "1.0.0"
__author__ = "Mimic's Mission - AAS-259"
__description__ = "Modern UI refresh for AAS Installer with enhanced UX and Merlin streaming integration"

__all__ = [
    "AASInstallerUIPlugin",
    "get_plugin",
    "MerlinInstallerUIPlugin",
    "get_merlin_plugin",
    "UIState",
    "UIComponent",
]
