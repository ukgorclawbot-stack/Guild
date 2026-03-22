from fastapi import FastAPI, Request, HTTPException
from loguru import logger
from core.managers import ManagerHub

def register_chimera_routes(app: FastAPI, hub: ManagerHub):
    @app.get("/chimera/proposals")
    async def list_chimera_proposals(quest_id: str):
        try:
            proposal = await hub.chimera.propose_evolution(quest_id)
            return {"proposals": [proposal] if proposal else []}
        except Exception as e:
            logger.error(f"Web: Failed to get chimera proposals: {e}")
            return {"proposals": []}

    @app.post("/chimera/synthesize")
    async def synthesize_chimera(request: Request):
        try:
            body = await request.json()
            name = body.get("name")
            parents = body.get("parents")
            mode = body.get("mode", "sequential")
            if not name or not parents:
                raise HTTPException(
                    status_code=400, detail="name and parents are required"
                )
            result = await hub.chimera.synthesize_chimera(name, parents, mode)
            return {"ok": True, "result": result}
        except Exception as e:
            logger.error(f"Web: Chimera synthesis failed: {e}")
            raise HTTPException(status_code=500, detail=str(e))
