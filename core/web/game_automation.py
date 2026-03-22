from typing import Dict, Any, Optional
from fastapi import FastAPI, Request, HTTPException
from loguru import logger
from core.managers import ManagerHub

def register_game_automation_routes(app: FastAPI, hub: ManagerHub):
    async def _dispatch_game_automation(
        command: str, payload: Optional[Dict[str, Any]] = None
    ) -> Any:
        try:
            ipc_bridge = hub.ipc
        except Exception as exc:
            logger.error(f"Web: IPC bridge unavailable for game automation: {exc}")
            raise HTTPException(status_code=503, detail="IPC bridge unavailable")
        try:
            return await ipc_bridge.dispatch_command(command, payload or {})
        except Exception as exc:
            logger.error(f"Web: Game automation command failed: {exc}")
            raise HTTPException(status_code=500, detail=str(exc))

    @app.get("/game_automation/imitation/status")
    async def game_imitation_status():
        return await _dispatch_game_automation("game.imitation.status", {})

    @app.post("/game_automation/imitation/start")
    async def game_imitation_start(request: Request):
        try:
            body = await request.json()
        except Exception:
            body = {}
        if body is not None and not isinstance(body, dict):
            raise HTTPException(status_code=400, detail="Payload must be a JSON object")
        return await _dispatch_game_automation("game.imitation.start", body or {})

    @app.post("/game_automation/imitation/stop")
    async def game_imitation_stop():
        return await _dispatch_game_automation("game.imitation.stop", {})
