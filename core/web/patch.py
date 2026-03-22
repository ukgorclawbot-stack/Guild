from typing import Dict, Any
from fastapi import FastAPI, Request, HTTPException
from loguru import logger
from core.managers import ManagerHub

def register_patch_routes(app: FastAPI, hub: ManagerHub):
    @app.post("/patch/apply")
    async def apply_patch(request: Request):
        """Apply a live patch to the system."""
        body = await request.json()
        try:
            result = await hub.patch.apply_patch(body)

            # Broadcast event
            if result["success"] and hub.ws:
                await hub.ws.broadcast(
                    {
                        "event_type": "PATCH_APPLIED",
                        "target": result["target"],
                        "type": result["type"],
                        "timestamp": __import__("datetime").datetime.now().isoformat(),
                    }
                )

            return result
        except Exception as e:
            logger.error(f"Patch application failed: {e}")
            return {"success": False, "error": str(e)}

    @app.get("/patch/status")
    async def patch_status():
        """Get status of live patching system."""
        return hub.patch.get_status()
