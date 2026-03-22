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
    StateAnalyzer,
    SafetyGuardian,
    LearningPipeline,
    IntegrationLayer,
    StrategyOptimizer,
    GameContext,
    Decision,
    ModelUpdateEvent,
    StrategyEvaluation,
    SafetyViolation,
    AnalysisResult,
    DecisionPhase,
    GameState,
    SafetyLevel,
    OptimizationObjective,
)

# Import actual implementations
from core.game_automation.decision_engine import DecisionEngine as GameAutomationDecisionEngine
from core.game_automation.model_manager import ModelManager as GameAutomationModelManager
from core.manager_health_protocol import HealthStatus as ProtocolHealthStatus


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
# Phase 3.1: Core Protocol Bridges
# ============================================================================


class UnifiedOrchestratorBridge(GameOrchestrator):
    """Bridges UnifiedOrchestrator to canonical GameOrchestrator protocol."""
    
    def __init__(self, hub: Any = None):
        """Initialize with hub reference for orchestration."""
        self._hub = hub
        self._current_context: Optional[GameContext] = None
        self._execution_history: List[Dict[str, Any]] = []
    
    def initialize_game(self, task_id: str, config: Dict[str, Any]) -> GameContext:
        """Initialize a new game/task orchestration."""
        self._current_context = GameContext(
            task_id=task_id,
            state=GameState.INITIAL,
            phase=DecisionPhase.EXPLORATION,
            max_steps=config.get("max_steps"),
            environment_state=config.get("environment", {}),
            metadata=config
        )
        return self._current_context
    
    def step(self, decision: Decision) -> tuple[GameContext, Dict[str, Any]]:
        """Execute one step with given decision."""
        if not self._current_context:
            raise RuntimeError("Game not initialized - call initialize_game first")
        
        # Update context
        self._current_context.current_step += 1
        self._current_context.phase = decision.phase
        
        # Simulate step execution (in real implementation, would delegate to orchestrator)
        outcome = {
            "decision_id": decision.decision_id,
            "action_executed": decision.action,
            "success": True,
            "reward": decision.confidence * 100,  # Simplified reward
            "timestamp": datetime.utcnow()
        }
        
        # Record execution
        self._execution_history.append({
            "step": self._current_context.current_step,
            "decision": decision,
            "outcome": outcome
        })
        
        # Check for terminal state
        if self._current_context.max_steps and self._current_context.current_step >= self._current_context.max_steps:
            self._current_context.state = GameState.COMPLETED
        else:
            self._current_context.state = GameState.ACTIVE
        
        return self._current_context, outcome
    
    def get_current_context(self) -> GameContext:
        """Get current game context."""
        if not self._current_context:
            raise RuntimeError("No active game context")
        return self._current_context


class ManagerHealthStateAnalyzer(StateAnalyzer):
    """Analyzes state using health protocol from managers."""
    
    def __init__(self, hub: Any = None):
        """Initialize with hub to access managers."""
        self._hub = hub
        self._analysis_cache: Dict[str, AnalysisResult] = {}
    
    def analyze(self, context: GameContext) -> AnalysisResult:
        """Analyze current state by aggregating manager health."""
        findings = {
            "task_id": context.task_id,
            "state": context.state.value,
            "phase": context.phase.value,
            "progress": context.get_progress_ratio(),
            "is_terminal": context.is_terminal(),
            "managers": {}
        }
        
        # Collect health from managers if hub available
        if self._hub and hasattr(self._hub, "__dict__"):
            for attr_name in dir(self._hub):
                attr = getattr(self._hub, attr_name, None)
                if attr and hasattr(attr, "health_check"):
                    try:
                        health = attr.health_check()
                        findings["managers"][attr_name] = {
                            "healthy": health.is_healthy,
                            "status": health.status.value if hasattr(health.status, "value") else str(health.status)
                        }
                    except Exception:
                        pass
        
        result = AnalysisResult(
            analysis_id=f"analysis-{context.task_id}-{context.current_step}",
            component="game_state",
            findings=findings,
            confidence=0.9,
            timestamp=datetime.utcnow()
        )
        
        self._analysis_cache[result.analysis_id] = result
        return result
    
    def get_insights(self, component: str) -> Dict[str, Any]:
        """Get insights for specific component."""
        relevant = [
            a for a in self._analysis_cache.values()
            if a.component == component
        ]
        
        return {
            "component": component,
            "total_analyses": len(relevant),
            "latest": relevant[-1].findings if relevant else None,
            "avg_confidence": sum(a.confidence for a in relevant) / len(relevant) if relevant else 0.0
        }
    
    def predict_next_state(self, context: GameContext, steps_ahead: int = 1) -> List[GameContext]:
        """Predict likely future states (stub implementation)."""
        # Simple prediction: continue current trajectory
        predictions = []
        for i in range(1, steps_ahead + 1):
            predicted = GameContext(
                task_id=context.task_id,
                state=context.state,
                phase=context.phase,
                current_step=context.current_step + i,
                max_steps=context.max_steps,
                elapsed_time_s=context.elapsed_time_s + (i * 10.0),  # Assume 10s per step
                environment_state=context.environment_state.copy(),
                metadata={**context.metadata, "predicted": True},
                timestamp=datetime.utcnow()
            )
            predictions.append(predicted)
        
        return predictions


class HealthProtocolSafetyGuardian(SafetyGuardian):
    """Safety guardian using health protocol violations as safety checks."""
    
    def __init__(self, hub: Any = None):
        """Initialize with hub to access managers."""
        self._hub = hub
        self._safety_level = SafetyLevel.MODERATE
        self._violation_log: List[SafetyViolation] = []
    
    def check_safety(self, context: GameContext) -> List[SafetyViolation]:
        """Check for safety violations in current context."""
        violations = []
        
        # Check terminal error state
        if context.state == GameState.ERROR:
            violations.append(SafetyViolation(
                violation_id=f"violation-error-{context.task_id}",
                constraint_name="error_state",
                severity="critical",
                message="Game context in ERROR state",
                context={"task_id": context.task_id, "phase": context.phase.value},
                timestamp=datetime.utcnow()
            ))
        
        # Check manager health if hub available
        if self._hub and hasattr(self._hub, "__dict__"):
            for attr_name in dir(self._hub):
                attr = getattr(self._hub, attr_name, None)
                if attr and hasattr(attr, "health_check"):
                    try:
                        health = attr.health_check()
                        if not health.is_healthy:
                            severity = "error" if self._safety_level in [SafetyLevel.STRICT, SafetyLevel.CRITICAL] else "warning"
                            violations.append(SafetyViolation(
                                violation_id=f"violation-health-{attr_name}-{context.task_id}",
                                constraint_name="manager_health",
                                severity=severity,
                                message=f"Manager {attr_name} unhealthy: {health.message}",
                                context={"manager": attr_name, "task_id": context.task_id},
                                timestamp=datetime.utcnow()
                            ))
                    except Exception:
                        pass
        
        # Check step limits
        if context.max_steps and context.current_step > context.max_steps:
            violations.append(SafetyViolation(
                violation_id=f"violation-steps-{context.task_id}",
                constraint_name="max_steps_exceeded",
                severity="warning",
                message=f"Step count {context.current_step} exceeds max {context.max_steps}",
                context={"task_id": context.task_id},
                timestamp=datetime.utcnow()
            ))
        
        # Log violations
        self._violation_log.extend(violations)
        
        return violations
    
    def apply_safety_level(self, level: SafetyLevel) -> None:
        """Set safety constraint level."""
        self._safety_level = level
    
    def get_safety_report(self) -> Dict[str, Any]:
        """Get comprehensive safety report."""
        return {
            "current_level": self._safety_level.value,
            "total_violations": len(self._violation_log),
            "violations_by_severity": {
                "critical": sum(1 for v in self._violation_log if v.severity == "critical"),
                "error": sum(1 for v in self._violation_log if v.severity == "error"),
                "warning": sum(1 for v in self._violation_log if v.severity == "warning")
            },
            "recent_violations": [
                {
                    "id": v.violation_id,
                    "constraint": v.constraint_name,
                    "severity": v.severity,
                    "message": v.message
                }
                for v in self._violation_log[-10:]  # Last 10
            ]
        }


# ============================================================================
# Phase 3.2: Learning Protocol Bridges
# ============================================================================


class MetaLearningPipelineBridge(LearningPipeline):
    """Bridges meta_learning system to canonical LearningPipeline protocol."""
    
    def __init__(self):
        """Initialize learning pipeline bridge."""
        self._experience_buffer: List[Dict[str, Any]] = []
        self._learning_metrics: Dict[str, float] = {
            "experiences_recorded": 0,
            "training_iterations": 0,
            "avg_outcome_value": 0.0,
            "learning_rate": 0.01
        }
        self._model_updates: List[ModelUpdateEvent] = []
    
    def record_experience(self, context: GameContext, decision: Decision, outcome: Dict[str, Any]) -> None:
        """Record learning experience."""
        experience = {
            "task_id": context.task_id,
            "step": context.current_step,
            "state": context.state.value,
            "phase": decision.phase.value,
            "action": decision.action,
            "confidence": decision.confidence,
            "outcome": outcome,
            "timestamp": datetime.utcnow()
        }
        
        self._experience_buffer.append(experience)
        self._learning_metrics["experiences_recorded"] += 1
        
        # Update average outcome value
        if "reward" in outcome:
            total_reward = sum(exp["outcome"].get("reward", 0) for exp in self._experience_buffer)
            self._learning_metrics["avg_outcome_value"] = total_reward / len(self._experience_buffer)
    
    def train(self) -> ModelUpdateEvent:
        """Train/update model from recorded experiences."""
        if not self._experience_buffer:
            return ModelUpdateEvent(
                model_id="no_model",
                event_type="skipped",
                timestamp=datetime.utcnow(),
                metadata={"reason": "No experiences to train on"}
            )
        
        # Simulate training (in real implementation, would use meta_learning.core.engine)
        self._learning_metrics["training_iterations"] += 1
        
        # Analyze experiences for patterns
        successful_experiences = [
            exp for exp in self._experience_buffer
            if exp["outcome"].get("success", False)
        ]
        
        success_rate = len(successful_experiences) / len(self._experience_buffer) if self._experience_buffer else 0.0
        
        event = ModelUpdateEvent(
            model_id=f"meta_model_v{self._learning_metrics['training_iterations']}",
            event_type="trained",
            timestamp=datetime.utcnow(),
            metrics={
                "experience_count": len(self._experience_buffer),
                "success_rate": success_rate,
                "avg_confidence": sum(exp["confidence"] for exp in self._experience_buffer) / len(self._experience_buffer),
                "training_iteration": self._learning_metrics["training_iterations"]
            },
            metadata={
                "buffer_size": len(self._experience_buffer),
                "unique_tasks": len(set(exp["task_id"] for exp in self._experience_buffer))
            }
        )
        
        self._model_updates.append(event)
        
        # Clear buffer after training
        self._experience_buffer.clear()
        
        return event
    
    def get_learning_metrics(self) -> Dict[str, float]:
        """Get metrics on learning progress."""
        return self._learning_metrics.copy()


class StrategyEvaluationBridge(StrategyOptimizer):
    """Bridges strategy evaluation to canonical StrategyOptimizer protocol."""
    
    def __init__(self):
        """Initialize strategy optimizer bridge."""
        self._strategy_cache: Dict[str, StrategyEvaluation] = {}
        self._optimization_history: List[Dict[str, Any]] = []
        self._pareto_frontier: List[StrategyEvaluation] = []
    
    def evaluate_strategy(self, strategy: Dict[str, Any], context: GameContext) -> StrategyEvaluation:
        """Evaluate a strategy in given context."""
        strategy_id = strategy.get("id", f"strategy-{len(self._strategy_cache)}")
        
        # Simplified evaluation (in real implementation, would use meta_learning.strategy)
        # Score based on context progress and strategy attributes
        base_score = context.get_progress_ratio() if context.max_steps else 0.5
        
        # Adjust score based on strategy attributes
        complexity = strategy.get("complexity", 0.5)
        confidence = strategy.get("confidence", 0.7)
        
        final_score = (base_score + confidence) / 2 * (1 - complexity * 0.2)
        final_score = max(0.0, min(1.0, final_score))  # Clamp to [0, 1]
        
        # Check constraints
        constraints_satisfied = True
        feasibility_issues = []
        
        if strategy.get("required_resources", 0) > 100:
            constraints_satisfied = False
            feasibility_issues.append("Resource requirements too high")
        
        if context.is_terminal():
            feasibility_issues.append("Context already terminal")
        
        evaluation = StrategyEvaluation(
            strategy_id=strategy_id,
            objective=OptimizationObjective.BALANCED,
            score=final_score,
            metrics={
                "base_score": base_score,
                "confidence": confidence,
                "complexity": complexity,
                "context_progress": context.get_progress_ratio()
            },
            constraints_satisfied=constraints_satisfied,
            feasibility_issues=feasibility_issues,
            timestamp=datetime.utcnow()
        )
        
        self._strategy_cache[strategy_id] = evaluation
        
        # Update Pareto frontier
        self._update_pareto_frontier(evaluation)
        
        return evaluation
    
    def optimize(
        self,
        objective: OptimizationObjective,
        constraints: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Optimize strategy for objective."""
        constraints = constraints or {}
        
        # Simulate optimization (in real implementation, would use meta_learning.synthesis)
        optimized_strategy = {
            "id": f"optimized-{objective.value}-{len(self._optimization_history)}",
            "objective": objective.value,
            "parameters": {
                "learning_rate": 0.01 if objective == OptimizationObjective.TIME_EFFICIENCY else 0.001,
                "batch_size": 32,
                "epochs": 10 if objective == OptimizationObjective.TIME_EFFICIENCY else 50
            },
            "constraints_applied": list(constraints.keys()),
            "expected_performance": 0.85,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        self._optimization_history.append({
            "objective": objective,
            "constraints": constraints,
            "result": optimized_strategy,
            "timestamp": datetime.utcnow()
        })
        
        return optimized_strategy
    
    def get_pareto_frontier(self) -> List[StrategyEvaluation]:
        """Get Pareto optimal strategies."""
        return self._pareto_frontier.copy()
    
    def _update_pareto_frontier(self, evaluation: StrategyEvaluation) -> None:
        """Update Pareto frontier with new evaluation."""
        # Simple Pareto dominance check
        is_dominated = False
        dominated_indices = []
        
        for i, existing in enumerate(self._pareto_frontier):
            # Check if new evaluation dominates existing
            if evaluation.score > existing.score and evaluation.constraints_satisfied:
                dominated_indices.append(i)
            # Check if existing dominates new
            elif existing.score > evaluation.score and not evaluation.constraints_satisfied:
                is_dominated = True
                break
        
        # Remove dominated solutions
        for i in reversed(dominated_indices):
            self._pareto_frontier.pop(i)
        
        # Add new solution if not dominated
        if not is_dominated and evaluation.constraints_satisfied:
            self._pareto_frontier.append(evaluation)
            
            # Keep frontier size reasonable
            if len(self._pareto_frontier) > 10:
                self._pareto_frontier.sort(key=lambda e: e.score, reverse=True)
                self._pareto_frontier = self._pareto_frontier[:10]


# ============================================================================
# Phase 3.3: Integration Layer Bridge
# ============================================================================


class ComponentIntegrationBridge(IntegrationLayer):
    """Bridge wrapping game_automation.integration_layer for IntegrationLayer protocol."""
    
    def __init__(self):
        # Import actual integration layer
        from core.game_automation.integration_layer import IntegrationLayer as GameIntegration
        
        self._integration = GameIntegration()
        self._component_registry: Dict[str, Any] = {}
        self._message_handlers: Dict[str, Any] = {}
        self._event_subscribers: List[Any] = []
    
    def register_component(self, name: str, component: Any) -> None:
        """Register a component for integration."""
        self._component_registry[name] = component
        
        # Also register with underlying integration layer for performance monitoring
        metadata = {
            "type": type(component).__name__,
            "registered_at": datetime.utcnow().isoformat()
        }
        self._integration.register_component(name, metadata)
    
    def get_component(self, name: str) -> Optional[Any]:
        """Get a registered component by name."""
        return self._component_registry.get(name)
    
    def route_message(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Route message to appropriate component handler."""
        msg_type = message.get("type", "unknown")
        target = message.get("target")
        
        if not target:
            return {
                "success": False,
                "error": "No target specified in message",
                "timestamp": datetime.utcnow().isoformat()
            }
        
        # Check if target component exists
        component = self.get_component(target)
        if not component:
            return {
                "success": False,
                "error": f"Component '{target}' not found",
                "timestamp": datetime.utcnow().isoformat()
            }
        
        # Check if component has message handler
        if hasattr(component, "handle_message"):
            try:
                result = component.handle_message(message)
                return {
                    "success": True,
                    "result": result,
                    "target": target,
                    "message_type": msg_type,
                    "timestamp": datetime.utcnow().isoformat()
                }
            except Exception as e:
                return {
                    "success": False,
                    "error": f"Handler error: {str(e)}",
                    "target": target,
                    "timestamp": datetime.utcnow().isoformat()
                }
        
        # Default: return component metadata
        return {
            "success": True,
            "target": target,
            "component_type": type(component).__name__,
            "message": "Component has no handle_message method",
            "timestamp": datetime.utcnow().isoformat()
        }
    
    def broadcast_event(self, event: Dict[str, Any]) -> None:
        """Broadcast event to all registered subscribers."""
        event_type = event.get("type", "unknown")
        event["broadcast_at"] = datetime.utcnow().isoformat()
        
        # Notify all subscribers
        for subscriber in self._event_subscribers:
            if hasattr(subscriber, "handle_event"):
                try:
                    subscriber.handle_event(event)
                except Exception:
                    # Log error but continue broadcasting
                    pass
        
        # Also notify all registered components that have event handlers
        for name, component in self._component_registry.items():
            if hasattr(component, "on_event"):
                try:
                    component.on_event(event)
                except Exception:
                    pass
    
    def subscribe_to_events(self, subscriber: Any) -> None:
        """Add a subscriber to event broadcasts."""
        if subscriber not in self._event_subscribers:
            self._event_subscribers.append(subscriber)
    
    def unsubscribe_from_events(self, subscriber: Any) -> None:
        """Remove a subscriber from event broadcasts."""
        if subscriber in self._event_subscribers:
            self._event_subscribers.remove(subscriber)
    
    def list_components(self) -> List[str]:
        """List all registered component names."""
        return list(self._component_registry.keys())
    
    def get_integration_stats(self) -> Dict[str, Any]:
        """Get statistics about integration layer usage."""
        return {
            "component_count": len(self._component_registry),
            "subscriber_count": len(self._event_subscribers),
            "components": list(self._component_registry.keys()),
            "timestamp": datetime.utcnow().isoformat()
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


def create_game_orchestrator_bridge(hub: Any = None) -> UnifiedOrchestratorBridge:
    """Create a game orchestrator bridge."""
    return UnifiedOrchestratorBridge(hub)


def create_state_analyzer_bridge(hub: Any = None) -> ManagerHealthStateAnalyzer:
    """Create a state analyzer bridge using manager health."""
    return ManagerHealthStateAnalyzer(hub)


def create_safety_guardian_bridge(hub: Any = None) -> HealthProtocolSafetyGuardian:
    """Create a safety guardian bridge using health protocol."""
    return HealthProtocolSafetyGuardian(hub)


def create_learning_pipeline_bridge() -> MetaLearningPipelineBridge:
    """Create a learning pipeline bridge."""
    return MetaLearningPipelineBridge()


def create_strategy_optimizer_bridge() -> StrategyEvaluationBridge:
    """Create a strategy optimizer bridge."""
    return StrategyEvaluationBridge()


def create_integration_layer_bridge() -> ComponentIntegrationBridge:
    """Create an integration layer bridge."""
    return ComponentIntegrationBridge()


# ============================================================================
# Bridge Registry
# ============================================================================


class SubsystemBridgeRegistry:
    """Central registry for subsystem protocol bridges."""
    
    def __init__(self):
        self._decision_engines: Dict[str, DecisionEngine] = {}
        self._model_managers: Dict[str, ModelManager] = {}
        self._game_orchestrators: Dict[str, GameOrchestrator] = {}
        self._state_analyzers: Dict[str, StateAnalyzer] = {}
        self._safety_guardians: Dict[str, SafetyGuardian] = {}
        self._learning_pipelines: Dict[str, LearningPipeline] = {}
        self._strategy_optimizers: Dict[str, StrategyOptimizer] = {}
        self._integration_layers: Dict[str, IntegrationLayer] = {}
    
    def register_decision_engine(self, name: str, engine: DecisionEngine) -> None:
        """Register a decision engine bridge."""
        self._decision_engines[name] = engine
    
    def register_model_manager(self, name: str, manager: ModelManager) -> None:
        """Register a model manager bridge."""
        self._model_managers[name] = manager
    
    def register_game_orchestrator(self, name: str, orchestrator: GameOrchestrator) -> None:
        """Register a game orchestrator bridge."""
        self._game_orchestrators[name] = orchestrator
    
    def register_state_analyzer(self, name: str, analyzer: StateAnalyzer) -> None:
        """Register a state analyzer bridge."""
        self._state_analyzers[name] = analyzer
    
    def register_safety_guardian(self, name: str, guardian: SafetyGuardian) -> None:
        """Register a safety guardian bridge."""
        self._safety_guardians[name] = guardian
    
    def register_learning_pipeline(self, name: str, pipeline: LearningPipeline) -> None:
        """Register a learning pipeline bridge."""
        self._learning_pipelines[name] = pipeline
    
    def register_strategy_optimizer(self, name: str, optimizer: StrategyOptimizer) -> None:
        """Register a strategy optimizer bridge."""
        self._strategy_optimizers[name] = optimizer
    
    def get_decision_engine(self, name: str) -> Optional[DecisionEngine]:
        """Get registered decision engine."""
        return self._decision_engines.get(name)
    
    def get_model_manager(self, name: str) -> Optional[ModelManager]:
        """Get registered model manager."""
        return self._model_managers.get(name)
    
    def get_game_orchestrator(self, name: str) -> Optional[GameOrchestrator]:
        """Get registered game orchestrator."""
        return self._game_orchestrators.get(name)
    
    def get_state_analyzer(self, name: str) -> Optional[StateAnalyzer]:
        """Get registered state analyzer."""
        return self._state_analyzers.get(name)
    
    def get_safety_guardian(self, name: str) -> Optional[SafetyGuardian]:
        """Get registered safety guardian."""
        return self._safety_guardians.get(name)
    
    def get_learning_pipeline(self, name: str) -> Optional[LearningPipeline]:
        """Get registered learning pipeline."""
        return self._learning_pipelines.get(name)
    
    def get_strategy_optimizer(self, name: str) -> Optional[StrategyOptimizer]:
        """Get registered strategy optimizer."""
        return self._strategy_optimizers.get(name)
    
    def register_integration_layer(self, name: str, layer: IntegrationLayer) -> None:
        """Register an integration layer bridge."""
        self._integration_layers[name] = layer
    
    def get_integration_layer(self, name: str) -> Optional[IntegrationLayer]:
        """Get registered integration layer."""
        return self._integration_layers.get(name)
    
    def list_bridges(self) -> Dict[str, List[str]]:
        """List all registered bridges."""
        return {
            "decision_engines": list(self._decision_engines.keys()),
            "model_managers": list(self._model_managers.keys()),
            "game_orchestrators": list(self._game_orchestrators.keys()),
            "state_analyzers": list(self._state_analyzers.keys()),
            "safety_guardians": list(self._safety_guardians.keys()),
            "learning_pipelines": list(self._learning_pipelines.keys()),
            "strategy_optimizers": list(self._strategy_optimizers.keys()),
            "integration_layers": list(self._integration_layers.keys()),
        }


# ============================================================================
# Global Registry and Factories
# ============================================================================

_registry: Optional[SubsystemBridgeRegistry] = None


def get_bridge_registry() -> SubsystemBridgeRegistry:
    """Get the global subsystem bridge registry singleton."""
    global _registry
    if _registry is None:
        _registry = SubsystemBridgeRegistry()
    return _registry


def create_game_orchestrator_bridge(hub: Any = None) -> UnifiedOrchestratorBridge:
    """Factory for UnifiedOrchestratorBridge."""
    return UnifiedOrchestratorBridge(hub=hub)


def create_state_analyzer_bridge(hub: Any = None) -> ManagerHealthStateAnalyzer:
    """Factory for ManagerHealthStateAnalyzer."""
    return ManagerHealthStateAnalyzer(hub=hub)


def create_safety_guardian_bridge(hub: Any = None) -> HealthProtocolSafetyGuardian:
    """Factory for HealthProtocolSafetyGuardian."""
    return HealthProtocolSafetyGuardian(hub=hub)