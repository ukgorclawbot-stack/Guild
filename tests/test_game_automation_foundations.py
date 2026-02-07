from core.game_automation import (
    AgentLifecycle,
    AgentLifecycleState,
    EnvironmentModel,
    GameAutomationOrchestrator,
)


def test_environment_model_extracts_entities():
    model = EnvironmentModel()
    raw_state = {
        "entities": [
            {"entity_id": "player", "entity_type": "player", "hp": 98},
            {"id": "npc_1", "type": "npc", "name": "vendor"},
        ]
    }
    observation = model.update_from_raw_state(raw_state)
    assert observation.entities[0].entity_id == "player"
    assert observation.entities[0].attributes["hp"] == 98
    assert observation.entities[1].entity_type == "npc"


def test_agent_lifecycle_transitions():
    lifecycle = AgentLifecycle("agent-1")
    lifecycle.transition(AgentLifecycleState.READY, reason="init")
    lifecycle.transition(AgentLifecycleState.RUNNING, reason="start")
    lifecycle.transition(AgentLifecycleState.PAUSED, reason="pause")
    lifecycle.transition(AgentLifecycleState.RUNNING, reason="resume")
    lifecycle.transition(AgentLifecycleState.READY, reason="stop")
    assert lifecycle.state == AgentLifecycleState.READY


def test_orchestrator_records_actions_and_observations():
    model = EnvironmentModel()
    orchestrator = GameAutomationOrchestrator(model, max_history=2)
    orchestrator.record_observation({"player": {"hp": 100}})
    orchestrator.record_action("move", {"x": 10, "y": 20})
    assert orchestrator.active_episode is not None
    assert len(orchestrator.active_episode.observations) == 1
    assert len(orchestrator.active_episode.actions) == 1
