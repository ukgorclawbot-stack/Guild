from fastapi import FastAPI, HTTPException, Request
from loguru import logger
from core.managers import ManagerHub

def register_collaboration_routes(app: FastAPI, hub: ManagerHub):
    @app.get("/collaboration/help/open")
    async def list_open_help():
        try:
            return hub.collaboration.get_open_help_requests()
        except Exception as e:
            logger.error(f"Web: Failed to list help requests: {e}")
            return []

    @app.post("/collaboration/help/{request_id}/accept")
    async def accept_help_request(request_id: str, session_id: str = "human-operator"):
        try:
            success = hub.collaboration.accept_help_request(request_id, session_id)
            return {"ok": success}
        except Exception as e:
            logger.error(f"Web: Failed to accept help request: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/coordination/help/accept")
    async def accept_help(request: Request):
        from core.presets import coordination_bundle

        payload = await request.json()
        coord_ctx = coordination_bundle.create_context(
            config=getattr(hub, "config", None),
            db=getattr(hub, "db", None),
        )
        accepted = coordination_bundle.accept_help(
            coord_ctx,
            request_id=payload.get("request_id", ""),
            helper_session_id=payload.get("helper_session_id", ""),
            response_message=payload.get("response_message"),
        )
        return {"accepted": accepted}

    @app.post("/coordination/help/complete")
    async def complete_help(request: Request):
        from core.presets import coordination_bundle

        payload = await request.json()
        coord_ctx = coordination_bundle.create_context(
            config=getattr(hub, "config", None),
            db=getattr(hub, "db", None),
        )
        completed = coordination_bundle.complete_help(
            coord_ctx,
            request_id=payload.get("request_id", ""),
            outcome=payload.get("outcome", ""),
        )
        return {"completed": completed}
