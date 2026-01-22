"""Integration orchestrator for recursive optimization components."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from ..core.base import BaseComponent
from ..discovery import CapabilityDiscoveryEngine
from ..synthesis import StrategySynthesizer
from .recursive_optimizer import RevolutionaryRecursiveOptimizer
from .autonomous_optimization_manager import AutonomousOptimizationManager
from .emergent_behavior_coordinator import EmergentBehaviorCoordinator
from .recursive_system_monitor import RecursiveSystemMonitor


class RecursiveIntegrationOrchestrator(BaseComponent):
    """Coordinates recursive optimization components into a unified system."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("recursive_integration_orchestrator", config)
        self.recursive_optimizer = RevolutionaryRecursiveOptimizer(
            self.config.get("recursive_optimizer", {})
        )
        self.autonomous_manager = AutonomousOptimizationManager(
            self.config.get("autonomous_optimization", {})
        )
        self.emergent_coordinator = EmergentBehaviorCoordinator(
            self.config.get("emergent_behavior", {})
        )
        self.system_monitor = RecursiveSystemMonitor(
            self.config.get("system_monitor", {})
        )

        self.meta_learning_engine: Optional[Any] = None
        self.strategy_synthesizer: Optional[StrategySynthesizer] = None
        self.capability_discovery_engine: Optional[CapabilityDiscoveryEngine] = None
        self.last_cycle_summary: Optional[Dict[str, Any]] = None

    def initialize(self) -> None:
        """Initialize the recursive integration orchestrator."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError(
                "Invalid configuration for RecursiveIntegrationOrchestrator"
            )

        self.recursive_optimizer.initialize()
        self.autonomous_manager.initialize()
        self.emergent_coordinator.initialize()
        self.system_monitor.initialize()

        if self.strategy_synthesizer:
            self.recursive_optimizer.strategy_synthesizer = self.strategy_synthesizer
        if self.capability_discovery_engine:
            self.recursive_optimizer.capability_discovery_engine = (
                self.capability_discovery_engine
            )
        if self.meta_learning_engine:
            self.recursive_optimizer.meta_learning_engine = self.meta_learning_engine

        self._initialized = True

    def validate_config(self) -> bool:
        """Validate orchestrator configuration."""
        return True

    async def start_autonomous_optimization(self) -> Dict[str, Any]:
        """Start autonomous optimization cycles."""
        return await self.autonomous_manager.start(self)

    async def stop_autonomous_optimization(self) -> Dict[str, Any]:
        """Stop autonomous optimization cycles."""
        return await self.autonomous_manager.stop()

    async def run_recursive_cycle(self) -> Dict[str, Any]:
        """Run a full recursive optimization cycle."""
        summary = await self.recursive_optimizer.trigger_recursive_optimization_cycle()
        self.last_cycle_summary = summary
        if summary.get("optimization_result"):
            self.emergent_coordinator.record_cycle(summary)
        return summary

    def connect_components(
        self,
        meta_learning_engine: Optional[Any] = None,
        strategy_synthesizer: Optional[StrategySynthesizer] = None,
        capability_discovery_engine: Optional[CapabilityDiscoveryEngine] = None,
    ) -> None:
        """Attach external components for orchestration."""
        if meta_learning_engine is not None:
            self.meta_learning_engine = meta_learning_engine
            self.recursive_optimizer.meta_learning_engine = meta_learning_engine
        if strategy_synthesizer is not None:
            self.strategy_synthesizer = strategy_synthesizer
            self.recursive_optimizer.strategy_synthesizer = strategy_synthesizer
        if capability_discovery_engine is not None:
            self.capability_discovery_engine = capability_discovery_engine
            self.recursive_optimizer.capability_discovery_engine = (
                capability_discovery_engine
            )

    async def get_system_status(self) -> Dict[str, Any]:
        """Get orchestrated system status."""
        optimizer_status = (
            await self.recursive_optimizer.get_recursive_optimization_status()
        )
        return {
            "timestamp": datetime.now().isoformat(),
            "recursive_optimizer": optimizer_status,
            "autonomous_manager": self.autonomous_manager.get_status(),
            "emergent_behavior": self.emergent_coordinator.get_status(),
            "system_monitor": self.system_monitor.get_status(),
            "last_cycle_summary": self.last_cycle_summary,
        }

    def get_system_status_sync(self) -> Dict[str, Any]:
        """Synchronous wrapper for system status."""
        return {
            "timestamp": datetime.now().isoformat(),
            "recursive_optimizer": {
                "initialized": self.recursive_optimizer._initialized,
                "recursion_depth": self.recursive_optimizer.optimization_state.recursion_depth,
            },
            "autonomous_manager": self.autonomous_manager.get_status(),
            "emergent_behavior": self.emergent_coordinator.get_status(),
            "system_monitor": self.system_monitor.get_status(),
            "last_cycle_summary": self.last_cycle_summary,
        }
