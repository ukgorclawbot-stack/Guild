"""Integration components for connecting meta-learning to AAS."""

from .aas_integration_orchestrator import (
    AASIntegrationOrchestrator,
    IntegrationStatus,
    ComponentType,
    AASComponent,
    IntegrationInsight,
    EcosystemState,
)
from .plugin_connector import PluginConnector, PluginConnection
from .insight_translator import InsightTranslator, TranslationResult
from .protocol_compatibility_manager import (
    ProtocolCompatibilityManager,
    CompatibilityReport,
)
from .bidirectional_communication_hub import (
    BidirectionalCommunicationHub,
    CommunicationMessage,
)

__all__ = [
    "AASIntegrationOrchestrator",
    "IntegrationStatus",
    "ComponentType",
    "AASComponent",
    "IntegrationInsight",
    "EcosystemState",
    "PluginConnector",
    "PluginConnection",
    "InsightTranslator",
    "TranslationResult",
    "ProtocolCompatibilityManager",
    "CompatibilityReport",
    "BidirectionalCommunicationHub",
    "CommunicationMessage",
]
