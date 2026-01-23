from uaf.merlin_core import MerlinUAFBridge
from uaf.orchestrator import AgentResult, UnifiedAgentOrchestrator


def test_merlin_bridge_delegates_with_agent_type():
    used = {}

    def delegate(req):
        used["task_type"] = req.task_type
        used["agent_hint"] = req.agent_hint
        return AgentResult(ok=True, output={"delegate": "custom"}, elapsed_ms=0.0)

    orch = UnifiedAgentOrchestrator(
        delegates=[delegate], enable_lmstudio=False, enable_opencode=False
    )
    bridge = MerlinUAFBridge(orchestrator=orch)

    result = bridge.delegate(
        task="Test task",
        agent_type="code",
        thoroughness="high",
        preferred_agents=["local"],
        constraints={"max_cost": 1.0},
    )

    assert result.ok
    assert used["task_type"] == "code"
    assert used["agent_hint"] == "code"
