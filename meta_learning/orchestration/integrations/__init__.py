"""
Integration modules for Plugin Orchestration System

This package contains integration wrappers for:
- Zyte API for repository discovery
- Mimic scraper for intelligent analysis
- Chimera synthesizer for strategy creation
- Guild system for coordination
"""

from .zyte_integration import ZyteRepositoryClient
from .mimic_integration import MimicRepositoryAnalyzer
from .chimera_integration import ChimeraStrategySynthesizer
from .guild_integration import GuildCoordinationClient

__all__ = [
    "ZyteRepositoryClient",
    "MimicRepositoryAnalyzer",
    "ChimeraStrategySynthesizer",
    "GuildCoordinationClient",
]
