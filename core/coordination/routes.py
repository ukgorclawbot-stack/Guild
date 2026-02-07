"""HTTP routes for coordination features."""

from typing import Any

from fastapi import APIRouter, Body

from core.presets import coordination_bundle, monitoring_bundle

_REQUEST_BODY = Body(...)


def build_coordination_router(hub: Any) -> APIRouter:
    """Create the coordination API router."""
    router = APIRouter(prefix="/coordination", tags=["Coordination"])
    context = coordination_bundle.create_context(
        config=getattr(hub, "config", None), db=getattr(hub, "db", None)
    )

    @router.get("/status")
    async def get_status() -> dict[str, Any]:
        """Return a minimal coordination status payload."""
        return {
            "status": "online",
            "agents": coordination_bundle.list_active_agents(context),
            "open_help_requests": coordination_bundle.list_open_help_requests(context),
        }

    @router.get("/agents")
    async def get_agents() -> dict[str, Any]:
        """Return active agent roster."""
        return {"agents": coordination_bundle.list_active_agents(context)}

    @router.post("/check-in")
    async def check_in(payload: dict = _REQUEST_BODY) -> dict[str, Any]:
        """Register an agent session."""
        session_id = coordination_bundle.check_in(
            context,
            agent_name=payload.get("agent_name", "Unknown"),
            capabilities=payload.get("capabilities"),
            agent_version=payload.get("agent_version"),
        )
        return {"session_id": session_id}

    @router.post("/check-out")
    async def check_out(payload: dict = _REQUEST_BODY) -> dict[str, Any]:
        """Check out an agent session."""
        coordination_bundle.check_out(context, payload.get("session_id", ""))
        return {"ok": True}

    @router.post("/help/request")
    async def request_help(payload: dict = _REQUEST_BODY) -> dict[str, Any]:
        """Request help for a task."""
        request_id = coordination_bundle.request_help(
            context,
            task_id=payload.get("task_id", ""),
            requester_session_id=payload.get("requester_session_id", ""),
            help_type=payload.get("help_type", "general"),
            help_context=payload.get("context", ""),
            urgency=payload.get("urgency", "medium"),
            estimated_time=payload.get("estimated_time"),
        )
        return {"request_id": request_id}

    @router.get("/help/open")
    async def list_open_help() -> dict[str, Any]:
        """List open help requests."""
        return {"requests": coordination_bundle.list_open_help_requests(context)}

    @router.post("/events/emit")
    async def emit_event(payload: dict = _REQUEST_BODY) -> dict[str, Any]:
        """Emit a coordination event to the event bus."""
        event_ctx = monitoring_bundle.create_context(
            service="aas-hub", instance_id=getattr(hub.config, "instance_id", None)
        )
        monitoring_bundle.emit_event(
            event_ctx,
            payload.get("event_type", "coordination.event"),
            payload.get("data", {}),
            source_component="coordination",
            severity=payload.get("severity", "info"),
        )
        return {"ok": True}

    return router
