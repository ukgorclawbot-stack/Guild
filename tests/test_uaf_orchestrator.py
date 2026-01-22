from uaf.orchestrator import AgentRequest, AgentResult, UnifiedAgentOrchestrator


def test_stub_execution_returns_ok():
    orchestrator = UnifiedAgentOrchestrator(enable_lmstudio=False)
    request = AgentRequest(task_type="general", description="do something")
    result = orchestrator.execute(request)

    assert result.ok
    assert orchestrator.metrics["requests"] == 1
    assert orchestrator.metrics["failures"] == 0
    assert len(orchestrator.metrics["latency_ms"]) == 1


def test_custom_delegate_is_used():
    def delegate(req: AgentRequest) -> AgentResult:
        return AgentResult(ok=True, output={"used": "custom"}, elapsed_ms=1.0)

    orchestrator = UnifiedAgentOrchestrator(delegates=[delegate], enable_lmstudio=False)
    request = AgentRequest(task_type="general", description="do something")
    result = orchestrator.execute(request)

    assert result.ok
    assert result.output.get("used") == "custom"
