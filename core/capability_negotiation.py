"""
Capability Negotiation Protocol - AAS Core

Provides mechanism for Hub and Plugins to negotiate protocol versions and 
capability support during the handshake phase, ensuring forward and reverse compatibility.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Set


class ProtocolStatus(enum.Enum):
    """Status of protocol negotiation."""
    SUCCESS = "success"
    DEGRADED = "degraded"
    FAILED = "failed"
    UNKNOWN = "unknown"


@dataclass
class ProtocolDefinition:
    """Definition of a specific protocol supported by a component."""
    name: str
    version: str
    min_compatible_version: str = "1.0.0"
    features: Set[str] = field(default_factory=set)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class HandshakePayload:
    """Payload exchanged during capability negotiation."""
    component_name: str
    component_version: str
    protocols: List[ProtocolDefinition]
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)


class CapabilityNegotiator:
    """Negotiates capabilities between Hub and a Plugin/Subsystem."""
    
    def __init__(self, hub_protocols: List[ProtocolDefinition]):
        self.hub_protocols = {p.name: p for p in hub_protocols}
        self.negotiated_results: Dict[str, ProtocolStatus] = {}
        self.active_versions: Dict[str, str] = {}

    def negotiate(self, peer_payload: HandshakePayload) -> Dict[str, Any]:
        """
        Negotiate protocols with a peer.
        
        Returns a summary of negotiated versions and any fallback requirements.
        """
        results = {
            "status": ProtocolStatus.SUCCESS.value,
            "peer_name": peer_payload.component_name,
            "negotiated_protocols": {},
            "fallbacks_required": [],
            "warnings": []
        }
        
        peer_protocols = {p.name: p for p in peer_payload.protocols}
        
        # Check mandatory Hub protocols (e.g., 'ipc', 'health')
        mandatory = ["ipc", "health"]
        for proto_name in mandatory:
            if proto_name not in peer_protocols:
                results["status"] = ProtocolStatus.FAILED.value
                results["errors"] = results.get("errors", []) + [f"Peer missing mandatory protocol: {proto_name}"]
        
        for name, hub_proto in self.hub_protocols.items():
            if name not in peer_protocols:
                results["warnings"].append(f"Peer does not support protocol: {name}")
                continue
                
            peer_proto = peer_protocols[name]
            
            # Simple version check (Semantic Versioning assumed)
            if self._is_compatible(hub_proto, peer_proto):
                # Negotiate to the lowest common version to ensure stability (Reverse compatibility)
                negotiated_version = self._get_common_version(hub_proto, peer_proto)
                results["negotiated_protocols"][name] = {
                    "version": negotiated_version,
                    "status": ProtocolStatus.SUCCESS.value
                }
                self.active_versions[name] = negotiated_version
            else:
                results["status"] = ProtocolStatus.DEGRADED.value
                results["fallbacks_required"].append(name)
                results["negotiated_protocols"][name] = {
                    "status": ProtocolStatus.DEGRADED.value,
                    "reason": f"Incompatible versions: Hub={hub_proto.version}, Peer={peer_proto.version}"
                }
                
        return results

    def _is_compatible(self, hub: ProtocolDefinition, peer: ProtocolDefinition) -> bool:
        """Check if hub and peer protocol versions are compatible."""
        # This is a simplified check. In real implementation, use packaging.version
        try:
            from packaging.version import Version
            h_ver = Version(hub.version)
            p_ver = Version(peer.version)
            h_min = Version(hub.min_compatible_version)
            p_min = Version(peer.min_compatible_version)
            
            # Peer must be at least compatible with Hub's min version and vice-versa
            return p_ver >= h_min and h_ver >= p_min
        except ImportError:
            # Fallback to simple string prefix if packaging not available
            return hub.version.split('.')[0] == peer.version.split('.')[0]

    def _get_common_version(self, hub: ProtocolDefinition, peer: ProtocolDefinition) -> str:
        """Get the highest common protocol version."""
        try:
            from packaging.version import Version
            return min(hub.version, peer.version) # Simplified: pick the lower one
        except Exception:
            return hub.version # Fallback
