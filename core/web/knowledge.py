from fastapi import FastAPI, HTTPException
from loguru import logger
from core.managers import ManagerHub

def register_knowledge_routes(app: FastAPI, hub: ManagerHub):
    @app.get("/knowledge/memory")
    async def get_shared_memory():
        try:
            from core.knowledge_manager import KnowledgeManager

            km = KnowledgeManager(hub.config, hub.db)
            return {"memory": km.get_shared_memory()}
        except Exception as e:
            logger.error(f"Web: Failed to retrieve shared memory: {e}")
            raise HTTPException(status_code=500, detail=str(e))
