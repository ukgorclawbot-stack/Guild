"""Simple functional tests for Phase 3.1 bridges (no pytest required)."""

from core.subsystem_protocol_bridges import (
    UnifiedOrchestratorBridge,
    ManagerHealthStateAnalyzer,
    HealthProtocolSafetyGuardian,
    create_game_orchestrator_bridge,
    create_state_analyzer_bridge,
    create_safety_guardian_bridge,
)
from core.subsystem_interfaces import GameContext, Decision, GameState, DecisionPhase, SafetyLevel

def test_orchestrator_bridge():
    """Test UnifiedOrchestratorBridge."""
    print("=== Testing UnifiedOrchestratorBridge ===")
    
    bridge = create_game_orchestrator_bridge()
    context = bridge.initialize_game("test-1", {"max_steps": 5})
    assert context.task_id == "test-1"
    assert context.state == GameState.INITIAL
    print(f"✓ Initialized: {context.task_id}, state={context.state.value}")
    
    decision = Decision("d1", DecisionPhase.SELECTION, "move", 0.8)
    new_context, outcome = bridge.step(decision)
    assert new_context.current_step == 1
    assert outcome["success"] is True
    print(f"✓ Step executed: step={new_context.current_step}, state={new_context.state.value}")
    
    # Test terminal state
    for _ in range(4):  # Execute remaining steps to reach max
        bridge.step(decision)
    final_context = bridge.get_current_context()
    assert final_context.state == GameState.COMPLETED
    print(f"✓ Terminal state reached: {final_context.state.value}")
    
    print()

def test_state_analyzer_bridge():
    """Test ManagerHealthStateAnalyzer."""
    print("=== Testing ManagerHealthStateAnalyzer ===")
    
    analyzer = create_state_analyzer_bridge()
    context = GameContext("test-analysis", GameState.ACTIVE, DecisionPhase.EVALUATION, current_step=5, max_steps=10)
    
    result = analyzer.analyze(context)
    assert result.component == "game_state"
    assert result.findings["progress"] == 0.5
    print(f"✓ Analysis: component={result.component}, confidence={result.confidence}")
    
    predictions = analyzer.predict_next_state(context, steps_ahead=3)
    assert len(predictions) == 3
    assert predictions[0].current_step == 6
    print(f"✓ Predictions: {len(predictions)} states predicted")
    
    insights = analyzer.get_insights("game_state")
    assert insights["total_analyses"] == 1
    print(f"✓ Insights: {insights['total_analyses']} analyses recorded")
    
    print()

def test_safety_guardian_bridge():
    """Test HealthProtocolSafetyGuardian."""
    print("=== Testing HealthProtocolSafetyGuardian ===")
    
    guardian = create_safety_guardian_bridge()
    
    # Test healthy context
    context = GameContext("safe-task", GameState.ACTIVE, DecisionPhase.SELECTION, current_step=3, max_steps=10)
    violations = guardian.check_safety(context)
    assert len(violations) == 0
    print(f"✓ Healthy context: {len(violations)} violations found")
    
    # Test error state detection
    error_context = GameContext("err-task", GameState.ERROR, DecisionPhase.SELECTION)
    error_violations = guardian.check_safety(error_context)
    assert len(error_violations) >= 1
    assert any(v.severity == "critical" for v in error_violations)
    print(f"✓ Error detected: {len(error_violations)} violations (critical severity)")
    
    # Test max steps exceeded
    exceeded_context = GameContext("exceed-task", GameState.ACTIVE, DecisionPhase.SELECTION, current_step=15, max_steps=10)
    exceeded_violations = guardian.check_safety(exceeded_context)
    assert len(exceeded_violations) >= 1
    print(f"✓ Max steps exceeded: {len(exceeded_violations)} violations")
    
    # Test safety level application
    guardian.apply_safety_level(SafetyLevel.CRITICAL)
    report = guardian.get_safety_report()
    assert report["current_level"] == "critical"
    assert report["total_violations"] >= 2  # error + exceeded
    print(f"✓ Safety report: level={report['current_level']}, violations={report['total_violations']}")
    
    print()

def test_bridge_integration():
    """Test integration of all three bridges."""
    print("=== Testing Bridge Integration ===")
    
    # Create all bridges
    orchestrator = create_game_orchestrator_bridge()
    analyzer = create_state_analyzer_bridge()
    guardian = create_safety_guardian_bridge()
    
    # Initialize game
    context = orchestrator.initialize_game("integration-test", {"max_steps": 3})
    
    # Execute coordinated workflow
    for i in range(3):
        # Make decision
        decision = Decision(f"d{i}", DecisionPhase.SELECTION, f"action{i}", 0.8)
        
        # Execute step
        new_context, outcome = orchestrator.step(decision)
        
        # Analyze state
        analysis = analyzer.analyze(new_context)
        assert analysis.findings["task_id"] == "integration-test"
        
        # Check safety
        violations = guardian.check_safety(new_context)
        # Should have no violations for healthy execution
        
        print(f"✓ Step {i+1}: state={new_context.state.value}, violations={len(violations)}")
    
    final_context = orchestrator.get_current_context()
    assert final_context.state == GameState.COMPLETED
    print(f"✓ Workflow completed: {final_context.current_step} steps")
    
    print()

if __name__ == "__main__":
    try:
        test_orchestrator_bridge()
        test_state_analyzer_bridge()
        test_safety_guardian_bridge()
        test_bridge_integration()
        
        print("=" * 50)
        print("✅ All Phase 3.1 Bridge Tests Passed!")
        print("=" * 50)
    except AssertionError as e:
        print(f"❌ Test failed: {e}")
        raise
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        raise
