"""Compatibility shim for the enhanced plugin system.

The canonical implementation lives in `core/enhanced_plugin_system.py`.

This module remains to avoid breaking older imports that reference
`plugins.enhanced_plugin_system`.
"""

from __future__ import annotations

from core.enhanced_plugin_system import *  # noqa: F403
