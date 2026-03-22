from typing import Dict, Any
from fastapi import FastAPI, HTTPException
from loguru import logger
from core.managers import ManagerHub

def register_hives_routes(app: FastAPI, hub: ManagerHub):
    @app.get("/capabilities/lifecycle-policy")
    async def capabilities_lifecycle_policy_status():
        try:
            return hub.capability_router.get_lifecycle_policy_status()
        except Exception as e:
            logger.error(f"Web: Failed to read lifecycle policy status: {e}")
            raise HTTPException(
                status_code=500, detail="Failed to read lifecycle policy status"
            )

    @app.get("/capabilities/lifecycle-decisions")
    async def capabilities_lifecycle_decisions(limit: int = 50):
        try:
            decisions = hub.capability_router.list_lifecycle_decisions(limit=limit)
            return {"count": len(decisions), "decisions": decisions}
        except Exception as e:
            logger.error(f"Web: Failed to read lifecycle decisions: {e}")
            raise HTTPException(
                status_code=500, detail="Failed to read lifecycle decisions"
            )

    @app.get("/hives/status")
    async def hives_status():
        if not hasattr(hub, "module_registry"):
            return {"modules": [], "count": 0}
        return hub.module_registry.status_all()

    @app.get("/hives/{module_id}/status")
    async def hive_status(module_id: str):
        if not hasattr(hub, "module_registry"):
            return {"error": "module_registry_unavailable", "module_id": module_id}
        return hub.module_registry.status_one(module_id)

    @app.post("/capabilities/invoke")
    async def invoke_capability(payload: Dict[str, Any]):
        try:
            capability = payload.get("capability")
            if not capability:
                raise HTTPException(status_code=400, detail="capability required")
            args = payload.get("args") or {}
            provider = payload.get("provider")
            result = await hub.capability_router.invoke(
                capability, args=args, provider=provider
            )
            return {"ok": True, "result": result}
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Web: Capability invoke failed: {e}")
            raise HTTPException(status_code=500, detail=str(e))
