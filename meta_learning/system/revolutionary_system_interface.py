"""Unified interface for the revolutionary system."""

from __future__ import annotations

from typing import Any, Dict, Optional

from ..core.base import BaseComponent


class RevolutionarySystemInterface(BaseComponent):
    """Provides a unified interface to the meta-learning ecosystem."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("revolutionary_system_interface", config)
        self._orchestrator: Optional[Any] = None

    def initialize(self) -> None:
        """Initialize interface."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for RevolutionarySystemInterface")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate configuration."""
        return True

    def attach_orchestrator(self, orchestrator: Any) -> None:
        """Attach the system orchestrator."""
        self._orchestrator = orchestrator

    async def execute_full_cycle(self) -> Dict[str, Any]:
        """Trigger a full system cycle."""
        if not self._orchestrator:
            return {"status": "orchestrator_not_attached"}
        return await self._orchestrator.execute_complete_system_cycle()

    async def get_system_status(self) -> Dict[str, Any]:
        """Return current system status."""
        if not self._orchestrator:
            return {"status": "orchestrator_not_attached"}
        return await self._orchestrator.get_system_status()
