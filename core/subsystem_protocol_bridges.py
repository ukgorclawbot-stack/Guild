"""
Subsystem Protocol Bridges - Wave 2 Consolidation

Provides adapter/bridge implementations that make existing core/gam and 
core/game_automation subsystems conform to the canonical subsystem_interfaces protocols.

This enables interoperability without requiring immediate refactoring of legacy code.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from datetime import datetime

from core.subsystem_interfaces import (
    DecisionEngine,
    ModelManager,
    GameOrchestrator,
    StrategyOptimizer,
    SafetyGuardian,
    StateAnalyzer,
    IntegrationLayer,
    LearningPipeline,
    GameContext,
    Decision,
    ModelUpdateEvent,
    StrategyEvaluation,
    SafetyViolation,
    AnalysisResult,
    DecisionPhase,
    GameState,
)

# Import actual implementations
from core.game_automation.decision_engine import DecisionEngine as GameAutomationDecisionEngine
from core.game_automation.model_manager import ModelManager as GameAutomationModelManager


# ============================================================================
# Decision Engine Bridge
# ============================================================================


class GameAutomationDecisionBridge(DecisionEngine):
    """Bridges game_automation.DecisionEngine to canonical protocol."""
    
    def __init__(self, wrapped: Optional[GameAutomationDecisionEngine] = None):
        self._engine = wrapped or GameAutomationDecisionEngine()
        self._decision_log: Dict[str, Decision] = {}
    
    def initialize(self, context: Dict[str, Any]) -> None:
        """Initialize engine with context."""
        # Game automation engine doesn't have explicit init, so this is a no-op
        # Could be extended to set configuration if needed
        pass
    
    def decide(self, game_context: GameContext) -> Decision:
        """Make a decision based on current game state."""
        # Convert GameContext to game_automation format
        from core.game_automation.types import GameState as GAGameState, Action
        
        # GameState in game_automation only has confidence and metadata, not task_id
        ga_state = GAGameState(
            confidence=0.8,  # Default confidence
            metadata={**game_context.metadata, "task_id": game_context.task_id}
        )
        
        # Get available actions (simplified - could be extended)
        available_actions = [Action(action_type="default")]
        
        # Make decision using wrapped engine
        ga_decision = self._engine.make_decision(ga_state, available_actions)
        
        # Convert back to canonical Decision format
        decision = Decision(
            decision_id=f"decision-{ga_decision.timestamp.isoformat()}",
            phase=DecisionPhase.SELECTION,
            action=ga_decision.action.action_type,
            confidence=ga_decision.confidence,
            rationale=ga_decision.reasoning,
            alternatives=[],
            metadata={"ga_decision": ga_decision.__dict__},
            timestamp=ga_decision.timestamp
        )
        
        # Store for later retrieval
        self._decision_log[decision.decision_id] = decision
        
        return decision
    
    def get_decision_rationale(self, decision_id: str) -> Dict[str, Any]:
        """Retrieve rationale for a previous decision."""
        decision = self._decision_log.get(decision_id)
        if not decision:
            return {"error": "Decision not found", "decision_id": decision_id}
        
        return {
            "decision_id": decision_id,
            "rationale": decision.rationale,
            "confidence": decision.confidence,
            "action": decision.action,
            "timestamp": decision.timestamp.isoformat(),
            "metadata": decision.metadata
        }


# ============================================================================
# Model Manager Bridge
# ============================================================================


class GameAutomationModelBridge(ModelManager):
    """Bridges game_automation.ModelManager to canonical protocol."""
    
    def __init__(self, wrapped: Optional[GameAutomationModelManager] = None):
        self._manager = wrapped or GameAutomationModelManager()
        self._update_log: List[ModelUpdateEvent] = []
    
    def initialize(self, context: Dict[str, Any]) -> None:
        """Initialize model manager."""
        # No explicit initialization needed for game_automation version
        pass
    
    def load_model(self, model_id: str, version: Optional[str] = None) -> bool:
        """Load or reload a model."""
        # Game automation doesn't have explicit load, but we can track registration
        from core.game_automation.types import ModelMetadata
        
        metadata = ModelMetadata(
            model_id=model_id,
            version=version or "latest",
            tags=[]
        )
        
        self._manager.register_version(metadata)
        
        event = ModelUpdateEvent(
            model_id=model_id,
            event_type="loaded",
            timestamp=datetime.utcnow(),
            metadata={"version": version or "latest"}
        )
        self._update_log.append(event)
        
        return True
    
    def deploy_model(self, model_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """Deploy model with specified configuration."""
        from core.game_automation.types import ModelMetadata
        
        metadata = ModelMetadata(
            model_id=model_id,
            version=config.get("version", "latest"),
            tags=config.get("tags", [])
        )
        
        result = self._manager.deploy_model(
            metadata,
            canary_ratio=config.get("canary_ratio", 0.1)
        )
        
        event = ModelUpdateEvent(
            model_id=model_id,
            event_type="deployed",
            timestamp=datetime.utcnow(),
            metadata=result
        )
        self._update_log.append(event)
        
        return result
    
    def get_model_info(self, model_id: str) -> Dict[str, Any]:
        """Get information about a specific model."""
        # Try to find in version registry
        versions = self._manager.version_registry.get(model_id, {})
        
        if not versions:
            return {"error": "Model not found", "model_id": model_id}
        
        return {
            "model_id": model_id,
            "versions": list(versions.keys()),
            "latest_version": max(versions.keys()) if versions else None,
            "deployment_count": len(self._manager.deployments.get(model_id, {}))
        }
    
    def list_models(self) -> List[str]:
        """List all available models."""
        return list(self._manager.version_registry.keys())
    
    def update_model(self, model_id: str, update_data: Dict[str, Any]) -> bool:
        """Update model with new data/weights."""
        # Simulate update by registering new version
        from core.game_automation.types import ModelMetadata
        
        current_versions = self._manager.version_registry.get(model_id, {})
        new_version = f"v{len(current_versions) + 1}.0.0"
        
        metadata = ModelMetadata(
            model_id=model_id,
            version=new_version,
            tags=update_data.get("tags", ["updated"])
        )
        
        self._manager.register_version(metadata)
        
        event = ModelUpdateEvent(
            model_id=model_id,
            event_type="updated",
            timestamp=datetime.utcnow(),
            metadata={"new_version": new_version}
        )
        self._update_log.append(event)
        
        return True
    
    def get_current_model(self) -> Optional[str]:
        """Get currently active model ID."""
        # Return first deployment or first registered model
        if self._manager.deployments:
            return list(self._manager.deployments.keys())[0]
        if self._manager.version_registry:
            return list(self._manager.version_registry.keys())[0]
        return None
    
    def validate_model(self, model_id: str) -> Dict[str, Any]:
        """Validate model configuration and state."""
        # Check if model exists in registry
        if model_id not in self._manager.version_registry:
            return {
                "valid": False,
                "errors": [f"Model {model_id} not found in registry"],
                "warnings": []
            }
        
        versions = self._manager.version_registry[model_id]
        return {
            "valid": True,
            "errors": [],
            "warnings": [],
            "version_count": len(versions),
            "latest_version": max(versions.keys()) if versions else None
        }


# ============================================================================
# Factory Functions
# ============================================================================


def create_decision_bridge(
    implementation: Optional[GameAutomationDecisionEngine] = None
) -> GameAutomationDecisionBridge:
    """Create a decision engine bridge."""
    return GameAutomationDecisionBridge(implementation)


def create_model_manager_bridge(
    implementation: Optional[GameAutomationModelManager] = None
) -> GameAutomationModelBridge:
    """Create a model manager bridge."""
    return GameAutomationModelBridge(implementation)


# ============================================================================
# Bridge Registry
# ============================================================================


class SubsystemBridgeRegistry:
    """Central registry for subsystem protocol bridges."""
    
    def __init__(self):
        self._decision_engines: Dict[str, DecisionEngine] = {}
        self._model_managers: Dict[str, ModelManager] = {}
    
    def register_decision_engine(self, name: str, engine: DecisionEngine) -> None:
        """Register a decision engine bridge."""
        self._decision_engines[name] = engine
    
    def register_model_manager(self, name: str, manager: ModelManager) -> None:
        """Register a model manager bridge."""
        self._model_managers[name] = manager
    
    def get_decision_engine(self, name: str) -> Optional[DecisionEngine]:
        """Get registered decision engine."""
        return self._decision_engines.get(name)
    
    def get_model_manager(self, name: str) -> Optional[ModelManager]:
        """Get registered model manager."""
        return self._model_managers.get(name)
    
    def list_bridges(self) -> Dict[str, List[str]]:
        """List all registered bridges."""
        return {
            "decision_engines": list(self._decision_engines.keys()),
            "model_managers": list(self._model_managers.keys())
        }


# Global registry instance
_bridge_registry = SubsystemBridgeRegistry()


def get_bridge_registry() -> SubsystemBridgeRegistry:
    """Get the global bridge registry."""
    return _bridge_registry
