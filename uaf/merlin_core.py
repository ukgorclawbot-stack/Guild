"""Merlin integration layer for the Unified Agent Framework.

Phase 1 goal: provide a stable interface so Merlin can call into the
Unified Agent Orchestrator without changing existing Merlin code. The
implementation is intentionally light to avoid breaking current flows.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .orchestrator import AgentRequest, AgentResult, UnifiedAgentOrchestrator


class MerlinUAFBridge:
    """Adapter that lets Merlin delegate work to the UAF."""

    def __init__(self, orchestrator: Optional[UnifiedAgentOrchestrator] = None):
        self.orchestrator = orchestrator or UnifiedAgentOrchestrator()

    def delegate(
        self,
        task: str,
        context: Optional[Dict[str, Any]] = None,
        agent_type: str = "general",
        thoroughness: str = "medium",
        preferred_agents: Optional[List[str]] = None,
        constraints: Optional[Dict[str, Any]] = None,
    ) -> AgentResult:
        request = AgentRequest(
            task_type=agent_type,
            agent_hint=agent_type,
            description=task,
            context=context or {},
            constraints=constraints or {},
            preferred_agents=preferred_agents,
            thoroughness=thoroughness,
        )
        return self.orchestrator.execute(request)


__all__ = ["MerlinUAFBridge"]
