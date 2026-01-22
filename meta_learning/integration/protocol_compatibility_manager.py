"""Protocol compatibility management for AAS integration."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, Optional

from ..core.base import BaseComponent


@dataclass
class CompatibilityReport:
    """Compatibility report for an AAS component."""

    component_id: str
    compatible: bool
    protocol_version: str
    issues: Dict[str, Any]
    checked_at: datetime


class ProtocolCompatibilityManager(BaseComponent):
    """Ensures protocol compatibility with AAS components."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("protocol_compatibility_manager", config)
        self.supported_versions = self.config.get("supported_versions", ["1.0"])

    def initialize(self) -> None:
        """Initialize compatibility manager."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for ProtocolCompatibilityManager")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate compatibility configuration."""
        if not self.supported_versions:
            self.logger.error("supported_versions must not be empty")
            return False
        return True

    async def validate_component_protocol(
        self, component_info: Dict[str, Any]
    ) -> CompatibilityReport:
        """Validate compatibility for a component."""
        version = component_info.get("protocol_version", "1.0")
        compatible = version in self.supported_versions
        issues = {} if compatible else {"unsupported_version": version}
        return CompatibilityReport(
            component_id=component_info.get("component_id", "unknown"),
            compatible=compatible,
            protocol_version=version,
            issues=issues,
            checked_at=datetime.now(),
        )

    async def translate_message(
        self, message: Dict[str, Any], target_version: str
    ) -> Dict[str, Any]:
        """Translate a message to the target protocol version."""
        translated = dict(message)
        translated["protocol_version"] = target_version
        return translated

    def get_status(self) -> Dict[str, Any]:
        """Return compatibility manager status."""
        return {
            "supported_versions": list(self.supported_versions),
        }
