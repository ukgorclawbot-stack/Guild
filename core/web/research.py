from typing import Dict, Any, List, Optional
from fastapi import FastAPI, Request, HTTPException
from loguru import logger
from core.managers import ManagerHub

def register_research_routes(app: FastAPI, hub: ManagerHub):
    @app.post("/research")
    async def run_research(request: Request):
        try:
            payload = await request.json()
            query = payload.get("query")
            if not query:
                raise HTTPException(status_code=400, detail="query is required")

            image_paths = payload.get("image_paths") or []
            if isinstance(image_paths, str):
                image_paths = [image_paths]
            code_snippets = payload.get("code_snippets") or []
            if isinstance(code_snippets, str):
                code_snippets = [code_snippets]

            from core.multimodal_research_service import (
                MultiModalResearchService,
                ResearchRequest,
            )

            service = MultiModalResearchService(config=hub.config, db=hub.db)
            request_obj = ResearchRequest(
                query=query,
                include_web_search=bool(payload.get("include_web_search", True)),
                include_code_analysis=bool(payload.get("include_code_analysis", False)),
                image_paths=image_paths or None,
                code_snippets=code_snippets or None,
                max_sources=int(payload.get("max_sources", 3)),
                output_format=payload.get("output_format", "markdown"),
                use_local_vision=bool(payload.get("use_local_vision", False)),
                store_to_knowledge=bool(payload.get("store_to_knowledge", False)),
                metadata=payload.get("metadata") or {},
            )
            result = await service.run(request_obj)
            return {"ok": True, **result.to_dict()}
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Web: Failed to run research: {e}")
            raise HTTPException(status_code=500, detail=str(e))
