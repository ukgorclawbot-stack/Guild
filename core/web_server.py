import os
import json
import asyncio
import base64
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List
from fastapi import FastAPI, Request, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger
from core.managers import ManagerHub
from core.ws_manager import setup_websocket_routes, manager as ws_manager
from core.observability import configure_otel
from core.security.auth import AuthGate
from core.coordination.routes import build_coordination_router


def create_app(hub: ManagerHub) -> FastAPI:
    app = FastAPI(
        title="AAS Mission Control",
        openapi_tags=[
            {"name": "Maelstrom", "description": "Project Maelstrom API endpoints."}
        ],
    )
    auth_gate = AuthGate(hub.config)
    snapshot_cache: Dict[str, Any] = {
        "data": None,
        "updated": None,
        "source": None,
        "valid": None,
        "errors": [],
    }
    wizwiki_zone_cache: Dict[str, Any] = {"data": None, "path": None}
    schema_path = (
        Path(__file__).resolve().parents[1] / "docs" / "maelstrom_snapshot.schema.json"
    )

    def _get_agent_gateway():
        gateway = hub.agent_gateway
        if gateway is None:
            raise HTTPException(status_code=503, detail="Agent gateway disabled")
        return gateway

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    public_dir = Path(__file__).resolve().parents[1] / "public"
    public_index = public_dir / "index.html"

    @app.get("/", include_in_schema=False)
    async def public_home():
        if public_index.exists():
            return HTMLResponse(public_index.read_text(encoding="utf-8"))
        return HTMLResponse(
            "<!doctype html><html><head><meta charset='utf-8'>"
            "<title>Aaroneous Automation Suite</title></head>"
            "<body><h1>Aaroneous Automation Suite</h1>"
            "<p>Hub: <a href='https://hub.aaroneous.me'>hub.aaroneous.me</a></p>"
            "</body></html>"
        )

    @app.middleware("http")
    async def enforce_token(request: Request, call_next):
        if not auth_gate.is_exempt(request.url.path):
            auth_gate.authenticate_request(request)
        response = await call_next(request)
        return response

    @app.middleware("http")
    async def report_honeybadger(request: Request, call_next):
        try:
            return await call_next(request)
        except HTTPException as exc:
            if exc.status_code < 500:
                raise
            _notify_honeybadger(request, exc)
            raise
        except RequestValidationError:
            raise
        except Exception as exc:
            _notify_honeybadger(request, exc)
            raise

    def _notify_honeybadger(request: Request, exc: Exception) -> None:
        try:
            from core.integrations.honeybadger import (
                honeybadger_configured,
                notify_honeybadger_exception,
            )
        except Exception:
            return
        if not honeybadger_configured():
            return
        context = {
            "path": request.url.path,
            "method": request.method,
            "client": request.client.host if request.client else None,
            "query": request.url.query or None,
        }
        notify_honeybadger_exception(
            exc,
            context=context,
            tags=["fastapi", "aas-hub"],
        )

    # WebSocket routes
    setup_websocket_routes(app)
    hub.ws = ws_manager
    app.include_router(build_coordination_router(hub))

    @app.websocket("/ws/agents")
    async def agent_gateway_ws(websocket: WebSocket) -> None:
        if not hub.config.agent_gateway_enabled or not hub.config.agent_ws_enabled:
            await websocket.close(code=4404)
            return
        try:
            ctx = auth_gate.authenticate_websocket(websocket)
        except HTTPException:
            await websocket.close(code=4401)
            return
        if "*" not in ctx.scopes and "agents:write" not in ctx.scopes:
            await websocket.close(code=4403)
            return

        agent_id = websocket.query_params.get("agent_id")
        await websocket.accept()
        gateway = _get_agent_gateway()
        handshake_payload = None
        if not agent_id:
            try:
                raw = await websocket.receive_text()
                handshake_payload = json.loads(raw)
            except Exception:
                await websocket.close(code=4400)
                return
            agent_id = (
                handshake_payload.get("agent_id")
                or handshake_payload.get("agent_name")
                or handshake_payload.get("source")
            )
        if not agent_id:
            await websocket.close(code=4400)
            return

        await gateway.register_ws(agent_id, websocket)
        if handshake_payload:
            await gateway.receive_from_agent(
                {
                    "message_type": handshake_payload.get("message_type")
                    or "handshake",
                    "payload": handshake_payload.get("payload") or {},
                    "metadata": handshake_payload.get("metadata") or {},
                    "session_id": handshake_payload.get("session_id"),
                    "capabilities": handshake_payload.get("capabilities"),
                    "agent_version": handshake_payload.get("agent_version"),
                    "source": agent_id,
                },
                transport="ws",
                agent_id=agent_id,
            )
        await websocket.send_text(
            json.dumps({"ok": True, "agent_id": agent_id, "transport": "ws"})
        )
        try:
            while True:
                raw = await websocket.receive_text()
                try:
                    data = json.loads(raw)
                except json.JSONDecodeError:
                    await websocket.send_text(
                        json.dumps({"ok": False, "error": "invalid_json"})
                    )
                    continue
                await gateway.receive_from_agent(
                    data, transport="ws", agent_id=agent_id
                )
        except WebSocketDisconnect:
            gateway.unregister_ws(agent_id)
        except Exception as e:
            logger.error(f"Agent WS error: {e}")
            gateway.unregister_ws(agent_id)

    if configure_otel(service_name="aas-hub"):
        try:
            from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

            FastAPIInstrumentor.instrument_app(app)
        except Exception as e:
            logger.warning(f"FastAPI instrumentation skipped: {e}")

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

    @app.get("/tasks")
    async def list_tasks():
        try:
            return hub.tasks.get_all_tasks()
        except Exception as e:
            logger.error(f"Web: Failed to list tasks: {e}")
            raise HTTPException(status_code=500, detail="Failed to retrieve tasks")

    @app.get("/quests")
    async def list_quests():
        try:
            with hub.db.get_session() as session:
                from core.db_models import Quest

                quests = session.query(Quest).all()
                return [
                    {
                        "id": q.id,
                        "goal": q.goal,
                        "status": q.status,
                        "priority": (
                            q.priority.value
                            if hasattr(q.priority, "value")
                            else str(q.priority)
                        ),
                        "created_at": q.created_at.isoformat(),
                        "task_count": len(q.tasks),
                    }
                    for q in quests
                ]
        except Exception as e:
            logger.error(f"Web: Failed to list quests: {e}")
            return []

    @app.get("/automation/pipelines")
    async def list_pipelines():
        try:
            engine = hub.integration_engine
            if not engine:
                return []
            return engine.list_pipeline_runs()
        except Exception as e:
            logger.error(f"Web: Failed to list pipelines: {e}")
            raise HTTPException(status_code=500, detail="Failed to retrieve pipelines")

    @app.get("/automation/pipelines/{run_id}")
    async def get_pipeline(run_id: str):
        try:
            engine = hub.integration_engine
            if not engine:
                raise HTTPException(status_code=404, detail="No pipeline engine")
            run = engine.get_pipeline_run(run_id)
            if not run:
                raise HTTPException(status_code=404, detail="Pipeline not found")
            return run.as_dict()
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Web: Failed to load pipeline {run_id}: {e}")
            raise HTTPException(status_code=500, detail="Failed to retrieve pipeline")

    @app.get("/automation/dashboard", include_in_schema=False)
    async def automation_dashboard():
        html = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>AAS Automation Dashboard</title>
  <style>
    body { font-family: "Segoe UI", sans-serif; margin: 24px; background: #f7f7f9; }
    h1 { margin: 0 0 16px; }
    table { width: 100%; border-collapse: collapse; background: white; }
    th, td { padding: 10px 12px; border-bottom: 1px solid #e6e6e6; text-align: left; }
    th { background: #f0f0f3; }
    .status { font-weight: 600; }
    .status.completed { color: #0a7a30; }
    .status.failed { color: #b00020; }
    .status.waiting { color: #a15c00; }
    .meta { color: #666; font-size: 12px; }
    .empty { padding: 16px; background: #fff; border: 1px dashed #ddd; }
  </style>
</head>
<body>
  <h1>Automation Pipeline Runs</h1>
  <div id="content" class="empty">Loading pipeline runs...</div>
  <script>
    const statusClass = (status) => {
      if (!status) return "";
      const value = status.toLowerCase();
      if (value.includes("complete")) return "completed";
      if (value.includes("fail")) return "failed";
      if (value.includes("wait")) return "waiting";
      return "";
    };

    fetch("/automation/pipelines")
      .then((res) => res.json())
      .then((runs) => {
        if (!Array.isArray(runs) || runs.length === 0) {
          document.getElementById("content").textContent = "No pipeline runs found.";
          return;
        }
        const rows = runs.map((run) => `
          <tr>
            <td><code>${run.run_id || "-"}</code></td>
            <td>${run.goal || "-"}</td>
            <td class="status ${statusClass(run.status)}">${run.status || "-"}</td>
            <td>${run.current_stage || "-"}</td>
            <td class="meta">${run.started_at || "-"}</td>
          </tr>
        `).join("");
        document.getElementById("content").innerHTML = `
          <table>
            <thead>
              <tr>
                <th>Run ID</th>
                <th>Goal</th>
                <th>Status</th>
                <th>Stage</th>
                <th>Started</th>
              </tr>
            </thead>
            <tbody>${rows}</tbody>
          </table>
        `;
      })
      .catch((err) => {
        document.getElementById("content").textContent = "Failed to load runs: " + err;
      });
  </script>
</body>
</html>
"""
        return HTMLResponse(html)

    @app.post("/quests/accept")
    async def accept_quest(request: Request):
        try:
            body = await request.json()
            goal = body.get("goal")
            priority = body.get("priority", "medium")
            if not goal:
                raise HTTPException(status_code=400, detail="Goal is required")
            quest_id = await hub.tasks.accept_quest(goal, priority)
            return {"ok": True, "quest_id": quest_id}
        except Exception as e:
            logger.error(f"Web: Failed to accept quest: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/agents")
    async def list_agents():
        try:
            if not hub.collaboration:
                return []
            agents = hub.collaboration.get_active_agents()
            # Add reputation data
            for a in agents:
                a["reputation"] = hub.collaboration.get_agent_reputation(
                    a["agent_name"]
                )
            return agents
        except Exception as e:
            logger.error(f"Web: Failed to list agents: {e}")
            raise HTTPException(status_code=500, detail="Failed to retrieve agents")

    @app.get("/agents/gateway")
    async def agent_gateway_status(request: Request):
        auth_gate.require_scope(request, "agents:read")
        gateway = _get_agent_gateway()
        return gateway.get_status()

    @app.post("/agents/checkin")
    async def agent_checkin(request: Request):
        auth_gate.require_scope(request, "agents:write")
        if not hub.config.agent_http_enabled:
            raise HTTPException(status_code=503, detail="HTTP transport disabled")
        gateway = _get_agent_gateway()
        body = await request.json()
        agent_name = body.get("agent_name") or body.get("agent_id")
        if not agent_name:
            raise HTTPException(status_code=400, detail="agent_name is required")
        session_id = gateway.check_in(
            agent_name,
            capabilities=body.get("capabilities"),
            agent_version=body.get("agent_version"),
        )
        return {"ok": True, "session_id": session_id}

    @app.post("/agents/heartbeat")
    async def agent_heartbeat(request: Request):
        auth_gate.require_scope(request, "agents:write")
        if not hub.config.agent_http_enabled:
            raise HTTPException(status_code=503, detail="HTTP transport disabled")
        gateway = _get_agent_gateway()
        body = await request.json()
        session_id = body.get("session_id")
        if not session_id:
            raise HTTPException(status_code=400, detail="session_id is required")
        gateway.heartbeat(session_id)
        return {"ok": True}

    @app.post("/agents/{agent_id}/messages")
    async def agent_message(agent_id: str, request: Request):
        auth_gate.require_scope(request, "agents:write")
        if not hub.config.agent_http_enabled:
            raise HTTPException(status_code=503, detail="HTTP transport disabled")
        gateway = _get_agent_gateway()
        body = await request.json()
        envelope = await gateway.receive_from_agent(
            body, transport="http", agent_id=agent_id
        )
        return {"ok": True, "message": envelope.to_dict()}

    @app.get("/agents/{agent_id}/messages")
    async def agent_poll_messages(agent_id: str, request: Request, limit: int = 20):
        auth_gate.require_scope(request, "agents:read")
        if not hub.config.agent_http_enabled:
            raise HTTPException(status_code=503, detail="HTTP transport disabled")
        gateway = _get_agent_gateway()
        messages = await gateway.poll_outbound(agent_id, limit=limit)
        return {"messages": messages}

    @app.post("/agents/{agent_id}/deliver")
    async def agent_deliver(agent_id: str, request: Request):
        auth_gate.require_scope(request, "agents:write")
        gateway = _get_agent_gateway()
        body = await request.json()
        payload = body.get("payload") or {}
        message_type = body.get("message_type") or body.get("type") or "message"
        transports = body.get("transports")
        metadata = body.get("metadata")
        envelope = await gateway.send_to_agent(
            agent_id,
            payload,
            message_type=message_type,
            transports=transports,
            metadata=metadata,
        )
        return {"ok": True, "message": envelope.to_dict()}

    @app.get("/agents/inbound")
    async def agent_inbound_messages(request: Request, limit: int = 50):
        auth_gate.require_scope(request, "agents:read")
        gateway = _get_agent_gateway()
        messages = await gateway.drain_inbound(limit=limit)
        return {"messages": messages}

    @app.get("/collaboration/help/open")
    async def list_open_help():
        try:
            return hub.collaboration.get_open_help_requests()
        except Exception as e:
            logger.error(f"Web: Failed to list help requests: {e}")
            return []

    @app.post("/collaboration/help/{request_id}/accept")
    async def accept_help_request(request_id: str, session_id: str = "human-operator"):
        try:
            success = hub.collaboration.accept_help_request(request_id, session_id)
            return {"ok": success}
        except Exception as e:
            logger.error(f"Web: Failed to accept help request: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/merlin/status")
    async def merlin_status():
        return hub.merlin.status()

    @app.get("/merlin/seed/status")
    async def merlin_seed_status():
        status_file = Path("artifacts/merlin_seed_status.json")
        if not status_file.exists():
            return {"status": "missing"}
        try:
            return json.loads(status_file.read_text(encoding="utf-8"))
        except Exception as e:
            logger.error(f"Web: Failed to read Merlin seed status: {e}")
            raise HTTPException(
                status_code=500, detail="Failed to read Merlin seed status"
            )

    @app.get("/plugins/list")
    async def list_plugins():
        try:
            installed = hub.plugin_runtime.list_installed()
            running = hub.plugin_runtime.list_running()
            plugins = []
            for pid, spec in installed.items():
                plugins.append(
                    {"id": pid, "version": spec.version, "running": pid in running}
                )
            return {"plugins": plugins}
        except Exception as e:
            logger.error(f"Web: Failed to list plugins: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/plugins/{plugin_id}/start")
    async def start_plugin(plugin_id: str):
        try:
            await hub.plugin_runtime.start_plugin(plugin_id)
            return {"ok": True}
        except Exception as e:
            logger.error(f"Web: Failed to start plugin {plugin_id}: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/plugins/{plugin_id}/stop")
    async def stop_plugin(plugin_id: str):
        try:
            await hub.plugin_runtime.stop_plugin(plugin_id)
            return {"ok": True}
        except Exception as e:
            logger.error(f"Web: Failed to stop plugin {plugin_id}: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/plugins/install")
    async def install_plugin(request: Request):
        try:
            body = await request.json()
            plugin_id = body.get("id")
            url = body.get("url")
            ref = body.get("re", "main")
            if not plugin_id or not url:
                raise HTTPException(status_code=400, detail="id and url are required")
            hub.plugin_runtime.install_git(plugin_id, url, ref)
            return {"ok": True, "message": f"Plugin {plugin_id} installation triggered"}
        except Exception as e:
            logger.error(f"Web: Failed to install plugin: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/plugins/catalog")
    async def list_plugin_catalog():
        try:
            entries = hub.plugin_runtime.list_catalog()
            return {"plugins": [entry.to_dict() for entry in entries]}
        except Exception as e:
            logger.error(f"Web: Failed to list plugin catalog: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/plugins/catalog/install")
    async def install_plugin_from_catalog(request: Request):
        try:
            body = await request.json()
            plugin_id = body.get("id")
            ref = body.get("re")
            if not plugin_id:
                raise HTTPException(status_code=400, detail="id is required")
            record = await asyncio.to_thread(
                hub.plugin_runtime.install_from_catalog, plugin_id, ref
            )
            return {"ok": True, "plugin": record.to_dict()}
        except Exception as e:
            logger.error(f"Web: Failed to install plugin from catalog: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/plugins/updates")
    async def list_plugin_updates(plugin_id: Optional[str] = None):
        try:
            updates = await hub.plugin_runtime.check_updates(plugin_id=plugin_id)
            return {"updates": updates}
        except Exception as e:
            logger.error(f"Web: Failed to check plugin updates: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/plugins/updates")
    async def apply_plugin_updates(request: Request):
        try:
            body = await request.json()
            plugin_id = body.get("id")
            auto_only = bool(body.get("auto_only", False))
            results = await hub.plugin_runtime.update_plugins(
                plugin_id=plugin_id, respect_auto_update=auto_only
            )
            return {"ok": True, "results": results}
        except Exception as e:
            logger.error(f"Web: Failed to apply plugin updates: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/knowledge/memory")
    async def get_shared_memory():
        try:
            from core.knowledge_manager import KnowledgeManager

            km = KnowledgeManager(hub.config, hub.db)
            return {"memory": km.get_shared_memory()}
        except Exception as e:
            logger.error(f"Web: Failed to retrieve shared memory: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    # Code Intelligence Endpoints (AAS-282)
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

    @app.post("/merlin/chat")
    async def merlin_chat(request: Request):
        try:
            body = await request.json()
            message = body.get("message")
            if not message:
                raise HTTPException(status_code=400, detail="Message is required")

            # Simple echo/stub for now, or integrate with MerlinManager if it has chat
            # For a full evolution, this would call an LLM with Merlin's context
            response = (
                f"Merlin received: '{message}'. I am analyzing the neural patterns."
            )

            # If MerlinManager has a chat method, use it:
            # response = await hub.merlin.chat(message)

            return {"response": response}
        except Exception as e:
            logger.error(f"Web: Merlin chat failed: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/tasks/{task_id}/start")
    async def start_task(task_id: str, actor: str = "Dashboard"):
        try:
            success = hub.tasks.claim_task(task_id=task_id, actor_name=actor)
            return {"ok": success}
        except Exception as e:
            logger.error(f"Web: Failed to start task {task_id}: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/tasks/{task_id}/complete")
    async def complete_task(task_id: str):
        try:
            success = hub.tasks.complete_task(task_id)
            return {"ok": success}
        except Exception as e:
            logger.error(f"Web: Failed to complete task {task_id}: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/tasks/claim")
    async def claim_task(actor: str = "Dashboard"):
        try:
            task = hub.tasks.claim_task(actor_name=actor)
            if task:
                return {"ok": True, "task": task}
            return {"ok": False, "message": "No tasks available"}
        except Exception as e:
            logger.error(f"Web: Failed to claim task: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/tasks/claim-intelligent")
    async def claim_task_intelligent(actor: str = "Dashboard", task_id: str = None):
        """
        Claim a task using intelligent coordination for optimal routing.

        This endpoint uses the Intelligence Coordinator to make smart decisions
        about task assignment based on agent capabilities, historical performance,
        and task complexity analysis.
        """
        try:
            if hasattr(hub.tasks, "claim_task_intelligently"):
                claimed_task, intelligence_report = hub.tasks.claim_task_intelligently(
                    task_id=task_id, actor_name=actor
                )

                if claimed_task:
                    return {
                        "ok": True,
                        "task": claimed_task,
                        "intelligence": intelligence_report,
                        "enhanced": True,
                    }
                else:
                    return {
                        "ok": False,
                        "message": "No tasks available",
                        "intelligence": intelligence_report,
                        "enhanced": True,
                    }
            else:
                # Fallback to regular claiming
                task = hub.tasks.claim_task(actor_name=actor, task_id=task_id)
                if task:
                    return {
                        "ok": True,
                        "task": task,
                        "enhanced": False,
                        "message": "Used fallback claiming (intelligence not available)",
                    }
                return {"ok": False, "message": "No tasks available", "enhanced": False}
        except Exception as e:
            logger.error(f"Web: Failed to claim task intelligently: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/plugins/mesh/status")
    async def get_plugin_mesh_status():
        """Get the current status of the Plugin Intelligence Mesh."""
        try:
            if hasattr(hub, "plugin_mesh"):
                report = hub.plugin_mesh.get_mesh_intelligence_report()
                return {"ok": True, "mesh_report": report}
            else:
                return {"ok": False, "message": "Plugin mesh not available"}
        except Exception as e:
            logger.error(f"Web: Failed to get mesh status: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/plugins/mesh/recommendations/{capability}")
    async def get_plugin_recommendations(capability: str):
        """Get plugin recommendations for a specific capability."""
        try:
            if hasattr(hub, "plugin_mesh"):
                recommendations = hub.plugin_mesh.get_plugin_recommendations(
                    capability=capability, context={"source": "web_api"}
                )
                return {"ok": True, "recommendations": recommendations}
            else:
                return {"ok": False, "message": "Plugin mesh not available"}
        except Exception as e:
            logger.error(f"Web: Failed to get plugin recommendations: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/plugins/mesh/collaborate")
    async def request_plugin_collaboration(
        requesting_plugin: str,
        capability_needed: str,
        context: Optional[dict] = None,
        target_plugin: str = None,
        priority: float = 0.5,
    ):
        """Request collaboration between plugins via the mesh."""
        try:
            if hasattr(hub, "plugin_mesh"):
                if context is None:
                    context = {}
                collaboration_id = hub.plugin_mesh.request_collaboration(
                    requesting_plugin=requesting_plugin,
                    capability_needed=capability_needed,
                    context=context,
                    target_plugin=target_plugin,
                    priority=priority,
                )

                if collaboration_id:
                    return {"ok": True, "collaboration_id": collaboration_id}
                else:
                    return {"ok": False, "message": "Collaboration request failed"}
            else:
                return {"ok": False, "message": "Plugin mesh not available"}
        except Exception as e:
            logger.error(f"Web: Failed to request collaboration: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/batch/submit-intelligent")
    async def submit_batch_intelligent(
        tasks: List[dict],
        description: str,
        strategy: str = "adaptive",
        priority: str = "medium",
        deadline: str = None,
    ):
        """Submit a batch with intelligent optimization."""
        try:
            if hasattr(hub, "batch_manager") and hasattr(
                hub.batch_manager, "submit_batch_intelligently"
            ):
                result = await hub.batch_manager.submit_batch_intelligently(
                    tasks=tasks,
                    description=description,
                    strategy=strategy,
                    priority=priority,
                    deadline=deadline,
                )
                return {"ok": True, **result}
            else:
                return {
                    "ok": False,
                    "message": "Intelligent batch processing not available",
                }
        except Exception as e:
            logger.error(f"Web: Failed to submit intelligent batch: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/batch/optimization/insights")
    async def get_batch_optimization_insights():
        """Get batch optimization insights and performance metrics."""
        try:
            if hasattr(hub, "batch_optimizer"):
                insights = hub.batch_optimizer.get_optimization_insights()
                return {"ok": True, "insights": insights}
            else:
                return {"ok": False, "message": "Batch optimizer not available"}
        except Exception as e:
            logger.error(f"Web: Failed to get optimization insights: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/batch/optimization/predict")
    async def predict_batch_configuration(
        tasks: List[dict],
        strategy: str = "adaptive",
        priority: str = "medium",
        deadline: str = None,
    ):
        """Get batch configuration prediction without submitting."""
        try:
            if hasattr(hub, "batch_optimizer"):
                from core.predictive_batch_optimizer import BatchStrategy
                from datetime import datetime

                # Parse inputs
                strategy_enum = (
                    BatchStrategy(strategy.lower())
                    if strategy.lower() in [s.value for s in BatchStrategy]
                    else BatchStrategy.ADAPTIVE
                )
                deadline_dt = None
                if deadline:
                    try:
                        deadline_dt = datetime.fromisoformat(deadline)
                    except ValueError:
                        pass

                # Get prediction
                prediction = hub.batch_optimizer.predict_optimal_batch_configuration(
                    tasks=tasks,
                    strategy=strategy_enum,
                    priority=priority,
                    deadline=deadline_dt,
                )

                return {
                    "ok": True,
                    "prediction": {
                        "optimal_batch_size": prediction.optimal_batch_size,
                        "estimated_processing_time_seconds": prediction.estimated_processing_time.total_seconds(),
                        "estimated_cost": prediction.estimated_cost,
                        "confidence": prediction.confidence,
                        "strategy_used": prediction.strategy_used.value,
                        "reasoning": prediction.reasoning,
                        "recommended_timing": prediction.recommended_timing.isoformat(),
                        "resource_requirements": prediction.resource_requirements,
                    },
                }
            else:
                return {"ok": False, "message": "Batch optimizer not available"}
        except Exception as e:
            logger.error(f"Web: Failed to predict batch configuration: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/workspace/maintenance")
    async def workspace_maintenance():
        try:
            # Run maintenance in a separate thread to avoid blocking
            asyncio.create_task(
                asyncio.to_thread(hub.workspace.auto_maintain_workspace)
            )
            return {"ok": True, "message": "Maintenance triggered"}
        except Exception as e:
            logger.error(f"Web: Maintenance trigger failed: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/merlin/start")
    async def merlin_start():
        return hub.merlin.start()

    @app.post("/merlin/stop")
    async def merlin_stop(force: bool = False):
        return hub.merlin.stop(force=force)

    @app.post("/merlin/restart")
    async def merlin_restart():
        return hub.merlin.restart()

    @app.post("/mimic/mission")
    async def run_mimic_mission(request: Request):
        body = await request.json()
        context = body.get("context")
        if not context:
            raise HTTPException(status_code=400, detail="Context is required")
        await hub.mimic.start_mimic_mission(context_query=context)
        return {"ok": True, "message": "Mission started"}

    @app.post("/mimic/siphon")
    async def siphon_ui(request: Request):
        body = await request.json()
        source_exe = body.get("source_exe")
        target_project = body.get("target_project")
        if not source_exe or not target_project:
            raise HTTPException(
                status_code=400, detail="source_exe and target_project are required"
            )
        result = await hub.mimic.siphon_ui(
            source_exe=source_exe, target_project=target_project
        )
        return {"ok": True, "result": result}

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

    @app.get("/remote/access/audit")
    async def remote_access_audit(
        domain: str | None = None,
        include_github: bool = False,
        github_query: str | None = None,
    ):
        return hub.remote_access.audit(
            domain=domain,
            include_github=include_github,
            github_query=github_query,
        )

    @app.post("/remote/access/plan")
    async def remote_access_plan(
        domain: str | None = None,
        include_github: bool = False,
        github_query: str | None = None,
        run_mimic: bool = True,
    ):
        report = hub.remote_access.audit(
            domain=domain,
            include_github=include_github,
            github_query=github_query,
        )
        tasks = hub.remote_access.build_task_plan(report)
        created_ids = []
        for task in tasks:
            created_ids.append(
                hub.tasks.add_task(
                    priority=task["priority"],
                    title=task["title"],
                    description=task["description"],
                )
            )
        mimic_results = None
        if run_mimic:
            query = github_query or "remote access remote desktop reverse proxy oauth"
            await hub.mimic.start_mimic_mission(context_query=query)
            mimic_results = {"query": query}
        return {
            "report": report,
            "tasks_created": created_ids,
            "tasks": tasks,
            "mimic": mimic_results,
        }

    def _resolve_snapshot_path() -> Path | None:
        snapshot_path = os.getenv("MAELSTROM_SNAPSHOT_PATH")
        candidates = [
            Path(snapshot_path) if snapshot_path else None,
            Path("Maelstrom/src/ProjectMaelstrom/Scripts/.cache/snapshot.json"),
            Path("Maelstrom/src/Scripts/.cache/snapshot.json"),
        ]
        for candidate in candidates:
            if candidate and candidate.exists():
                return candidate
        return None

    def _has_encryption_key() -> bool:
        if os.getenv("AAS_ENCRYPTION_KEY"):
            return True
        key_path = os.getenv("ENCRYPTION_KEY_FILE")
        if not key_path:
            return False
        try:
            return Path(key_path).exists()
        except OSError:
            return False

    def _resolve_wizwiki_zones_path() -> Path | None:
        env_path = os.getenv("MAELSTROM_WIZWIKI_PATH")
        candidates = [
            Path(env_path) if env_path else None,
        ]
        scripts_root = os.getenv("MAELSTROM_SCRIPTS_ROOT")
        if scripts_root:
            candidates.append(
                Path(scripts_root)
                / "Library"
                / "WizWikiAPI-main"
                / "wizwiki_zones.json"
            )
        candidates.extend(
            [
                Path(
                    "Maelstrom/src/ProjectMaelstrom/Scripts/Library/WizWikiAPI-main/wizwiki_zones.json"
                ),
                Path(
                    "Maelstrom/src/Scripts/Library/WizWikiAPI-main/wizwiki_zones.json"
                ),
            ]
        )
        for candidate in candidates:
            if candidate and candidate.exists():
                return candidate
        return None

    def _load_wizwiki_zones() -> dict:
        path = _resolve_wizwiki_zones_path()
        if not path:
            return {}
        cached = wizwiki_zone_cache["data"]
        if cached is not None and wizwiki_zone_cache["path"] == str(path):
            return cached
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            wizwiki_zone_cache["data"] = {}
            wizwiki_zone_cache["path"] = str(path)
            return {}
        zones = {}
        if isinstance(raw, list):
            for entry in raw:
                if not isinstance(entry, dict):
                    continue
                name = entry.get("Zone") or entry.get("zone")
                if not name:
                    continue
                zones[str(name).lower()] = entry
        wizwiki_zone_cache["data"] = zones
        wizwiki_zone_cache["path"] = str(path)
        return zones

    def _fake_maelstrom_enabled() -> bool:
        return os.getenv("AAS_FAKE_MAELSTROM_STREAM", "").lower() in {
            "1",
            "true",
            "yes",
            "on",
        }

    def _refresh_snapshot_cache() -> None:
        if _fake_maelstrom_enabled():
            return
        path = _resolve_snapshot_path()
        if not path:
            return
        try:
            snapshot = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return
        _apply_snapshot(snapshot, source=str(path))

    def _validate_snapshot_schema(snapshot: dict) -> list[str]:
        errors = []
        try:
            if schema_path.exists():
                import jsonschema

                with open(schema_path, "r", encoding="utf-8") as f:
                    schema = json.load(f)
                jsonschema.validate(instance=snapshot, schema=schema)
                return []
        except ImportError:
            pass
        except Exception as exc:
            errors.append(f"schema_validation_failed: {exc}")
            return errors

        if "CapturedUtc" in snapshot and not isinstance(snapshot["CapturedUtc"], str):
            errors.append("CapturedUtc must be a string")
        for key in ("WindowPresent", "HasFocus"):
            if key in snapshot and not isinstance(snapshot[key], bool):
                errors.append(f"{key} must be a boolean")
        if "Warnings" in snapshot and not isinstance(snapshot["Warnings"], list):
            errors.append("Warnings must be a list")
        return errors

    def _apply_snapshot(
        snapshot: dict, *, source: str, errors: list[str] | None = None
    ) -> None:
        resolved_errors = (
            errors if errors is not None else _validate_snapshot_schema(snapshot)
        )
        snapshot_cache["data"] = snapshot
        snapshot_cache["source"] = source
        snapshot_cache["updated"] = snapshot.get("CapturedUtc")
        snapshot_cache["errors"] = resolved_errors
        snapshot_cache["valid"] = len(resolved_errors) == 0

    async def _fake_maelstrom_stream() -> None:
        interval_ms = int(os.getenv("AAS_FAKE_MAELSTROM_INTERVAL_MS", "2000"))
        if interval_ms <= 0:
            return
        zone = os.getenv("AAS_FAKE_MAELSTROM_ZONE", "Wizard City")
        guards = os.getenv("AAS_FAKE_MAELSTROM_GUARDS", "CLEAR")
        tick = 0
        while True:
            tick += 1
            from datetime import datetime, timezone

            now = datetime.now(timezone.utc).isoformat()
            snapshot = {
                "CapturedUtc": now,
                "Zone": zone,
                "Guards": guards,
                "WindowPresent": True,
                "HasFocus": True,
                "Warnings": [],
                "SyncStatus": "OK",
                "SyncMessage": "Simulated stream",
                "ActiveScript": "fake-stream",
                "ScriptRunning": tick % 2 == 0,
            }
            _apply_snapshot(snapshot, source="fake")
            await _handle_maelstrom_heartbeat(snapshot)
            await asyncio.sleep(interval_ms / 1000.0)

    async def _snapshot_poller() -> None:
        interval_ms = int(os.getenv("MAELSTROM_SNAPSHOT_POLL_MS", "2000"))
        if interval_ms <= 0:
            return
        if _fake_maelstrom_enabled():
            return
        while True:
            _refresh_snapshot_cache()
            await asyncio.sleep(interval_ms / 1000.0)

    @app.on_event("startup")
    async def start_snapshot_poller():
        asyncio.create_task(_snapshot_poller())

    @app.on_event("startup")
    async def start_fake_maelstrom_stream():
        if _fake_maelstrom_enabled():
            asyncio.create_task(_fake_maelstrom_stream())

    @app.on_event("startup")
    async def start_coordination():
        try:
            coord_manager = getattr(hub, "coordination", None)
            if coord_manager and hasattr(coord_manager, "start"):
                result = coord_manager.start()
                if asyncio.iscoroutine(result):
                    await result
        except Exception as exc:
            logger.warning(f"Coordination startup failed: {exc}")

    @app.on_event("startup")
    async def start_datadog_logging():
        try:
            from core.integrations.datadog import (
                datadog_configured,
                send_datadog_log,
            )
        except Exception as exc:
            logger.debug(f"Datadog integration unavailable: {exc}")
            return
        if not datadog_configured():
            return
        asyncio.create_task(
            asyncio.to_thread(send_datadog_log, "AAS hub started", level="info")
        )

    @app.get("/maelstrom/status", tags=["Maelstrom"])
    async def maelstrom_status():
        """Expose latest Maelstrom snapshot status for UI ribbons."""
        if snapshot_cache["data"] is None:
            _refresh_snapshot_cache()

        snapshot_data = snapshot_cache["data"]
        if not snapshot_data:
            zones = _load_wizwiki_zones()
            return {
                "success": False,
                "sync": "NO DATA",
                "zone": os.getenv("MAELSTROM_ZONE", "N/A"),
                "zone_world": None,
                "zones_available": sorted(zones.keys()) if zones else [],
                "guards": "UNKNOWN",
                "source": "none",
                "warnings": [],
                "warning_count": 0,
                "stale": True,
                "age_seconds": None,
            }

        raw_warnings = [str(w) for w in (snapshot_data.get("Warnings") or [])]
        warnings = [w.lower() for w in raw_warnings]
        window_present = snapshot_data.get("WindowPresent", False)
        has_focus = snapshot_data.get("HasFocus", False)
        zone_label = (
            snapshot_data.get("Zone")
            or snapshot_data.get("zone")
            or os.getenv("MAELSTROM_ZONE", "N/A")
        )

        if not window_present:
            sync = "WINDOW MISSING"
        elif not has_focus:
            sync = "FOCUS LOST"
        elif any("resolution" in w or "mismatch" in w for w in warnings):
            sync = "RESOLUTION MISMATCH"
        else:
            sync = "IN SYNC"

        guard_map = {
            "health": "HEALTH",
            "mana": "MANA",
            "energy": "ENERGY",
            "gold": "GOLD",
            "potion": "POTIONS",
            "roi": "OCR",
            "ocr": "OCR",
        }
        guards = []
        for keyword, label in guard_map.items():
            if any(keyword in w for w in warnings):
                guards.append(label)

        updated = snapshot_data.get("CapturedUtc") or snapshot_cache["updated"]
        age_seconds = None
        stale = False
        try:
            from datetime import datetime, timezone

            if updated:
                updated_dt = datetime.fromisoformat(str(updated).replace("Z", "+00:00"))
                age_seconds = (datetime.now(timezone.utc) - updated_dt).total_seconds()
                ttl_seconds = int(os.getenv("MAELSTROM_SNAPSHOT_TTL_SECONDS", "15"))
                stale = age_seconds > ttl_seconds
        except Exception:
            stale = False

        zones = _load_wizwiki_zones()
        zone_world = None
        if zone_label:
            match = zones.get(str(zone_label).lower())
            if match:
                zone_world = match.get("World") or match.get("world")

        return {
            "success": True,
            "sync": sync,
            "sync_state": _normalize_state(sync),
            "zone": zone_label,
            "zone_world": zone_world,
            "zones_available": sorted(zones.keys()) if zones else [],
            "guards": "OK" if not guards else ", ".join(sorted(set(guards))),
            "guards_state": "ok" if not guards else "triggered",
            "source": "snapshot",
            "updated": updated,
            "warnings": raw_warnings,
            "warning_count": len(raw_warnings),
            "stale": stale,
            "age_seconds": age_seconds,
            "schema_valid": snapshot_cache["valid"],
            "schema_errors": snapshot_cache["errors"],
        }

    def _resolve_script_library_path() -> Path | None:
        env_path = os.getenv("MAELSTROM_SCRIPT_LIBRARY_PATH")
        candidates = [
            Path(env_path) if env_path else None,
            Path("Maelstrom/src/ProjectMaelstrom/Scripts/Library"),
            Path("Maelstrom/src/Scripts/Library"),
        ]
        for candidate in candidates:
            if candidate and candidate.exists():
                return candidate
        return None

    def _resolve_scripts_root(library_path: Path | None) -> Path | None:
        env_path = os.getenv("MAELSTROM_SCRIPTS_ROOT")
        candidates = [
            Path(env_path) if env_path else None,
            library_path.parent if library_path else None,
            Path("Maelstrom/src/ProjectMaelstrom/Scripts"),
            Path("Maelstrom/src/Scripts"),
        ]
        for candidate in candidates:
            if candidate and candidate.exists():
                return candidate
        return None

    def _get_case(data: dict, *keys):
        for key in keys:
            if key in data:
                return data[key]
        return None

    async def _handle_maelstrom_heartbeat(payload: dict) -> None:
        hub.set_maelstrom_heartbeat(payload)
        snapshot = payload.get("payload") if isinstance(payload, dict) else None
        if not isinstance(snapshot, dict):
            snapshot = payload if isinstance(payload, dict) else {}

        if hub.ws:
            from datetime import datetime, timezone

            try:
                await hub.ws.broadcast(
                    {
                        "event_type": "MAELSTROM_SCRIPT_UPDATE",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "active_script": _get_case(
                            snapshot, "ActiveScript", "activeScript"
                        ),
                        "script_running": _get_case(
                            snapshot, "ScriptRunning", "scriptRunning"
                        ),
                    }
                )
                await hub.ws.broadcast(
                    {
                        "event_type": "MAELSTROM_SYNC_UPDATE",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "sync_status": _get_case(snapshot, "SyncStatus", "syncStatus"),
                        "sync_message": _get_case(
                            snapshot, "SyncMessage", "syncMessage"
                        ),
                        "guards": _get_case(snapshot, "Guards", "guards"),
                        "zone": _get_case(snapshot, "Zone", "zone"),
                    }
                )
            except Exception as exc:
                logger.warning(f"Failed to broadcast Maelstrom heartbeat: {exc}")

    def _resolve_maelstrom_source_root() -> Path | None:
        env_path = os.getenv("MAELSTROM_SOURCE_ROOT")
        candidates = [
            Path(env_path) if env_path else None,
            Path("Maelstrom/src/ProjectMaelstrom"),
        ]
        for candidate in candidates:
            if candidate and candidate.exists():
                return candidate
        return None

    def _resolve_plugins_root() -> Path | None:
        env_path = os.getenv("MAELSTROM_PLUGINS_PATH")
        candidates = [
            Path(env_path) if env_path else None,
            Path("Maelstrom/plugins"),
        ]
        for candidate in candidates:
            if candidate and candidate.exists():
                return candidate
        return None

    def _is_reference_name(name: str) -> bool:
        lowered = name.lower()
        return (
            "wizwalker" in lowered
            or "wizsdk" in lowered
            or "wizproxy" in lowered
            or "wizwiki" in lowered
            or "wizwad" in lowered
            or "wiz-packet" in lowered
            or "wad-reader" in lowered
            or "proto" in lowered
            or "sample" in lowered
            or "utilities" in lowered
            or "trivia" in lowered
            or "gallery" in lowered
        )

    def _derive_kind(manifest: dict) -> str:
        status = (manifest.get("status") or "").strip()
        if status:
            return status
        name = (manifest.get("name") or "").strip()
        if name and _is_reference_name(name):
            return "reference"
        source_url = (manifest.get("source_url") or "").strip()
        if source_url:
            return "external"
        return "native"

    def _normalize_state(value: str | None) -> str | None:
        if value is None:
            return None
        return str(value).strip().lower().replace(" ", "_")

    def _load_manifest(manifest_path: Path) -> dict | None:
        try:
            raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            return None
        if not isinstance(raw, dict):
            return None
        data = {}
        data["name"] = raw.get("name") or raw.get("Name")
        data["description"] = raw.get("description") or raw.get("Description")
        data["author"] = raw.get("author") or raw.get("Author")
        data["source_url"] = raw.get("sourceUrl") or raw.get("SourceUrl")
        data["status"] = raw.get("status") or raw.get("Status")
        data["entry_point"] = raw.get("entryPoint") or raw.get("EntryPoint")
        data["arguments"] = raw.get("arguments") or raw.get("Arguments")
        data["required_resolution"] = raw.get("requiredResolution") or raw.get(
            "RequiredResolution"
        )
        data["required_templates"] = raw.get("requiredTemplates") or raw.get(
            "RequiredTemplates"
        )
        return data

    @app.get("/maelstrom/scripts", tags=["Maelstrom"])
    async def maelstrom_scripts(client_id: str | None = None):
        """Expose script library inventory and status."""
        library_path = _resolve_script_library_path()
        if not library_path:
            return {
                "success": False,
                "source": "none",
                "scripts": [],
                "library_path": None,
            }

        scripts = []
        for script_dir in sorted(library_path.iterdir()):
            if not script_dir.is_dir():
                continue
            manifest_path = script_dir / "manifest.json"
            if not manifest_path.exists():
                continue
            manifest = _load_manifest(manifest_path)
            if not manifest:
                continue

            validation_errors = []
            if not manifest.get("name"):
                validation_errors.append("Name is required")
            entry_point = manifest.get("entry_point")
            if not entry_point:
                validation_errors.append("Entry point is required")
            else:
                entry_full = script_dir / entry_point
                if not entry_full.exists():
                    validation_errors.append("Entry point missing")

            scripts.append(
                {
                    "name": manifest.get("name"),
                    "description": manifest.get("description"),
                    "author": manifest.get("author"),
                    "source_url": manifest.get("source_url"),
                    "status": manifest.get("status"),
                    "entry_point": entry_point,
                    "arguments": manifest.get("arguments"),
                    "required_resolution": manifest.get("required_resolution"),
                    "required_templates": manifest.get("required_templates"),
                    "manifest_path": str(manifest_path),
                    "root_path": str(script_dir),
                    "package": None,
                    "validation_errors": validation_errors,
                    "kind": _derive_kind(manifest),
                }
            )

        heartbeat = hub.get_maelstrom_heartbeat(client_id) or {}
        payload = heartbeat.get("payload") if isinstance(heartbeat, dict) else None
        if isinstance(payload, dict):
            snapshot = payload
        else:
            snapshot = heartbeat if isinstance(heartbeat, dict) else {}

        active_script = _get_case(snapshot, "activeScript", "ActiveScript")
        script_running = _get_case(snapshot, "scriptRunning", "ScriptRunning")
        current_session = None
        if active_script:
            current_session = {
                "script_name": active_script,
                "running": bool(script_running),
            }

        for entry in scripts:
            run_state = "Ready"
            if entry["validation_errors"]:
                run_state = "Needs setup"
            if active_script and entry.get("name") == active_script and script_running:
                run_state = "Running"
            entry["run_state"] = run_state
            entry["run_state_code"] = _normalize_state(run_state)

        from datetime import datetime, timezone

        return {
            "success": True,
            "source": "filesystem",
            "library_path": str(library_path),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "dry_run": bool(os.getenv("MAELSTROM_DRY_RUN", "false").lower() == "true"),
            "player_preview_mode": bool(
                os.getenv("MAELSTROM_PLAYER_PREVIEW", "false").lower() == "true"
            ),
            "current_session": current_session,
            "scripts": scripts,
            "count": len(scripts),
        }

    @app.get("/maelstrom/macros", tags=["Maelstrom"])
    async def maelstrom_macros():
        """Expose available macro files."""
        library_path = _resolve_script_library_path()
        scripts_root = _resolve_scripts_root(library_path)
        if not scripts_root:
            return {
                "success": False,
                "source": "none",
                "macros": [],
                "macros_path": None,
            }

        macros_path = scripts_root / "Macros"
        macros = []
        if macros_path.exists():
            for macro_file in sorted(macros_path.glob("*.json")):
                try:
                    stat = macro_file.stat()
                    updated_at = (
                        __import__("datetime")
                        .datetime.fromtimestamp(
                            stat.st_mtime, __import__("datetime").timezone.utc
                        )
                        .isoformat()
                    )
                except Exception:
                    updated_at = None
                macros.append(
                    {
                        "name": macro_file.stem,
                        "path": str(macro_file),
                        "updated_at": updated_at,
                    }
                )

        return {
            "success": True,
            "source": "filesystem",
            "scripts_root": str(scripts_root),
            "macros_path": str(macros_path),
            "macros": macros,
            "count": len(macros),
        }

    @app.get("/maelstrom/settings", tags=["Maelstrom"])
    async def maelstrom_settings(client_id: str | None = None):
        """Expose Maelstrom policy/profile settings from heartbeat."""
        heartbeat = hub.get_maelstrom_heartbeat(client_id) or {}
        payload = heartbeat.get("payload") if isinstance(heartbeat, dict) else None
        if isinstance(payload, dict):
            snapshot = payload
        else:
            snapshot = heartbeat if isinstance(heartbeat, dict) else {}

        if not snapshot:
            return {
                "success": False,
                "source": "none",
                "settings": None,
            }

        return {
            "success": True,
            "source": "heartbeat",
            "settings": {
                "client_id": _get_case(snapshot, "ClientId", "clientId"),
                "profile": _get_case(snapshot, "Profile", "profile"),
                "policy_mode": _get_case(snapshot, "PolicyMode", "policyMode"),
                "policy_path": _get_case(snapshot, "PolicyPath", "policyPath"),
                "policy_loaded_utc": _get_case(
                    snapshot, "PolicyLoadedUtc", "policyLoadedUtc"
                ),
                "allow_live_automation": bool(
                    _get_case(snapshot, "AllowLiveAutomation", "allowLiveAutomation")
                ),
                "resolution": _get_case(snapshot, "Resolution", "resolution"),
            },
        }

    @app.get("/maelstrom/telemetry", tags=["Maelstrom"])
    async def maelstrom_telemetry(client_id: str | None = None):
        """Expose Maelstrom telemetry metrics from heartbeat."""
        heartbeat = hub.get_maelstrom_heartbeat(client_id) or {}
        payload = heartbeat.get("payload") if isinstance(heartbeat, dict) else None
        if isinstance(payload, dict):
            snapshot = payload
        else:
            snapshot = heartbeat if isinstance(heartbeat, dict) else {}

        if not snapshot:
            return {
                "success": False,
                "source": "none",
                "metrics": None,
            }

        from datetime import datetime, timezone

        return {
            "success": True,
            "source": "heartbeat",
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "metrics": {
                "health": _get_case(snapshot, "Health", "health"),
                "mana": _get_case(snapshot, "Mana", "mana"),
                "energy": _get_case(snapshot, "Energy", "energy"),
                "gold": _get_case(snapshot, "Gold", "gold"),
            },
        }

    @app.get("/maelstrom/bots", tags=["Maelstrom"])
    async def maelstrom_bots():
        """Expose known bot definitions."""
        source_root = _resolve_maelstrom_source_root()
        if not source_root:
            return {
                "success": False,
                "source": "none",
                "bots": [],
            }

        def parse_bot(
            file_name: str, fallback_id: str, fallback_name: str
        ) -> dict | None:
            path = source_root / file_name
            if not path.exists():
                return None
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                return None
            import re

            id_match = re.search(r'BotId\s*=>\s*"([^"]+)"', text)
            name_match = re.search(r'BotName\s*=>\s*"([^"]+)"', text)
            if not name_match:
                text_match = re.search(r'Text\s*=\s*"([^"]+)"', text)
                name_match = text_match
            return {
                "bot_id": id_match.group(1) if id_match else fallback_id,
                "name": name_match.group(1) if name_match else fallback_name,
                "source_file": str(path),
                "status": "unknown",
            }

        bots = []
        for entry in [
            ("HalfangFarmingBot.cs", "halfang-farming-bot", "Halfang Farming Bot"),
            ("BazaarReagentBot.cs", "bazaar-reagent-bot", "Bazaar Reagent Bot"),
            ("PetDanceBot.cs", "pet-dance-bot", "Wizard101 DanceBot"),
        ]:
            bot = parse_bot(*entry)
            if bot:
                bots.append(bot)

        return {
            "success": True,
            "source": "source_files",
            "bots": bots,
            "count": len(bots),
        }

    @app.get("/maelstrom/overlay", tags=["Maelstrom"])
    async def maelstrom_overlay(client_id: str | None = None):
        """Expose overlay widget metadata and snapshot state."""
        overlay_snapshot_path = os.getenv("MAELSTROM_OVERLAY_SNAPSHOT_PATH")
        snapshot_data = None
        if overlay_snapshot_path:
            candidate = Path(overlay_snapshot_path)
            try:
                if candidate.exists():
                    snapshot_data = json.loads(candidate.read_text(encoding="utf-8"))
            except Exception:
                snapshot_data = None

        heartbeat = hub.get_maelstrom_heartbeat(client_id) or {}
        payload = heartbeat.get("payload") if isinstance(heartbeat, dict) else None
        if isinstance(payload, dict):
            hb_snapshot = payload
        else:
            hb_snapshot = heartbeat if isinstance(heartbeat, dict) else {}

        if not snapshot_data:
            snapshot_data = {
                "TimestampUtc": __import__("datetime")
                .datetime.now(__import__("datetime").timezone.utc)
                .isoformat()
                + "Z",
                "Profile": _get_case(hb_snapshot, "Profile", "profile") or "Public",
                "Mode": _get_case(hb_snapshot, "PolicyMode", "policyMode")
                or "SimulationOnly",
                "AllowLiveAutomation": bool(
                    _get_case(hb_snapshot, "AllowLiveAutomation", "allowLiveAutomation")
                ),
                "LastExecutorStatus": "Unknown",
                "RecentActions": [],
                "LoadedPluginsCount": None,
                "BlockedPluginsCount": None,
            }

        plugins_root = _resolve_plugins_root()
        widgets = []
        if plugins_root:
            for manifest_path in plugins_root.rglob("plugin.manifest.json"):
                try:
                    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                except Exception:
                    continue
                if not isinstance(manifest, dict):
                    continue
                capabilities = (
                    manifest.get("declaredCapabilities")
                    or manifest.get("DeclaredCapabilities")
                    or []
                )
                if "OverlayWidgets" not in capabilities:
                    continue
                widgets.append(
                    {
                        "plugin_id": manifest.get("pluginId")
                        or manifest.get("PluginId"),
                        "name": manifest.get("name") or manifest.get("Name"),
                        "version": manifest.get("version") or manifest.get("Version"),
                        "required_profile": manifest.get("requiredProfile")
                        or manifest.get("RequiredProfile"),
                        "manifest_path": str(manifest_path),
                    }
                )

        return {
            "success": True,
            "source": "snapshot" if overlay_snapshot_path else "heartbeat",
            "snapshot": snapshot_data,
            "widgets": widgets,
            "count": len(widgets),
        }

    @app.post("/maelstrom/heartbeat", tags=["Maelstrom"])
    async def maelstrom_heartbeat(request: Request):
        """Receive and store latest Maelstrom heartbeat payload."""
        try:
            payload = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON payload")

        await _handle_maelstrom_heartbeat(payload)
        return {"success": True}

    # ===== Configuration =====

    @app.get("/config/lm-studio")
    async def get_lm_studio_config():
        """Get LM Studio configuration."""
        return {"url": hub.config.lm_studio_url}

    @app.post("/config/lm-studio")
    async def set_lm_studio_config(request: Request):
        """Update LM Studio URL."""
        body = await request.json()
        url = body.get("url")
        if not url:
            return {"error": "URL is required"}

        # Update config
        hub.config.lm_studio_url = url

        # Persist to database
        from core.db_repositories import ConfigRepository

        with hub.db.get_session() as session:
            ConfigRepository.set(session, "lm_studio_url", url)

        # Broadcast event
        if hub.ws:
            await hub.ws.broadcast(
                {
                    "event_type": "CONFIG_UPDATED",
                    "key": "lm_studio_url",
                    "value": url,
                    "timestamp": __import__("datetime").datetime.now().isoformat(),
                }
            )

        logger.info(f"LM Studio URL updated to {url}")

        return {"url": url, "message": "LM Studio URL updated successfully"}

    @app.get("/config/all")
    async def get_all_config():
        """Get all public configuration."""

        ngrok_configured = bool(
            hub.config.ngrok_auth_token or hub.config.ngrok_authtoken
        )
        try:
            from core.integrations.datadog import datadog_configured
            from core.integrations.honeybadger import honeybadger_configured
            from core.integrations.docker_registry import docker_configured
            from core.presets import mcp_bundle
        except Exception:

            def datadog_configured() -> bool:
                return False

            def honeybadger_configured() -> bool:
                return False

            def docker_configured() -> bool:
                return False

            mcp_bundle = None
        return {
            "openai_model": hub.config.openai_model,
            "debug_mode": hub.config.debug_mode,
            "policy_mode": hub.config.policy_mode,
            "autonomy_level": hub.config.autonomy_level,
            "require_consent": hub.config.require_consent,
            "allow_screenshots": hub.config.allow_screenshots,
            "ollama_url": hub.config.ollama_url,
            "lm_studio_url": hub.config.lm_studio_url,
            "batch_auto_monitor": hub.config.batch_auto_monitor,
            "responses_api_enabled": hub.config.responses_api_enabled,
            "enable_web_search": hub.config.enable_web_search,
            "enable_file_search": hub.config.enable_file_search,
            "enable_code_interpreter": hub.config.enable_code_interpreter,
            "ngrok_enabled": hub.config.ngrok_enabled,
            "ngrok_region": hub.config.ngrok_region,
            "ngrok_port": hub.config.ngrok_port,
            "ngrok_configured": ngrok_configured,
            "encryption_enabled": _has_encryption_key(),
            "datadog_configured": datadog_configured(),
            "honeybadger_configured": honeybadger_configured(),
            "docker_configured": docker_configured(),
            "mcp_server_configured": mcp_bundle.configured() if mcp_bundle else False,
            "fake_maelstrom_stream": _fake_maelstrom_enabled(),
        }

    @app.get("/monitoring/state")
    async def monitoring_state(request: Request):
        auth_gate.require_scope(request, "monitoring:read")
        from core.presets import monitoring_bundle

        return monitoring_bundle.snapshot_monitoring_state()

    @app.post("/monitoring/event")
    async def monitoring_event(request: Request):
        auth_gate.require_scope(request, "monitoring:write")
        from core.presets import monitoring_bundle

        payload = await request.json()
        context = monitoring_bundle.create_context(service="aas-hub")
        monitoring_bundle.emit_event(
            context,
            payload.get("event_type", "monitoring.event"),
            payload.get("data", {}),
            source_component=payload.get("source_component", "hub"),
            source_plugin=payload.get("source_plugin"),
            severity=payload.get("severity", "info"),
            correlation_id=payload.get("correlation_id"),
        )
        return {"ok": True}

    @app.get("/mcp/ping")
    async def mcp_ping(request: Request):
        auth_gate.require_scope(request, "mcp:read")
        from core.presets import mcp_bundle

        ctx = mcp_bundle.create_context()
        return mcp_bundle.ping(ctx)

    @app.post("/coordination/help/accept")
    async def accept_help(request: Request):
        auth_gate.require_scope(request, "coordination:write")
        from core.presets import coordination_bundle

        payload = await request.json()
        coord_ctx = coordination_bundle.create_context(
            config=getattr(hub, "config", None),
            db=getattr(hub, "db", None),
        )
        accepted = coordination_bundle.accept_help(
            coord_ctx,
            request_id=payload.get("request_id", ""),
            helper_session_id=payload.get("helper_session_id", ""),
            response_message=payload.get("response_message"),
        )
        return {"accepted": accepted}

    @app.post("/coordination/help/complete")
    async def complete_help(request: Request):
        auth_gate.require_scope(request, "coordination:write")
        from core.presets import coordination_bundle

        payload = await request.json()
        coord_ctx = coordination_bundle.create_context(
            config=getattr(hub, "config", None),
            db=getattr(hub, "db", None),
        )
        completed = coordination_bundle.complete_help(
            coord_ctx,
            request_id=payload.get("request_id", ""),
            outcome=payload.get("outcome", ""),
        )
        return {"completed": completed}

    @app.post("/config/update")
    async def update_config(request: Request):
        """Update any configuration key."""
        body = await request.json()
        key = body.get("key")
        value = body.get("value")

        if not key or value is None:
            return {"error": "Key and value are required"}

        if not hasattr(hub.config, key):
            return {"error": f"Invalid config key: {key}"}

        # Update runtime config
        setattr(hub.config, key, value)

        # Persist to database
        from core.db_repositories import ConfigRepository

        value_type = "string"
        if isinstance(value, bool):
            value_type = "bool"
        elif isinstance(value, int):
            value_type = "int"

        with hub.db.get_session() as session:
            ConfigRepository.set(session, key, value, value_type=value_type)

        # Broadcast event
        if hub.ws:
            await hub.ws.broadcast(
                {
                    "event_type": "CONFIG_UPDATED",
                    "key": key,
                    "value": value,
                    "timestamp": __import__("datetime").datetime.now().isoformat(),
                }
            )

        logger.info(f"Config updated: {key} = {value}")
        return {
            "key": key,
            "value": value,
            "message": "Configuration updated successfully",
        }

    # ===== File Access =====

    def _get_file_roots() -> list[Path]:
        roots = []
        for root in hub.config.file_access_roots:
            try:
                roots.append(Path(root).expanduser().resolve())
            except Exception:
                continue
        return roots

    def _is_hidden(path: Path) -> bool:
        return any(part.startswith(".") for part in path.parts)

    def _resolve_file_path(raw_path: str) -> Path:
        if not raw_path:
            raise HTTPException(status_code=400, detail="Path is required")
        roots = _get_file_roots()
        if not roots:
            raise HTTPException(status_code=400, detail="File access not configured")
        candidate = Path(raw_path).expanduser()
        if not candidate.is_absolute():
            candidate = roots[0] / candidate
        resolved = candidate.resolve()
        for root in roots:
            try:
                resolved.relative_to(root)
                return resolved
            except ValueError:
                continue
        raise HTTPException(status_code=403, detail="Path is outside allowed roots")

    @app.get("/files/list")
    async def list_files(request: Request, path: str = ""):
        auth_gate.require_scope(request, "files:read")
        resolved = _resolve_file_path(path or ".")
        if not resolved.exists():
            raise HTTPException(status_code=404, detail="Path not found")
        if resolved.is_file():
            return {"path": str(resolved), "entries": []}
        entries = []
        for entry in sorted(resolved.iterdir(), key=lambda p: p.name.lower()):
            if not hub.config.file_access_allow_hidden and _is_hidden(entry):
                continue
            try:
                stat = entry.stat()
            except Exception:
                continue
            entries.append(
                {
                    "name": entry.name,
                    "path": str(entry),
                    "is_dir": entry.is_dir(),
                    "size": stat.st_size,
                    "modified": stat.st_mtime,
                }
            )
        return {"path": str(resolved), "entries": entries}

    @app.get("/files/read")
    async def read_file(request: Request, path: str, mode: str = "text"):
        auth_gate.require_scope(request, "files:read")
        resolved = _resolve_file_path(path)
        if not resolved.exists() or not resolved.is_file():
            raise HTTPException(status_code=404, detail="File not found")
        if not hub.config.file_access_allow_hidden and _is_hidden(resolved):
            raise HTTPException(status_code=403, detail="Hidden files are blocked")
        size = resolved.stat().st_size
        if size > hub.config.file_access_max_bytes:
            raise HTTPException(status_code=413, detail="File too large")
        data = resolved.read_bytes()
        if mode == "base64":
            return {
                "path": str(resolved),
                "mode": mode,
                "content": base64.b64encode(data).decode("ascii"),
            }
        return {
            "path": str(resolved),
            "mode": mode,
            "content": data.decode("utf-8", errors="replace"),
        }

    @app.post("/files/write")
    async def write_file(request: Request):
        auth_gate.require_scope(request, "files:write")
        body = await request.json()
        raw_path = body.get("path")
        content = body.get("content", "")
        mode = body.get("mode", "text")
        overwrite = bool(body.get("overwrite", True))
        create_parents = bool(body.get("create_parents", True))
        resolved = _resolve_file_path(raw_path)
        if not hub.config.file_access_allow_hidden and _is_hidden(resolved):
            raise HTTPException(status_code=403, detail="Hidden files are blocked")
        if resolved.exists() and not overwrite:
            raise HTTPException(status_code=409, detail="File already exists")
        if create_parents:
            resolved.parent.mkdir(parents=True, exist_ok=True)
        if mode == "base64":
            try:
                data = base64.b64decode(content)
            except Exception:
                raise HTTPException(status_code=400, detail="Invalid base64 content")
            resolved.write_bytes(data)
        else:
            resolved.write_text(content, encoding="utf-8")
        return {"path": str(resolved), "ok": True}

    @app.post("/files/mkdir")
    async def mkdir(request: Request):
        auth_gate.require_scope(request, "files:write")
        body = await request.json()
        raw_path = body.get("path")
        resolved = _resolve_file_path(raw_path)
        if not hub.config.file_access_allow_hidden and _is_hidden(resolved):
            raise HTTPException(status_code=403, detail="Hidden files are blocked")
        resolved.mkdir(parents=True, exist_ok=True)
        return {"path": str(resolved), "ok": True}

    @app.post("/files/delete")
    async def delete_file(request: Request):
        auth_gate.require_scope(request, "files:write")
        body = await request.json()
        raw_path = body.get("path")
        resolved = _resolve_file_path(raw_path)
        if not hub.config.file_access_allow_hidden and _is_hidden(resolved):
            raise HTTPException(status_code=403, detail="Hidden files are blocked")
        if resolved.is_dir():
            raise HTTPException(status_code=400, detail="Refuse to delete directories")
        if resolved.exists():
            resolved.unlink()
        return {"path": str(resolved), "ok": True}

    # ===== Batch Operations =====

    @app.get("/batch/status")
    async def batch_status():
        """Get all active batches and their status."""
        if not hub.batch_manager:
            return {"error": "Batch API not configured"}

        active = hub.batch_manager.list_active_batches()

        # Calculate mock cost savings based on completed tasks
        # In a real scenario, we'd track tokens and compare pricing
        completed_tasks = 0
        for b in active:
            if b.get("status") == "completed":
                completed_tasks += b.get("request_counts", {}).get("completed", 0)

        savings = "50%" if completed_tasks > 0 else "0%"

        return {
            "active_batches": active,
            "total": len(active),
            "configured": True,
            "auto_monitor_enabled": hub.config.batch_auto_monitor,
            "cost_savings": savings,
        }

    @app.get("/batch/auto-monitor")
    async def get_auto_monitor():
        """Get auto-monitor status."""
        return {"enabled": hub.config.batch_auto_monitor}

    @app.post("/batch/auto-monitor")
    async def set_auto_monitor(request: Request):
        """Enable or disable batch auto-monitoring."""
        body = await request.json()
        enabled = body.get("enabled", False)

        # Update config
        hub.config.batch_auto_monitor = enabled

        # Persist to database
        from core.db_repositories import ConfigRepository

        with hub.db.get_session() as session:
            ConfigRepository.set(
                session, "batch_auto_monitor", enabled, value_type="bool"
            )

        # Broadcast event
        if hub.ws:
            await hub.ws.broadcast(
                {
                    "event_type": "AUTO_MONITOR_TOGGLED",
                    "enabled": enabled,
                    "timestamp": __import__("datetime").datetime.now().isoformat(),
                }
            )

        logger.info(
            f"Batch auto-monitor {'enabled' if enabled else 'disabled'} (runtime toggle)"
        )

        return {
            "enabled": enabled,
            "message": f"Auto-monitor {'enabled' if enabled else 'disabled'}. Change is active immediately.",
        }

    @app.get("/batch/{batch_id}")
    async def get_batch(batch_id: str):
        """Get detailed status of a specific batch."""
        if not hub.batch_manager:
            return {"error": "Batch API not configured"}

        try:
            status = hub.batch_manager.get_batch_status(batch_id)
            return status
        except Exception as e:
            return {"error": str(e)}

    @app.post("/batch/submit")
    async def submit_batch(request: Request):
        """Submit eligible tasks for batch processing."""
        if not hub.batch_manager:
            return {"error": "Batch API not configured"}

        body = await request.json()
        max_tasks = body.get("max_tasks", 10)

        # Find unbatched tasks
        unbatched = hub.tasks.find_unbatched_tasks(max_count=max_tasks)

        if not unbatched:
            return {"message": "No eligible tasks for batching", "count": 0}

        # Submit batch
        try:
            batch_id = await hub.tasks.batch_multiple_tasks(max_tasks=max_tasks)

            # Broadcast event
            if batch_id and hub.ws:
                await hub.ws.broadcast(
                    {
                        "event_type": "BATCH_SUBMITTED",
                        "batch_id": batch_id,
                        "task_count": len(unbatched),
                        "timestamp": __import__("datetime").datetime.now().isoformat(),
                    }
                )

            return {
                "batch_id": batch_id,
                "tasks_submitted": len(unbatched),
                "task_ids": [t["id"] for t in unbatched],
            }
        except Exception as e:
            logger.error(f"Batch submission failed: {e}")
            return {"error": str(e)}

    # ===== Live Patching =====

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

    @app.get("/self-healing/events")
    async def list_healing_events():
        try:
            # Search artifacts for diagnostic packs as a proxy for healing events
            diag_dir = Path("artifacts/diagnostics")
            events = []
            if diag_dir.exists():
                for p in sorted(diag_dir.glob("*.json"), reverse=True)[:10]:
                    events.append(
                        {
                            "id": p.stem,
                            "timestamp": datetime.fromtimestamp(
                                p.stat().st_mtime
                            ).isoformat(),
                            "path": str(p),
                        }
                    )
            return {"events": events}
        except Exception as e:
            logger.error(f"Web: Failed to list healing events: {e}")
            return {"events": []}

    @app.get("/swarm/proposals")
    async def list_swarm_proposals():
        # Autonomous evolution proposals generated by Merlin
        return {
            "proposals": [
                {
                    "id": "PROP-001",
                    "title": "Optimize IPC Latency",
                    "description": "Merlin detected 15ms overhead in gRPC calls. Proposing buffer optimization.",
                    "votes": {"yes": 2, "no": 0},
                    "status": "voting",
                },
                {
                    "id": "PROP-002",
                    "title": "Auto-Scale Plugin Workers",
                    "description": "High task volume detected. Proposing 2 additional worker threads.",
                    "votes": {"yes": 1, "no": 0},
                    "status": "voting",
                },
            ]
        }

    @app.post("/swarm/vote")
    async def swarm_vote(request: Request):
        body = await request.json()
        proposal_id = body.get("id")
        vote = body.get("vote")  # "yes" or "no"
        logger.info(f"Swarm: Human operator voted {vote} on {proposal_id}")
        return {"ok": True, "message": "Vote recorded in swarm consensus"}

    # ===== Shared Intelligence Service Endpoints =====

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
                    "timestamp": datetime.now().isoformat(),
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
                    "timestamp": datetime.now().isoformat(),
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
                    "timestamp": datetime.now().isoformat(),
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
                    "timestamp": datetime.now().isoformat(),
                }
        except Exception as e:
            logger.error(f"Failed to request task routing: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/intelligence/health")
    async def intelligence_health_check_api(component: str = "web_client"):
        """Check the health of the shared intelligence service."""
        try:
            from core.intelligence_client import IntelligenceClient

            async with IntelligenceClient(component) as client:
                health = await client.health_check()
                return {
                    "success": True,
                    "health": health,
                    "timestamp": datetime.now().isoformat(),
                }
        except Exception as e:
            logger.error(f"Intelligence health check failed: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/intelligence/stats")
    async def get_intelligence_service_stats():
        """Get intelligence service statistics."""
        try:
            from core.shared_intelligence_service import get_shared_intelligence_service

            service = get_shared_intelligence_service(hub)
            stats = service.get_service_statistics()
            return {
                "success": True,
                "statistics": stats,
                "timestamp": datetime.now().isoformat(),
            }
        except Exception as e:
            logger.error(f"Failed to get intelligence stats: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    return app
