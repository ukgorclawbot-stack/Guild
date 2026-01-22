"""Autonomous optimization manager for recursive cycles."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from ..core.base import BaseComponent


class AutonomousOptimizationManager(BaseComponent):
    """Manages autonomous recursive optimization cycles."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("autonomous_optimization_manager", config)
        self.optimization_interval = self.config.get("optimization_interval", 3600)
        self.continuous_optimization = self.config.get("continuous_optimization", True)
        self.system_level_optimization = self.config.get(
            "system_level_optimization", True
        )

        self.active = False
        self.last_cycle_timestamp: Optional[str] = None
        self.cycle_count = 0

    def initialize(self) -> None:
        """Initialize autonomous manager."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for AutonomousOptimizationManager")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate manager configuration."""
        if self.optimization_interval <= 0:
            self.logger.error("optimization_interval must be > 0")
            return False
        return True

    async def start(self, orchestrator: Any) -> Dict[str, Any]:
        """Start autonomous optimization cycles."""
        self.active = True
        status = await self.run_cycle(orchestrator)
        return {
            "status": "started",
            "active": self.active,
            "last_cycle": self.last_cycle_timestamp,
            "cycle_count": self.cycle_count,
            "latest_status": status,
        }

    async def stop(self) -> Dict[str, Any]:
        """Stop autonomous optimization cycles."""
        self.active = False
        return {
            "status": "stopped",
            "active": self.active,
            "last_cycle": self.last_cycle_timestamp,
            "cycle_count": self.cycle_count,
        }

    async def run_cycle(self, orchestrator: Any) -> Dict[str, Any]:
        """Run a single autonomous optimization cycle."""
        if not self.active and self.continuous_optimization:
            self.active = True
        summary = await orchestrator.run_recursive_cycle()
        self.last_cycle_timestamp = datetime.now().isoformat()
        self.cycle_count += 1
        return summary

    def get_status(self) -> Dict[str, Any]:
        """Return autonomous manager status."""
        return {
            "active": self.active,
            "optimization_interval": self.optimization_interval,
            "cycle_count": self.cycle_count,
            "last_cycle": self.last_cycle_timestamp,
        }
