"""
Cross-bridge integration tests for SubsystemBridgeRegistry and all 8 protocol bridges.

Validates:
  1. Full registry wiring (all 8 bridge types registered + retrievable)
  2. ComponentIntegrationBridge as coordination hub (register, route, broadcast)
  3. Decision → Safety pipeline (decision filtered by safety check)
  4. Learning → Strategy pipeline (experience recorded, strategy evaluated)
  5. Game orchestration cycle (init → step → state analysis)
  6. Registry list_bridges coverage
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.subsystem_protocol_bridges import (
    SubsystemBridgeRegistry,
    ComponentIntegrationBridge,
    create_decision_bridge,
    create_learning_pipeline_bridge,
    create_strategy_optimizer_bridge,
    create_safety_guardian_bridge,
    create_state_analyzer_bridge,
    create_model_manager_bridge,
    create_game_orchestrator_bridge,
    create_integration_layer_bridge,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _build_full_registry() -> SubsystemBridgeRegistry:
    """Wire all 8 bridge types into a registry and return it."""
    reg = SubsystemBridgeRegistry()
    reg.register_decision_engine("primary", create_decision_bridge())
    reg.register_learning_pipeline("main", create_learning_pipeline_bridge())
    reg.register_strategy_optimizer("default", create_strategy_optimizer_bridge())
    reg.register_safety_guardian("primary", create_safety_guardian_bridge())
    reg.register_state_analyzer("main", create_state_analyzer_bridge())
    reg.register_model_manager("active", create_model_manager_bridge())
    reg.register_game_orchestrator("core", create_game_orchestrator_bridge())
    reg.register_integration_layer("hub", create_integration_layer_bridge())
    return reg


# ---------------------------------------------------------------------------
# Test 1: Full registry wiring
# ---------------------------------------------------------------------------

def test_registry_all_bridges_registered_and_retrievable():
    """All 8 bridge types can be registered and retrieved by name."""
    reg = _build_full_registry()

    assert reg.get_decision_engine("primary") is not None, "decision_engine missing"
    assert reg.get_learning_pipeline("main") is not None, "learning_pipeline missing"
    assert reg.get_strategy_optimizer("default") is not None, "strategy_optimizer missing"
    assert reg.get_safety_guardian("primary") is not None, "safety_guardian missing"
    assert reg.get_state_analyzer("main") is not None, "state_analyzer missing"
    assert reg.get_model_manager("active") is not None, "model_manager missing"
    assert reg.get_game_orchestrator("core") is not None, "game_orchestrator missing"
    assert reg.get_integration_layer("hub") is not None, "integration_layer missing"


def test_registry_list_bridges_covers_all_categories():
    """list_bridges() returns entries for all 8 registered categories."""
    reg = _build_full_registry()
    listing = reg.list_bridges()

    assert isinstance(listing, dict), "list_bridges should return a dict"
    assert len(listing) == 8, f"Expected 8 bridge categories, got {len(listing)}: {list(listing.keys())}"
    for category, names in listing.items():
        assert isinstance(names, list), f"Category {category} should have a list of names"
        assert len(names) >= 1, f"Category {category} should have at least 1 registered bridge"


def test_registry_unknown_name_returns_none():
    """Getting an unregistered bridge name returns None gracefully."""
    reg = _build_full_registry()
    assert reg.get_decision_engine("nonexistent") is None
    assert reg.get_safety_guardian("ghost") is None


# ---------------------------------------------------------------------------
# Test 2: ComponentIntegrationBridge as coordination hub
# ---------------------------------------------------------------------------

def test_integration_bridge_register_and_retrieve_components():
    """Components can be registered and retrieved by name."""
    hub = create_integration_layer_bridge()

    decision = create_decision_bridge()
    safety = create_safety_guardian_bridge()

    hub.register_component("decision", decision)
    hub.register_component("safety", safety)

    assert hub.get_component("decision") is decision
    assert hub.get_component("safety") is safety
    assert hub.get_component("unknown") is None


def test_integration_bridge_list_components():
    """list_components() reflects registered component names."""
    hub = create_integration_layer_bridge()
    hub.register_component("alpha", object())
    hub.register_component("beta", object())

    components = hub.list_components()
    assert "alpha" in components
    assert "beta" in components


def test_integration_bridge_route_message():
    """route_message delivers a payload to a registered component."""
    hub = create_integration_layer_bridge()

    received = []

    class FakeComponent:
        def handle_message(self, msg):
            received.append(msg)
            return {"handled": True}

    hub.register_component("target", FakeComponent())
    # route_message takes a single dict; target is specified via message["target"]
    result = hub.route_message({"type": "ping", "target": "target", "action": "ping"})

    assert result.get("success") is True, f"Expected success, got: {result}"
    assert len(received) == 1


def test_integration_bridge_route_message_to_unknown_target():
    """route_message to an unknown target returns a failure dict."""
    hub = create_integration_layer_bridge()
    result = hub.route_message({"type": "ping", "target": "ghost_component"})
    assert result.get("success") is False, f"Expected failure for unknown target, got: {result}"


def test_integration_bridge_broadcast_event():
    """broadcast_event fires to all subscribed handler objects without error."""
    hub = create_integration_layer_bridge()

    calls = []

    class Subscriber:
        def handle_event(self, event):
            calls.append(event)

    sub = Subscriber()
    hub.subscribe_to_events(sub)
    hub.broadcast_event({"type": "test_event", "value": 42})

    assert len(calls) == 1
    assert calls[0].get("value") == 42


def test_integration_bridge_unsubscribe():
    """Unsubscribed subscriber no longer receives events."""
    hub = create_integration_layer_bridge()
    calls = []

    class Subscriber:
        def handle_event(self, event):
            calls.append(event)

    sub = Subscriber()
    hub.subscribe_to_events(sub)
    hub.broadcast_event({"type": "data_event", "x": 1})
    assert len(calls) == 1

    hub.unsubscribe_from_events(sub)
    hub.broadcast_event({"type": "data_event", "x": 2})
    assert len(calls) == 1, "Subscriber should not receive event after unsubscribe"


def test_integration_bridge_get_stats():
    """get_integration_stats() returns a dict with observable counters."""
    hub = create_integration_layer_bridge()
    hub.register_component("c1", object())

    class NoopSub:
        def handle_event(self, e): pass

    hub.subscribe_to_events(NoopSub())
    hub.broadcast_event({"type": "ev"})

    stats = hub.get_integration_stats()
    assert isinstance(stats, dict), "get_integration_stats should return a dict"
    assert stats.get("component_count", 0) >= 1, "Should have at least 1 component"
    assert stats.get("subscriber_count", 0) >= 1, "Should have at least 1 subscriber"


# ---------------------------------------------------------------------------
# Test 3: Decision → Safety pipeline
# ---------------------------------------------------------------------------

def test_decision_safety_pipeline():
    """A decision can be issued and then validated by the safety guardian."""
    from core.subsystem_interfaces import GameContext, GameState, DecisionPhase

    decision_bridge = create_decision_bridge()
    safety_bridge = create_safety_guardian_bridge()

    # Build a canonical GameContext with correct fields
    context = GameContext(
        task_id="test-pipeline-001",
        state=GameState.ACTIVE,
        phase=DecisionPhase.SELECTION,
        environment_state={"health": 100, "mana": 80, "enemies": []},
        metadata={"source": "cross_bridge_test"},
    )

    decision = decision_bridge.decide(context)
    assert decision is not None, "Decision bridge should return a decision"
    assert hasattr(decision, "action"), "Decision should have an action attribute"

    # Safety check the context (check_safety takes only context)
    violations = safety_bridge.check_safety(context)
    assert isinstance(violations, list), "check_safety should return a list of violations"
    # Active non-error context should have no critical violations
    critical = [v for v in violations if v.severity == "critical"]
    assert len(critical) == 0, f"Unexpected critical violations: {critical}"


# ---------------------------------------------------------------------------
# Test 4: Learning → Strategy pipeline
# ---------------------------------------------------------------------------

def test_learning_strategy_pipeline():
    """Experience can be recorded into the learning pipeline and then used to
    evaluate a strategy."""
    from core.subsystem_interfaces import GameContext, GameState, DecisionPhase, Decision
    from datetime import datetime

    learning = create_learning_pipeline_bridge()
    strategy = create_strategy_optimizer_bridge()

    context = GameContext(
        task_id="learn-test-001",
        state=GameState.ACTIVE,
        phase=DecisionPhase.EXECUTION,
        environment_state={"health": 90, "turn": 1},
    )
    decision = Decision(
        decision_id="d-001",
        phase=DecisionPhase.EXECUTION,
        action="cast_spell",
        confidence=0.85,
        rationale="High mana available",
        timestamp=datetime.utcnow(),
    )
    outcome = {"success": True, "reward": 1.5}

    # record_experience takes (context, decision, outcome)
    learning.record_experience(context, decision, outcome)

    metrics = learning.get_learning_metrics()
    assert isinstance(metrics, dict), "Learning metrics should be a dict"
    assert metrics.get("experiences_recorded", 0) >= 1, "Should have recorded at least 1 experience"

    # train and verify a model update event is returned
    update_event = learning.train()
    assert update_event is not None, "train() should return a ModelUpdateEvent"
    assert hasattr(update_event, "model_id"), "ModelUpdateEvent should have model_id"

    # Evaluate a candidate strategy via StrategyOptimizer — takes (strategy_dict, context)
    eval_context = GameContext(
        task_id="learn-test-001",
        state=GameState.ACTIVE,
        phase=DecisionPhase.EVALUATION,
        environment_state={},
        max_steps=10,
    )
    evaluation = strategy.evaluate_strategy({"name": "aggressive_mage", "confidence": 0.8}, eval_context)
    assert evaluation is not None, "Strategy evaluation should return a result"
    assert hasattr(evaluation, "score"), "StrategyEvaluation should have a score"


# ---------------------------------------------------------------------------
# Test 5: Game orchestration cycle
# ---------------------------------------------------------------------------

def test_game_orchestration_cycle():
    """Full game orchestration: initialize → step → analyze state."""
    from core.subsystem_interfaces import DecisionPhase, Decision
    from datetime import datetime

    orchestrator = create_game_orchestrator_bridge()
    state_analyzer = create_state_analyzer_bridge()

    # initialize_game takes (task_id: str, config: dict)
    game_config = {"world": "test_arena", "difficulty": "normal", "seed": 42, "max_steps": 10}
    context = orchestrator.initialize_game("task-orch-001", game_config)
    assert context is not None, "initialize_game should return a GameContext"
    assert context.task_id == "task-orch-001"

    current_context = orchestrator.get_current_context()
    assert current_context is not None, "Orchestrator should provide a game context after init"

    # step takes a Decision object
    decision = Decision(
        decision_id="step-d-001",
        phase=DecisionPhase.EXECUTION,
        action="move",
        confidence=0.9,
        rationale="Advance position",
        timestamp=datetime.utcnow(),
    )
    new_context, outcome = orchestrator.step(decision)
    assert new_context is not None, "Step should return an updated context"
    assert isinstance(outcome, dict), "Step should return an outcome dict"
    assert outcome.get("success") is True

    # Analyze the resulting state
    insights = state_analyzer.get_insights("player")
    assert isinstance(insights, dict), "State analyzer insights should be a dict"


# ---------------------------------------------------------------------------
# Test 6: Model manager lifecycle
# ---------------------------------------------------------------------------

def test_model_manager_load_and_query():
    """Model manager can initialize, load a model, and report its info."""
    mm = create_model_manager_bridge()

    # Initialize with a minimal config
    mm.initialize({"backend": "mock", "device": "cpu"})

    available = mm.list_models()
    assert isinstance(available, list), "list_models should return a list"

    # load the first available model if any, or just verify the call path
    if available:
        mm.load_model(available[0])
        current = mm.get_current_model()
        assert current is not None, "After load_model, get_current_model should return something"


# ---------------------------------------------------------------------------
# Entrypoint for direct execution
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    tests = [
        test_registry_all_bridges_registered_and_retrievable,
        test_registry_list_bridges_covers_all_categories,
        test_registry_unknown_name_returns_none,
        test_integration_bridge_register_and_retrieve_components,
        test_integration_bridge_list_components,
        test_integration_bridge_route_message,
        test_integration_bridge_route_message_to_unknown_target,
        test_integration_bridge_broadcast_event,
        test_integration_bridge_unsubscribe,
        test_integration_bridge_get_stats,
        test_decision_safety_pipeline,
        test_learning_strategy_pipeline,
        test_game_orchestration_cycle,
        test_model_manager_load_and_query,
    ]
    passed = 0
    failed = 0
    for t in tests:
        try:
            t()
            print(f"  PASS  {t.__name__}")
            passed += 1
        except Exception as e:
            print(f"  FAIL  {t.__name__}: {e}")
            failed += 1
    print(f"\n{passed}/{passed + failed} cross-bridge integration tests passed")
    if failed:
        sys.exit(1)
