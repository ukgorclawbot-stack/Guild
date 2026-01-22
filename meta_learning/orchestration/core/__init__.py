"""
Core Orchestration Components

This module contains the core components of the Revolutionary Plugin Orchestration System:
- OrchestrationEngine: Central intelligence system
- PluginDiscoveryEngine: Zyte + Mimic integration for repository discovery
- CapabilitySynthesisEngine: Chimera + Meta-Learning integration for strategy synthesis
- PluginCommunicationHub: Guild coordination system
- EvolutionController: Recursive self-improvement system
"""

from .plugin_discovery_engine import PluginDiscoveryEngine
from .capability_synthesis_engine import CapabilitySynthesisEngine
from .plugin_communication_hub import PluginCommunicationHub
from .evolution_controller import EvolutionController

__all__ = [
    "PluginDiscoveryEngine",
    "CapabilitySynthesisEngine",
    "PluginCommunicationHub",
    "EvolutionController",
]
