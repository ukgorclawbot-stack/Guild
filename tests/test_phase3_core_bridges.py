"""
Integration tests for Phase 3.1 Core Protocol Bridges

Tests UnifiedOrchestratorBridge, ManagerHealthStateAnalyzer, and 
HealthProtocolSafetyGuardian implementations.
"""

import pytest
from datetime import datetime
from unittest.mock import Mock

from core.subsystem_protocol_bridges import (
    UnifiedOrchestratorBridge,
    ManagerHealthStateAnalyzer,
    HealthProtocolSafetyGuardian,
    create_game_orchestrator_bridge,
    create_state_analyzer_bridge,
    create_safety_guardian_bridge,
    get_bridge_registry,
)
from core.subsystem_interfaces import (
    GameContext,
    Decision,
    GameState,
    DecisionPhase,
    SafetyLevel,
)
from core.manager_health_protocol import HealthCheckResult, HealthStatus


class TestUnifiedOrchestratorBridge:
    """Tests for UnifiedOrchestratorBridge."""
    
    def test_initialize_game(self):
        """Test game initialization."""
        bridge = UnifiedOrchestratorBridge()
        
        context = bridge.initialize_game(
            task_id="test-task-1",
            config={"max_steps": 10, "environment": {"level": 1}}
        )
        
        assert context.task_id == "test-task-1"
        assert context.state == GameState.INITIAL
        assert context.max_steps == 10
        assert context.environment_state == {"level": 1}
    
    def test_step_execution(self):
        """Test step execution with decision."""
        bridge = UnifiedOrchestratorBridge()
        bridge.initialize_game("test-task-2", {"max_steps": 5})
        
        decision = Decision(
            decision_id="decision-1",
            phase=DecisionPhase.SELECTION,
            action="move_forward",
            confidence=0.8,
            rationale="Best path forward"
        )
        
        new_context, outcome = bridge.step(decision)
        
        assert new_context.current_step == 1
        assert new_context.state == GameState.ACTIVE
        assert outcome["action_executed"] == "move_forward"
        assert outcome["success"] is True
    
    def test_terminal_state_on_max_steps(self):
        """Test reaching terminal state at max steps."""
        bridge = UnifiedOrchestratorBridge()
        bridge.initialize_game("test-task-3", {"max_steps": 2})
        
        decision = Decision(
            decision_id="d1",
            phase=DecisionPhase.SELECTION,
            action="action1",
            confidence=0.9
        )
        
        # Step 1
        context, _ = bridge.step(decision)
        assert context.state == GameState.ACTIVE
        assert context.current_step == 1
        
        # Step 2 (max)
        context, _ = bridge.step(decision)
        assert context.state == GameState.COMPLETED
        assert context.current_step == 2
    
    def test_get_current_context(self):
        """Test retrieving current context."""
        bridge = UnifiedOrchestratorBridge()
        bridge.initialize_game("test-task-4", {})
        
        context = bridge.get_current_context()
        assert context.task_id == "test-task-4"
    
    def test_step_without_initialization_raises(self):
        """Test that stepping without init raises error."""
        bridge = UnifiedOrchestratorBridge()
        decision = Decision("d1", DecisionPhase.SELECTION, "action", 0.8)
        
        with pytest.raises(RuntimeError, match="not initialized"):
            bridge.step(decision)
    
    def test_factory_creation(self):
        """Test factory function creates bridge."""
        bridge = create_game_orchestrator_bridge()
        assert isinstance(bridge, UnifiedOrchestratorBridge)


class TestManagerHealthStateAnalyzer:
    """Tests for ManagerHealthStateAnalyzer."""
    
    def test_analyze_basic_context(self):
        """Test analyzing game context."""
        analyzer = ManagerHealthStateAnalyzer()
        
        context = GameContext(
            task_id="test-analysis-1",
            state=GameState.ACTIVE,
            phase=DecisionPhase.EVALUATION,
            current_step=5,
            max_steps=10
        )
        
        result = analyzer.analyze(context)
        
        assert result.component == "game_state"
        assert result.findings["task_id"] == "test-analysis-1"
        assert result.findings["state"] == "active"
        assert result.findings["progress"] == 0.5
        assert result.confidence == 0.9
    
    def test_analyze_with_hub_managers(self):
        """Test analyzing with hub containing managers."""
        mock_hub = Mock()
        
        # Create mock manager with health_check
        mock_manager = Mock()
        mock_manager.health_check.return_value = HealthCheckResult(
            status=HealthStatus.HEALTHY,
            is_healthy=True,
            message="Manager OK"
        )
        mock_hub.test_manager = mock_manager
        
        analyzer = ManagerHealthStateAnalyzer(hub=mock_hub)
        
        context = GameContext(
            task_id="test-analysis-2",
            state=GameState.ACTIVE,
            phase=DecisionPhase.SELECTION
        )
        
        result = analyzer.analyze(context)
        
        assert "managers" in result.findings
        assert "test_manager" in result.findings["managers"]
        assert result.findings["managers"]["test_manager"]["healthy"] is True
    
    def test_get_insights(self):
        """Test retrieving insights for component."""
        analyzer = ManagerHealthStateAnalyzer()
        
        context = GameContext("task1", GameState.ACTIVE, DecisionPhase.EXPLORATION)
        analyzer.analyze(context)
        
        insights = analyzer.get_insights("game_state")
        
        assert insights["component"] == "game_state"
        assert insights["total_analyses"] == 1
        assert insights["latest"] is not None
        assert insights["avg_confidence"] == 0.9
    
    def test_predict_next_state(self):
        """Test state prediction."""
        analyzer = ManagerHealthStateAnalyzer()
        
        context = GameContext(
            task_id="task-predict",
            state=GameState.ACTIVE,
            phase=DecisionPhase.SELECTION,
            current_step=5,
            max_steps=10
        )
        
        predictions = analyzer.predict_next_state(context, steps_ahead=3)
        
        assert len(predictions) == 3
        assert predictions[0].current_step == 6
        assert predictions[1].current_step == 7
        assert predictions[2].current_step == 8
        assert all(p.metadata.get("predicted") is True for p in predictions)
    
    def test_factory_creation(self):
        """Test factory function creates analyzer."""
        analyzer = create_state_analyzer_bridge()
        assert isinstance(analyzer, ManagerHealthStateAnalyzer)


class TestHealthProtocolSafetyGuardian:
    """Tests for HealthProtocolSafetyGuardian."""
    
    def test_check_safety_no_violations(self):
        """Test safety check with healthy context."""
        guardian = HealthProtocolSafetyGuardian()
        
        context = GameContext(
            task_id="safe-task",
            state=GameState.ACTIVE,
            phase=DecisionPhase.SELECTION,
            current_step=3,
            max_steps=10
        )
        
        violations = guardian.check_safety(context)
        
        assert len(violations) == 0
    
    def test_check_safety_error_state(self):
        """Test safety check detects error state."""
        guardian = HealthProtocolSafetyGuardian()
        
        context = GameContext(
            task_id="error-task",
            state=GameState.ERROR,
            phase=DecisionPhase.SELECTION
        )
        
        violations = guardian.check_safety(context)
        
        assert len(violations) >= 1
        error_violation = [v for v in violations if v.constraint_name == "error_state"][0]
        assert error_violation.severity == "critical"
        assert "ERROR state" in error_violation.message
    
    def test_check_safety_max_steps_exceeded(self):
        """Test safety check detects step limit violation."""
        guardian = HealthProtocolSafetyGuardian()
        
        context = GameContext(
            task_id="exceeded-task",
            state=GameState.ACTIVE,
            phase=DecisionPhase.SELECTION,
            current_step=15,
            max_steps=10
        )
        
        violations = guardian.check_safety(context)
        
        assert len(violations) >= 1
        step_violation = [v for v in violations if v.constraint_name == "max_steps_exceeded"][0]
        assert step_violation.severity == "warning"
        assert "exceeds max" in step_violation.message
    
    def test_check_safety_unhealthy_manager(self):
        """Test safety check detects unhealthy manager."""
        mock_hub = Mock()
        
        # Create unhealthy manager
        unhealthy_manager = Mock()
        unhealthy_manager.health_check.return_value = HealthCheckResult(
            status=HealthStatus.UNHEALTHY,
            is_healthy=False,
            message="Manager failing"
        )
        mock_hub.failing_manager = unhealthy_manager
        
        guardian = HealthProtocolSafetyGuardian(hub=mock_hub)
        
        context = GameContext("task-health", GameState.ACTIVE, DecisionPhase.SELECTION)
        
        violations = guardian.check_safety(context)
        
        health_violations = [v for v in violations if v.constraint_name == "manager_health"]
        assert len(health_violations) >= 1
        assert "unhealthy" in health_violations[0].message.lower()
    
    def test_apply_safety_level(self):
        """Test setting safety level."""
        guardian = HealthProtocolSafetyGuardian()
        
        guardian.apply_safety_level(SafetyLevel.CRITICAL)
        
        report = guardian.get_safety_report()
        assert report["current_level"] == "critical"
    
    def test_get_safety_report(self):
        """Test comprehensive safety report."""
        guardian = HealthProtocolSafetyGuardian()
        
        # Create some violations
        error_context = GameContext("task1", GameState.ERROR, DecisionPhase.SELECTION)
        guardian.check_safety(error_context)
        
        report = guardian.get_safety_report()
        
        assert "current_level" in report
        assert "total_violations" in report
        assert report["total_violations"] >= 1
        assert "violations_by_severity" in report
        assert report["violations_by_severity"]["critical"] >= 1
        assert "recent_violations" in report
    
    def test_factory_creation(self):
        """Test factory function creates guardian."""
        guardian = create_safety_guardian_bridge()
        assert isinstance(guardian, HealthProtocolSafetyGuardian)


class TestBridgeRegistry:
    """Tests for SubsystemBridgeRegistry with Phase 3.1 bridges."""
    
    def test_register_and_retrieve_orchestrator(self):
        """Test registering and retrieving game orchestrator."""
        registry = get_bridge_registry()
        
        orchestrator = create_game_orchestrator_bridge()
        registry.register_game_orchestrator("test_orch", orchestrator)
        
        retrieved = registry.get_game_orchestrator("test_orch")
        assert retrieved is orchestrator
    
    def test_register_and_retrieve_analyzer(self):
        """Test registering and retrieving state analyzer."""
        registry = get_bridge_registry()
        
        analyzer = create_state_analyzer_bridge()
        registry.register_state_analyzer("test_analyzer", analyzer)
        
        retrieved = registry.get_state_analyzer("test_analyzer")
        assert retrieved is analyzer
    
    def test_register_and_retrieve_guardian(self):
        """Test registering and retrieving safety guardian."""
        registry = get_bridge_registry()
        
        guardian = create_safety_guardian_bridge()
        registry.register_safety_guardian("test_guardian", guardian)
        
        retrieved = registry.get_safety_guardian("test_guardian")
        assert retrieved is guardian
    
    def test_list_all_bridges(self):
        """Test listing all registered bridges."""
        registry = get_bridge_registry()
        
        bridges = registry.list_bridges()
        
        assert "decision_engines" in bridges
        assert "model_managers" in bridges
        assert "game_orchestrators" in bridges
        assert "state_analyzers" in bridges
        assert "safety_guardians" in bridges


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
