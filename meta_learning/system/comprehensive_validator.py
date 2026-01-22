"""Comprehensive validation for system-wide integration."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..core.base import BaseComponent


@dataclass
class ValidationReport:
    """Validation report for system integration."""

    timestamp: datetime
    validation_passed: bool
    issues: List[str]
    component_checks: Dict[str, bool]


class ComprehensiveValidator(BaseComponent):
    """Validates system-wide integration and safety."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("comprehensive_validator", config)
        self.strict_mode = self.config.get("strict_mode", False)

    def initialize(self) -> None:
        """Initialize validator."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for ComprehensiveValidator")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate configuration."""
        return True

    def validate_system(self, system_state: Dict[str, Any]) -> ValidationReport:
        """Validate system state and component health."""
        component_checks: Dict[str, bool] = {}
        issues: List[str] = []
        components = system_state.get("components", {})
        for component_id, status in components.items():
            healthy = (
                bool(status.get("operational", True))
                if isinstance(status, dict)
                else True
            )
            component_checks[component_id] = healthy
            if not healthy:
                issues.append(f"component_unhealthy:{component_id}")

        validation_passed = all(component_checks.values()) if component_checks else True
        if self.strict_mode and issues:
            validation_passed = False

        return ValidationReport(
            timestamp=datetime.now(),
            validation_passed=validation_passed,
            issues=issues,
            component_checks=component_checks,
        )

    def get_status(self) -> Dict[str, Any]:
        """Return validator status."""
        return {"strict_mode": self.strict_mode}
