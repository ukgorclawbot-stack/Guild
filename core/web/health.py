import os
import asyncio
from fastapi import FastAPI, Request, HTTPException
from loguru import logger
from core.managers import ManagerHub

def register_health_routes(app: FastAPI, hub: ManagerHub):
    @app.get("/health")
    async def health(request: Request):
        try:
            host = (request.headers.get("host") or "").lower()
            local_hosts = ("127.0.0.1", "localhost")
            if host and not host.startswith(local_hosts):
                return {"status": "ok"}
            cache_ttl = os.getenv("AAS_HEALTH_CACHE_TTL", "10")
            try:
                cache_ttl_s = float(cache_ttl)
            except ValueError:
                cache_ttl_s = 10.0

            cached, age, fresh = hub.get_health_cache(max_age=cache_ttl_s)
            if cached is not None:
                if not fresh:
                    asyncio.create_task(asyncio.to_thread(hub.refresh_health_cache))
                payload = dict(cached)
                payload["_cache"] = {
                    "fresh": fresh,
                    "age_s": round(age, 2),
                }
                return payload

            asyncio.create_task(asyncio.to_thread(hub.refresh_health_cache))
            return {
                "timestamp": None,
                "overall_status": "unknown",
                "status": "warming",
            }
        except Exception as e:
            logger.error(f"Web: Health check failed: {e}")
            raise HTTPException(status_code=500, detail="Internal health check failure")

    @app.get("/health/raw", include_in_schema=False)
    async def health_raw(request: Request):
        try:
            return await asyncio.to_thread(hub.get_health_summary)
        except Exception as e:
            logger.error(f"Web: Raw health check failed: {e}")
            raise HTTPException(status_code=500, detail="Internal health check failure")
