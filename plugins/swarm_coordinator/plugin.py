"""
Swarm Coordinator - Orchestrates distributed workflows over the mesh.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from loguru import logger


@dataclass
class SwarmState:
    initialized: bool = False


class SwarmCoordinatorPlugin:
    id = "swarm_coordinator"
    version = "0.1.0"
    capabilities = [
        "swarm.workflow.create",
        "swarm.workflow.execute",
        "swarm.workflow.list",
        "swarm.health",
    ]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub
        self.state = SwarmState()

    def commands(self) -> Dict[str, Any]:
        return {
            "swarm.workflow.create": self.create_workflow,
            "swarm.workflow.execute": self.execute_workflow,
            "swarm.workflow.list": self.list_workflows,
            "swarm.health": self.health,
        }

    def health(self) -> Dict[str, Any]:
        return {"ok": True, "plugin": self.id, "initialized": self.state.initialized}

    async def create_workflow(
        self,
        name: str,
        required_capabilities: List[str],
        description: Optional[str] = None,
        execution_strategy: str = "adaptive",
        priority: float = 0.5,
    ) -> Dict[str, Any]:
        orchestrator = self._get_orchestrator()
        if orchestrator is None:
            return {"ok": False, "error": "distributed mesh not available"}
        if not name:
            return {"ok": False, "error": "name is required"}
        if not required_capabilities:
            return {"ok": False, "error": "required_capabilities is required"}

        workflow_id = await orchestrator.create_workflow(
            name=name,
            description=description or f"Workflow for {name}",
            required_capabilities=required_capabilities,
            execution_strategy=execution_strategy,
            priority=priority,
        )
        self.state.initialized = True
        return {"ok": True, "workflow_id": workflow_id}

    async def execute_workflow(
        self,
        workflow_id: str,
    ) -> Dict[str, Any]:
        orchestrator = self._get_orchestrator()
        if orchestrator is None:
            return {"ok": False, "error": "distributed mesh not available"}
        if not workflow_id:
            return {"ok": False, "error": "workflow_id is required"}
        result = await orchestrator.execute_workflow(workflow_id)
        return {"ok": True, "result": result}

    async def list_workflows(self) -> Dict[str, Any]:
        orchestrator = self._get_orchestrator()
        if orchestrator is None:
            return {"ok": False, "error": "distributed mesh not available"}
        workflows = getattr(orchestrator, "active_workflows", {})
        payload = [
            {
                "workflow_id": wf.workflow_id,
                "name": wf.name,
                "description": wf.description,
                "status": wf.status,
            }
            for wf in workflows.values()
        ]
        return {"ok": True, "workflows": payload, "count": len(payload)}

    def _get_orchestrator(self):
        if not self.hub or not hasattr(self.hub, "hive_integration"):
            return None
        integration = getattr(self.hub, "hive_integration", None)
        if integration is None:
            return None
        distributed_mesh = getattr(integration, "distributed_mesh", None)
        if distributed_mesh is None:
            return None
        return getattr(distributed_mesh, "workflow_orchestrator", None)


def register(hub: Optional[Any] = None) -> SwarmCoordinatorPlugin:
    return SwarmCoordinatorPlugin(hub)

