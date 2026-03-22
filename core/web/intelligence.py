from fastapi import FastAPI, HTTPException
from loguru import logger
from core.managers import ManagerHub
import datetime

def register_intelligence_routes(app: FastAPI, hub: ManagerHub):
    @app.get("/intelligence/contextual")
    async def get_contextual_intelligence_api(
        component: str = "web_client", include_opportunities: bool = True
    ):
        """Get contextual intelligence through the shared intelligence service."""
        try:
            from core.intelligence_client import IntelligenceClient

            async with IntelligenceClient(component) as client:
                data = await client.get_contextual_intelligence(include_opportunities)
                return {
                    "success": True,
                    "data": data,
                    "timestamp": datetime.datetime.now().isoformat(),
                }
        except Exception as e:
            logger.error(f"Failed to get contextual intelligence: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/intelligence/recommendations")
    async def get_smart_recommendations_api(
        component: str = "web_client", context: str = None
    ):
        """Get smart recommendations through the shared intelligence service."""
        try:
            from core.intelligence_client import IntelligenceClient

            async with IntelligenceClient(component) as client:
                recommendations = await client.get_smart_recommendations(context)
                return {
                    "success": True,
                    "recommendations": recommendations,
                    "context": context,
                    "count": len(recommendations),
                    "timestamp": datetime.datetime.now().isoformat(),
                }
        except Exception as e:
            logger.error(f"Failed to get recommendations: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/intelligence/optimization")
    async def get_optimization_opportunities_api(component: str = "web_client"):
        """Get optimization opportunities through the shared intelligence service."""
        try:
            from core.intelligence_client import IntelligenceClient

            async with IntelligenceClient(component) as client:
                opportunities = await client.get_optimization_opportunities()
                return {
                    "success": True,
                    "opportunities": opportunities,
                    "count": len(opportunities),
                    "timestamp": datetime.datetime.now().isoformat(),
                }
        except Exception as e:
            logger.error(f"Failed to get optimization opportunities: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/intelligence/task-routing")
    async def request_intelligent_task_routing_api(
        component: str = "web_client",
        requesting_agent: str = "Web User",
        task_id: str = None,
    ):
        """Request intelligent task routing through the shared intelligence service."""
        try:
            from core.intelligence_client import IntelligenceClient

            async with IntelligenceClient(component) as client:
                result = await client.request_intelligent_task_routing(
                    requesting_agent, task_id
                )
                return {
                    "success": True,
                    "data": result,
                    "timestamp": datetime.datetime.now().isoformat(),
                }
        except Exception as e:
            logger.error(f"Failed to request task routing: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/intelligence/health")
    async def get_intelligence_service_health():
        """Check if the shared intelligence service is accessible."""
        try:
            from core.intelligence_client import IntelligenceClient

            async with IntelligenceClient("health_check") as client:
                is_healthy = await client.ping()
                return {
                    "status": "healthy" if is_healthy else "unhealthy",
                    "service_running": is_healthy,
                    "timestamp": datetime.datetime.now().isoformat(),
                }
        except Exception as e:
            logger.error(f"Intelligence service health check failed: {e}")
            return {
                "status": "error",
                "service_running": False,
                "error": str(e),
                "timestamp": datetime.datetime.now().isoformat(),
            }

    @app.get("/intelligence/stats")
    async def get_intelligence_stats_api(component: str = "web_client"):
        """Get statistics from the shared intelligence service."""
        try:
            from core.intelligence_client import IntelligenceClient

            async with IntelligenceClient(component) as client:
                stats = await client.get_stats()
                return {
                    "success": True,
                    "stats": stats,
                    "timestamp": datetime.datetime.now().isoformat(),
                }
        except Exception as e:
            logger.error(f"Failed to get intelligence stats: {e}")
            raise HTTPException(status_code=500, detail=str(e))
