from typing import Dict, Any, List, Optional
from fastapi import FastAPI, Request, HTTPException
from loguru import logger
from core.managers import ManagerHub

def register_code_routes(app: FastAPI, hub: ManagerHub):
    @app.post("/code/analyze")
    async def analyze_codebase(request: Request):
        """Analyze the entire codebase for code-aware completions."""
        try:
            from core.code_intelligence import CodeIntelligence

            body = await request.json()

            root_path = body.get("root_path", ".")
            force_refresh = body.get("force_refresh", False)

            code_intel = CodeIntelligence(hub.config, hub.db)
            results = code_intel.analyze_codebase(root_path, force_refresh)

            return {"success": True, "analysis_results": results}
        except Exception as e:
            logger.error(f"Web: Failed to analyze codebase: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/code/completions")
    async def get_code_completions(request: Request):
        """Get intelligent code completions based on query and context."""
        try:
            from core.code_intelligence import CodeIntelligence, WorkspaceContext

            body = await request.json()

            query = body.get("query")
            limit = body.get("limit", 5)
            context_data = body.get("context", {})

            if not query:
                raise HTTPException(status_code=400, detail="query is required")

            # Build workspace context
            context = WorkspaceContext(
                current_file=context_data.get("current_file"),
                open_files=context_data.get("open_files", []),
                recent_changes=context_data.get("recent_changes", []),
                git_branch=context_data.get("git_branch"),
                git_status=context_data.get("git_status", {}),
                cursor_position=context_data.get("cursor_position"),
                selected_text=context_data.get("selected_text"),
            )

            code_intel = CodeIntelligence(hub.config, hub.db)
            completions = code_intel.get_code_completions(query, context, limit)

            return {
                "query": query,
                "completions": completions,
                "context": {
                    "current_file": context.current_file,
                    "git_branch": context.git_branch,
                    "recent_changes": len(context.recent_changes),
                },
            }
        except Exception as e:
            logger.error(f"Web: Failed to get code completions: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/code/summary")
    async def get_codebase_summary():
        """Get comprehensive summary of the analyzed codebase."""
        try:
            from core.code_intelligence import CodeIntelligence

            code_intel = CodeIntelligence(hub.config, hub.db)
            summary = code_intel.get_codebase_summary()

            return summary
        except Exception as e:
            logger.error(f"Web: Failed to get codebase summary: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/code/search")
    async def search_code(request: Request):
        """Search code with various filters."""
        try:
            from core.code_intelligence import CodeIntelligence

            body = await request.json()

            query = body.get("query")
            file_type = body.get("file_type")
            symbol_type = body.get("symbol_type")
            limit = body.get("limit", 10)

            if not query:
                raise HTTPException(status_code=400, detail="query is required")

            code_intel = CodeIntelligence(hub.config, hub.db)
            results = code_intel.search_code(query, file_type, symbol_type, limit)

            return {
                "query": query,
                "results": results,
                "filters": {"file_type": file_type, "symbol_type": symbol_type},
                "count": len(results),
            }
        except Exception as e:
            logger.error(f"Web: Failed to search code: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/code/context")
    async def get_workspace_context():
        """Get current workspace context for code-aware completions."""
        try:
            from core.code_intelligence import CodeIntelligence

            code_intel = CodeIntelligence(hub.config, hub.db)
            context = code_intel.get_workspace_context()

            return {
                "git_branch": context.git_branch,
                "git_status": context.git_status,
                "recent_changes": context.recent_changes,
                "open_files": context.open_files,
                "current_file": context.current_file,
            }
        except Exception as e:
            logger.error(f"Web: Failed to get workspace context: {e}")
            raise HTTPException(status_code=500, detail=str(e))
