"""Functional tests for Phase 3.2 Learning Bridges."""

from core.subsystem_protocol_bridges import (
    MetaLearningPipelineBridge,
    StrategyEvaluationBridge,
    create_learning_pipeline_bridge,
    create_strategy_optimizer_bridge,
)
from core.subsystem_interfaces import (
    GameContext,
    Decision,
    GameState,
    DecisionPhase,
    OptimizationObjective,
)

def test_learning_pipeline():
    """Test MetaLearningPipelineBridge."""
    print("=== Testing MetaLearningPipelineBridge ===")
    
    pipeline = create_learning_pipeline_bridge()
    
    # Record experiences
    context = GameContext("learn-task-1", GameState.ACTIVE, DecisionPhase.SELECTION, current_step=1, max_steps=5)
    decision = Decision("d1", DecisionPhase.SELECTION, "action1", 0.8)
    outcome = {"success": True, "reward": 10.0}
    
    pipeline.record_experience(context, decision, outcome)
    
    metrics = pipeline.get_learning_metrics()
    assert metrics["experiences_recorded"] == 1
    print(f"✓ Recorded experience: {metrics['experiences_recorded']} experiences")
    
    # Record more experiences
    for i in range(4):
        context.current_step += 1
        decision = Decision(f"d{i+2}", DecisionPhase.SELECTION, f"action{i+2}", 0.7 + i*0.05)
        outcome = {"success": i % 2 == 0, "reward": 5.0 + i*2}
        pipeline.record_experience(context, decision, outcome)
    
    metrics = pipeline.get_learning_metrics()
    assert metrics["experiences_recorded"] == 5
    print(f"✓ Multiple experiences: {metrics['experiences_recorded']} total")
    
    # Train model
    model_event = pipeline.train()
    assert model_event.event_type == "trained"
    assert model_event.metrics["experience_count"] == 5
    print(f"✓ Training completed: {model_event.model_id}, success_rate={model_event.metrics['success_rate']:.2f}")
    
    # Verify metrics updated
    metrics = pipeline.get_learning_metrics()
    assert metrics["training_iterations"] == 1
    print(f"✓ Training iterations: {metrics['training_iterations']}")
    
    # Train again (should skip with no experiences)
    empty_event = pipeline.train()
    assert empty_event.event_type == "skipped"
    print(f"✓ Empty training skipped: {empty_event.metadata['reason']}")
    
    print()

def test_strategy_optimizer():
    """Test StrategyEvaluationBridge."""
    print("=== Testing StrategyEvaluationBridge ===")
    
    optimizer = create_strategy_optimizer_bridge()
    
    # Evaluate strategy
    context = GameContext("opt-task-1", GameState.ACTIVE, DecisionPhase.EVALUATION, current_step=3, max_steps=10)
    strategy = {
        "id": "strategy-1",
        "complexity": 0.3,
        "confidence": 0.85,
        "required_resources": 50
    }
    
    evaluation = optimizer.evaluate_strategy(strategy, context)
    assert evaluation.strategy_id == "strategy-1"
    assert 0.0 <= evaluation.score <= 1.0
    assert evaluation.constraints_satisfied is True
    print(f"✓ Strategy evaluated: score={evaluation.score:.3f}, satisfied={evaluation.constraints_satisfied}")
    
    # Evaluate infeasible strategy
    bad_strategy = {
        "id": "strategy-2",
        "complexity": 0.8,
        "confidence": 0.4,
        "required_resources": 150  # Too high
    }
    
    bad_eval = optimizer.evaluate_strategy(bad_strategy, context)
    assert bad_eval.constraints_satisfied is False
    assert len(bad_eval.feasibility_issues) > 0
    print(f"✓ Infeasible strategy detected: {len(bad_eval.feasibility_issues)} issues")
    
    # Optimize for objective
    optimized = optimizer.optimize(OptimizationObjective.TIME_EFFICIENCY)
    assert "id" in optimized
    assert "parameters" in optimized
    assert optimized["objective"] == "time_efficiency"
    print(f"✓ Optimization completed: {optimized['id']}, expected_performance={optimized['expected_performance']}")
    
    # Optimize with constraints
    constrained = optimizer.optimize(
        OptimizationObjective.RESOURCE_EFFICIENCY,
        constraints={"max_memory": 1024, "max_cpu": 2}
    )
    assert len(constrained["constraints_applied"]) == 2
    print(f"✓ Constrained optimization: {len(constrained['constraints_applied'])} constraints applied")
    
    # Get Pareto frontier
    frontier = optimizer.get_pareto_frontier()
    assert len(frontier) >= 1  # At least one good strategy
    print(f"✓ Pareto frontier: {len(frontier)} optimal strategies")
    
    print()

def test_learning_integration():
    """Test integration of learning pipeline and strategy optimizer."""
    print("=== Testing Learning Integration ===")
    
    pipeline = create_learning_pipeline_bridge()
    optimizer = create_strategy_optimizer_bridge()
    
    # Simulate learning cycle
    context = GameContext("integration-learn", GameState.ACTIVE, DecisionPhase.SELECTION, max_steps=10)
    
    # Phase 1: Collect experiences with different strategies
    strategies = [
        {"id": "strat-a", "complexity": 0.2, "confidence": 0.9, "required_resources": 30},
        {"id": "strat-b", "complexity": 0.5, "confidence": 0.7, "required_resources": 50},
        {"id": "strat-c", "complexity": 0.8, "confidence": 0.6, "required_resources": 80},
    ]
    
    for i, strategy in enumerate(strategies):
        context.current_step = i + 1
        
        # Evaluate strategy
        evaluation = optimizer.evaluate_strategy(strategy, context)
        
        # Make decision based on strategy
        decision = Decision(
            f"d-{i}",
            DecisionPhase.SELECTION,
            f"action-{strategy['id']}",
            evaluation.score
        )
        
        # Record outcome
        outcome = {
            "success": evaluation.constraints_satisfied,
            "reward": evaluation.score * 100,
            "strategy_id": strategy["id"]
        }
        
        pipeline.record_experience(context, decision, outcome)
        
        print(f"  Step {i+1}: strategy={strategy['id']}, score={evaluation.score:.3f}, reward={outcome['reward']:.1f}")
    
    # Phase 2: Train from experiences
    model_event = pipeline.train()
    print(f"✓ Training: {model_event.metrics['experience_count']} experiences, success_rate={model_event.metrics['success_rate']:.2f}")
    
    # Phase 3: Optimize based on learning
    optimized_strategy = optimizer.optimize(OptimizationObjective.BALANCED)
    print(f"✓ Optimized strategy: {optimized_strategy['id']}, performance={optimized_strategy['expected_performance']}")
    
    # Phase 4: Get best strategies from frontier
    frontier = optimizer.get_pareto_frontier()
    if frontier:
        best = max(frontier, key=lambda e: e.score)
        print(f"✓ Best strategy from frontier: {best.strategy_id}, score={best.score:.3f}")
    
    print()

if __name__ == "__main__":
    try:
        test_learning_pipeline()
        test_strategy_optimizer()
        test_learning_integration()
        
        print("=" * 50)
        print("✅ All Phase 3.2 Bridge Tests Passed!")
        print("=" * 50)
    except AssertionError as e:
        print(f"❌ Test failed: {e}")
        raise
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        raise
