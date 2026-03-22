import json
from pathlib import Path
from fastapi import FastAPI, Request
from loguru import logger

def register_system_routes(app: FastAPI):
    @app.get("/.well-known/aas-runtime", include_in_schema=False)
    async def runtime_info(request: Request):
        runtime_active = Path("artifacts/runtime_active.json")
        runtime_registry = Path("artifacts/runtime_registry.json")
        runtime_file = Path("artifacts/runtime.json")
        try:
            if runtime_active.exists():
                return json.loads(runtime_active.read_text(encoding="utf-8"))
            if runtime_registry.exists():
                return json.loads(runtime_registry.read_text(encoding="utf-8"))
            if runtime_file.exists():
                return json.loads(runtime_file.read_text(encoding="utf-8"))
        except Exception as e:
            logger.warning(f"Failed to read runtime registry: {e}")
        return {
            "web_host": request.url.hostname,
            "web_port": request.url.port,
            "ws_url": f"ws://{request.url.hostname}:{request.url.port}/ws/events",
            "status": "unknown",
        }

    @app.get("/.well-known/aas-bootstrap", include_in_schema=False)
    async def bootstrap_info():
        report = Path("artifacts/bootstrap_report.json")
        try:
            if report.exists():
                return json.loads(report.read_text(encoding="utf-8"))
        except Exception as e:
            logger.warning(f"Failed to read bootstrap report: {e}")
        return {"status": "missing"}

    @app.get("/status", include_in_schema=False)
    async def status():
        return {"status": "ok"}
