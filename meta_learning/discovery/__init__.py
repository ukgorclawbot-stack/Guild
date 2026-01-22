"""
Capability Discovery Engine - Revolutionary system for detecting emergent capabilities
and enabling cross-domain knowledge transfer in meta-learning.

This package implements the core capability discovery functionality that enables
the meta-learning system to:
1. Detect emergent capabilities during strategy synthesis
2. Transfer knowledge across completely different domains
3. Catalog and recommend capabilities for specific tasks
4. Validate capability claims through controlled testing

Components:
- EmergentBehaviorMonitor: Real-time monitoring of synthesis processes
- CrossDomainTransferEngine: Cross-domain knowledge transfer
- CapabilityDiscoveryEngine: Main orchestrator for capability discovery
"""

from .types import (
    CapabilityType,
    BehaviorType,
    ValidationStatus,
    EmergentBehavior,
    Capability,
    DomainPattern,
    TransferableElement,
    TransferResult,
    EvolutionTrack,
    AdaptedStrategy,
    FailurePattern,
    DiscoveredCapability,
    CatalogEntry,
    CapabilityRecommendation,
    ValidationResult,
)

from .behavior_monitor import EmergentBehaviorMonitor
from .transfer_engine import CrossDomainTransferEngine
from .capability_discovery_engine import CapabilityDiscoveryEngine

__all__ = [
    # Enums
    "CapabilityType",
    "BehaviorType",
    "ValidationStatus",
    # Core Types
    "EmergentBehavior",
    "Capability",
    "DomainPattern",
    "TransferableElement",
    "TransferResult",
    "EvolutionTrack",
    # Extended Types
    "AdaptedStrategy",
    "FailurePattern",
    "DiscoveredCapability",
    "CatalogEntry",
    "CapabilityRecommendation",
    "ValidationResult",
    # Components
    "EmergentBehaviorMonitor",
    "CrossDomainTransferEngine",
    "CapabilityDiscoveryEngine",
]

__version__ = "1.0.0"
