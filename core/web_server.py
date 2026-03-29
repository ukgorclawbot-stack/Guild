import os
import json
import asyncio
import base64
import contextlib
import httpx
import inspect
import secrets
import uuid
from urllib.parse import urlencode
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, Optional, List, cast
from asyncio.subprocess import PIPE
from fastapi import FastAPI, Request, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, FileResponse, StreamingResponse
from loguru import logger
from core.managers import ManagerHub
from core.paths import (
    artifacts_dir,
    docs_dir,
    logs_dir as repo_logs_dir,
    public_dir as repo_public_dir,
    repo_root,
)
from core.ws_manager import setup_websocket_routes, manager as ws_manager
from core.observability import configure_otel
from core.security.auth import AuthGate
from core.phase2 import get_phase2_registry
from core.coordination.routes import build_coordination_router
from core.runtime_service_toggles import RuntimeServiceToggles
from core.web.public import register_public_routes
from core.web.middleware import (
    register_auth_middleware,
    register_cors_middleware,
    register_honeybadger_middleware,
)
from core.monitoring.multi_region import get_multi_region_monitor
from core.plugin_stability_integration import get_integration_engine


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
    oauth_state_cache: Dict[str, Dict[str, Any]] = {}
    wizwiki_zone_cache: Dict[str, Any] = {"data": None, "path": None}
    schema_path = docs_dir() / "maelstrom_snapshot.schema.json"
    logs_dir = repo_logs_dir()
    system_status_path = repo_root() / "SYSTEM_STATUS.json"
    auth_dir = artifacts_dir() / "auth"
    session_store_path = auth_dir / "sessions.json"
    ui_imaging_dir = Path(
        os.getenv(
            "AAS_UI_IMAGING_DIR",
            artifacts_dir() / "ui_audits",
        )
    )
    phase2_registry = get_phase2_registry()
    phase2_component_map = {
        "window_capture": (phase2_registry.window_capture, "capture_frame"),
        "input_replay": (phase2_registry.input_replay, "record_event"),
        "feature_store": (phase2_registry.feature_store, "write_features"),
        "demo_capture": (phase2_registry.demo_capture, "record_event"),
        "annotation": (phase2_registry.annotation, "record_annotation"),
        "dataset_registry": (phase2_registry.dataset_registry, "register_dataset"),
        "imitation_models": (phase2_registry.imitation_models, "register_model"),
        "training_pipeline": (phase2_registry.training_pipeline, "run_stage"),
        "sequence_modeling": (phase2_registry.sequence_modeling, "add_sample"),
        "action_space": (phase2_registry.action_space, "register_action"),
        "reward_model": (phase2_registry.reward_model, "record_preference"),
        "policy_evaluator": (phase2_registry.policy_evaluator, "record_report"),
        "safety_constraints": (phase2_registry.safety_constraints, "register_rule"),
        "sim2real": (phase2_registry.sim2real, "record_run"),
        "active_learning": (phase2_registry.active_learning, "record_failure"),
        "sandbox": (phase2_registry.sandbox, "record_snapshot"),
        "human_review": (phase2_registry.human_review, "record_item"),
        "bc_improvement": (phase2_registry.bc_improvement, "record_variant"),
        "skills": (phase2_registry.skills, "register_skill"),
        "curriculum": (phase2_registry.curriculum, "add_stage"),
        "multi_agent": (phase2_registry.multi_agent, "record_message"),
        "task_planning": (phase2_registry.task_planning, "record_plan"),
        "memory": (phase2_registry.memory, "record_memory"),
        "deployment": (phase2_registry.deployment, "record_deployment"),
    }

    def _load_session_store() -> Dict[str, Any]:
        if not session_store_path.exists():
            return {"tokens": {}}
        try:
            data = json.loads(session_store_path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "tokens" in data:
                return data
        except Exception as exc:
            logger.warning(f"Failed to load session store: {exc}")
        return {"tokens": {}}

    def _persist_session_store(data: Dict[str, Any]) -> None:
        try:
            auth_dir.mkdir(parents=True, exist_ok=True)
            session_store_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception as exc:
            logger.warning(f"Failed to persist session store: {exc}")

    def _register_session_token(
        token: str,
        *,
        subject: str,
        scopes: List[str],
        provider: str,
        user: Optional[Dict[str, Any]] = None,
    ) -> None:
        store = _load_session_store()
        tokens = store.setdefault("tokens", {})
        tokens[token] = {
            "subject": subject,
            "scopes": scopes,
            "provider": provider,
            "user": user or {},
            "created_at": datetime.utcnow().isoformat(),
        }
        _persist_session_store(store)

    session_store = _load_session_store()
    for token, entry in session_store.get("tokens", {}).items():
        scopes = entry.get("scopes") or ["*"]
        auth_gate._tokens[token] = scopes
    if auth_gate._tokens:
        auth_gate._has_auth = True

    def _is_log_file(path: Path) -> bool:
        name = path.name.lower()
        return name.endswith((".log", ".err.log", ".out.log", ".json"))

    def _tail_lines(path: Path, max_lines: int, max_bytes: int = 200_000) -> List[str]:
        if max_lines <= 0:
            return []
        try:
            size = path.stat().st_size
            read_size = min(size, max_bytes)
            with path.open("rb") as handle:
                if size > read_size:
                    handle.seek(-read_size, os.SEEK_END)
                data = handle.read().decode("utf-8", errors="replace")
            lines = data.splitlines()
            return lines[-max_lines:]
        except Exception as exc:
            return [f"[error] {exc}"]

    def _collect_logs(max_files: int, max_lines: int) -> List[Dict[str, Any]]:
        if not logs_dir.exists():
            return []
        files = [
            path for path in logs_dir.iterdir() if path.is_file() and _is_log_file(path)
        ]
        files.sort(key=lambda path: path.stat().st_mtime, reverse=True)
        payload = []
        for path in files[:max_files]:
            try:
                stats = path.stat()
                payload.append(
                    {
                        "name": path.name,
                        "path": str(path),
                        "size_bytes": stats.st_size,
                        "updated_at": datetime.fromtimestamp(
                            stats.st_mtime
                        ).isoformat(),
                        "tail": _tail_lines(path, max_lines=max_lines),
                    }
                )
            except Exception as exc:
                payload.append(
                    {
                        "name": path.name,
                        "path": str(path),
                        "error": str(exc),
                        "tail": [],
                    }
                )
        return payload

    def _iter_ui_images(limit: int = 50) -> List[Dict[str, Any]]:
        if not ui_imaging_dir.exists():
            return []
        extensions = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
        entries: List[Dict[str, Any]] = []
        for path in ui_imaging_dir.rglob("*"):
            if not path.is_file():
                continue
            if path.suffix.lower() not in extensions:
                continue
            try:
                stats = path.stat()
                entries.append(
                    {
                        "name": path.name,
                        "path": str(path.relative_to(ui_imaging_dir)).replace(
                            "\\", "/"
                        ),
                        "size_bytes": stats.st_size,
                        "updated_at": datetime.fromtimestamp(
                            stats.st_mtime
                        ).isoformat(),
                    }
                )
            except Exception as exc:
                logger.debug(f"Failed to inspect ui image {path}: {exc}")
        entries.sort(key=lambda item: item.get("updated_at", ""), reverse=True)
        return entries[:limit]

    def _resolve_ui_image(path_value: str) -> Path:
        candidate = (ui_imaging_dir / path_value).resolve()
        try:
            candidate.relative_to(ui_imaging_dir.resolve())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Invalid path") from exc
        if not candidate.exists() or not candidate.is_file():
            raise HTTPException(status_code=404, detail="File not found")
        return candidate

    def _get_agent_gateway():
        gateway = hub.agent_gateway
        if gateway is None:
            raise HTTPException(status_code=503, detail="Agent gateway disabled")
        return gateway

    async def _dispatch_game_automation(
        command: str, payload: Optional[Dict[str, Any]] = None
    ) -> Any:
        try:
            ipc_bridge = hub.ipc
        except Exception as exc:
            logger.error(f"Web: IPC bridge unavailable for game automation: {exc}")
            raise HTTPException(status_code=503, detail="IPC bridge unavailable")
        try:
            return await ipc_bridge.dispatch_command(command, payload or {})
        except Exception as exc:
            logger.error(f"Web: Game automation command failed: {exc}")
            raise HTTPException(status_code=500, detail=str(exc))

    register_cors_middleware(app)

    public_dir = repo_public_dir()
    register_public_routes(app, public_dir=public_dir)

    register_auth_middleware(app, auth_gate=auth_gate)
    register_honeybadger_middleware(app)

    # WebSocket routes
    setup_websocket_routes(app)
    hub.ws = ws_manager
    app.include_router(build_coordination_router(hub))

    # Include optimization endpoints
    try:
        from core.web_server_optimization_endpoints import router as optimization_router

        app.include_router(optimization_router)
    except ImportError as e:
        logger.warning(f"Could not load optimization endpoints: {e}")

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

    @app.get("/phase2/components")
    async def phase2_components():
        return {"components": sorted(phase2_component_map.keys())}

    @app.get("/phase2/telemetry")
    async def phase2_telemetry():
        return {"telemetry": phase2_registry.snapshot()}

    @app.get("/phase2/{component}/records")
    async def phase2_component_records(component: str):
        entry = phase2_component_map.get(component)
        if not entry:
            raise HTTPException(status_code=404, detail="Unknown Phase 2 component")
        service = entry[0]
        if not hasattr(service, "list_records"):
            raise HTTPException(
                status_code=400, detail="Component does not expose records"
            )
        return {"records": service.list_records()}

    @app.get("/phase2/{component}/latest")
    async def phase2_component_latest(component: str):
        entry = phase2_component_map.get(component)
        if not entry:
            raise HTTPException(status_code=404, detail="Unknown Phase 2 component")
        service = entry[0]
        if not hasattr(service, "latest"):
            raise HTTPException(
                status_code=400, detail="Component does not expose latest"
            )
        return {"record": service.latest()}

    @app.post("/phase2/{component}/record")
    async def phase2_component_record(component: str, payload: Dict[str, Any]):
        entry = phase2_component_map.get(component)
        if not entry:
            raise HTTPException(status_code=404, detail="Unknown Phase 2 component")
        service, method_name = entry
        method = getattr(service, method_name, None)
        if method is None:
            raise HTTPException(status_code=400, detail="Component method unavailable")
        result = method(payload)
        return {"result": result}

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

    @app.get("/swarm/nodes/list")
    async def swarm_nodes_list():
        try:
            nodes = hub.list_swarm_nodes()
            return {"nodes": nodes, "count": len(nodes)}
        except Exception as e:
            logger.error(f"Web: Failed to list swarm nodes: {e}")
            raise HTTPException(status_code=500, detail="Failed to list swarm nodes")

    @app.post("/swarm/nodes/register")
    async def swarm_nodes_register(request: Request):
        try:
            payload = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON payload")

        if not isinstance(payload, dict):
            raise HTTPException(status_code=400, detail="Invalid registration payload")

        node_id = payload.get("node_id") or payload.get("id")
        if not node_id:
            raise HTTPException(status_code=400, detail="node_id required")
        node_type = payload.get("node_type") or "external_system"
        capabilities = payload.get("capabilities") or []
        if not isinstance(capabilities, list):
            capabilities = []
        metadata = payload.get("metadata") or {}
        intelligence_level = payload.get("intelligence_level")

        try:
            node = hub.register_swarm_node(
                node_id=str(node_id),
                node_type=str(node_type),
                capabilities=[str(cap) for cap in capabilities],
                metadata=metadata if isinstance(metadata, dict) else {},
                intelligence_level=intelligence_level,
            )
            return {"ok": True, "node": node}
        except Exception as e:
            logger.error(f"Web: Failed to register swarm node {node_id}: {e}")
            raise HTTPException(status_code=500, detail="Failed to register swarm node")

    @app.post("/swarm/nodes/heartbeat")
    async def swarm_nodes_heartbeat(request: Request):
        try:
            payload = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON payload")

        if not isinstance(payload, dict):
            raise HTTPException(status_code=400, detail="Invalid heartbeat payload")

        node_id = payload.get("node_id") or payload.get("id")
        if not node_id:
            raise HTTPException(status_code=400, detail="node_id required")
        metadata = payload.get("metadata") or {}
        capabilities = payload.get("capabilities")
        node_type = payload.get("node_type")

        try:
            result = hub.heartbeat_swarm_node(
                node_id=str(node_id),
                metadata=metadata if isinstance(metadata, dict) else {},
                capabilities=capabilities if isinstance(capabilities, list) else None,
                node_type=str(node_type) if node_type else None,
            )
            return {"ok": True, "result": result}
        except Exception as e:
            logger.error(f"Web: Failed to heartbeat swarm node {node_id}: {e}")
            raise HTTPException(
                status_code=500, detail="Failed to heartbeat swarm node"
            )

    @app.get("/tasks")
    async def list_tasks():
        try:
            return hub.tasks.get_all_tasks()
        except Exception as e:
            logger.error(f"Web: Failed to list tasks: {e}")
            raise HTTPException(status_code=500, detail="Failed to retrieve tasks")

    @app.get("/guild/tasks")
    async def list_guild_tasks():
        try:
            return hub.tasks.get_all_tasks()
        except Exception as e:
            logger.error(f"Web: Failed to list guild tasks: {e}")
            raise HTTPException(
                status_code=500, detail="Failed to retrieve guild tasks"
            )

    @app.get("/guild/status")
    async def guild_status():
        try:
            kernel = hub.guild_kernel
            adapter = kernel.primary_adapter() if kernel else None
            runtime = hub.guild_hive_runtime
            if runtime is None and hasattr(hub, "module_registry"):
                try:
                    runtime = hub.module_registry.hives.get("guild")
                except Exception:
                    runtime = None
            adapters = [item.get_status() for item in kernel.adapters] if kernel else []
            hive = None
            if hasattr(hub, "module_hives"):
                hive = hub.module_hives.hives.get("guild")
            return {
                "ok": True,
                "kernel": kernel.health() if kernel else None,
                "adapter": adapter.get_status() if adapter else None,
                "adapters": adapters,
                "runtime": runtime.status() if runtime else None,
                "hive": hive.status() if hive else None,
            }
        except Exception as e:
            logger.error(f"Web: Failed to load guild status: {e}")
            raise HTTPException(
                status_code=500, detail="Failed to retrieve guild status"
            )

    @app.get("/tasks/{task_id}")
    async def get_task(task_id: str):
        try:
            payload = hub.tasks.get_all_tasks()
            tasks = payload.get("tasks", [])
            task = next((t for t in tasks if t.get("id") == task_id), None)
            if not task:
                raise HTTPException(status_code=404, detail="Task not found")
            return {"ok": True, "task": task}
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Web: Failed to fetch task {task_id}: {e}")
            raise HTTPException(status_code=500, detail="Failed to retrieve task")

    @app.get("/guild/tasks/{task_id}")
    async def get_guild_task(task_id: str):
        try:
            payload = hub.tasks.get_all_tasks()
            tasks = payload.get("tasks", [])
            task = next((t for t in tasks if t.get("id") == task_id), None)
            if not task:
                raise HTTPException(status_code=404, detail="Task not found")
            return {"ok": True, "task": task}
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Web: Failed to fetch guild task {task_id}: {e}")
            raise HTTPException(status_code=500, detail="Failed to retrieve guild task")

    @app.post("/guild/tasks/{task_id}/update")
    async def update_guild_task(task_id: str, request: Request):
        try:
            payload = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON payload")

        if not isinstance(payload, dict):
            raise HTTPException(status_code=400, detail="Invalid update payload")

        try:
            result = hub.tasks.update_task_fields(task_id, payload)
            if not result.get("ok"):
                error = result.get("error", "update_failed")
                if error == "task_not_found":
                    raise HTTPException(status_code=404, detail="Task not found")
                raise HTTPException(status_code=400, detail=error)
            task = hub.tasks.get_task_status(task_id)
            return {"ok": True, "task": task, "result": result}
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Web: Failed to update guild task {task_id}: {e}")
            raise HTTPException(status_code=500, detail="Failed to update guild task")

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

    @app.api_route(
        "/merlin/operations/{path:path}", methods=["GET", "POST", "PUT", "DELETE"]
    )
    async def merlin_operations_proxy(request: Request, path: str = ""):
        """Proxy Merlin operations to the local Merlin service."""
        # Use the configured Merlin API URL or fallback to localhost:8001
        base_url = os.getenv("MERLIN_API_URL", "http://127.0.0.1:8001").rstrip("/")
        url = f"{base_url}/merlin/operations/{path}"

        # Keep query parameters
        if request.url.query:
            url += f"?{request.url.query}"

        # Propagate headers
        headers = dict(request.headers)
        headers.pop("host", None)
        headers.pop("content-length", None)

        # Add Merlin API Key if available
        if "X-Merlin-Key" not in headers:
            merlin_key = os.getenv("MERLIN_API_KEY", "merlin-secret-key")
            headers["X-Merlin-Key"] = merlin_key

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                req_method = request.method
                req_content = await request.body()

                res = await client.request(
                    method=req_method, url=url, headers=headers, content=req_content
                )

                # Return the response as-is
                return StreamingResponse(
                    res.aiter_bytes(),
                    status_code=res.status_code,
                    headers=dict(res.headers),
                )
        except Exception as e:
            logger.error(f"Web: Merlin proxy failed for {path}: {e}")
            raise HTTPException(status_code=502, detail=f"Merlin proxy error: {e}")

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
            plugins = hub.plugin_inventory.list_nodes()
            for plugin in plugins:
                plugin.setdefault(
                    "runtime_installed", plugin.get("source") == "runtime"
                )
            return {"plugins": plugins}
        except Exception as e:
            logger.error(f"Web: Failed to list plugins: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    async def _invoke_plugin_command(
        plugin_id: str, command: str, args: Optional[Dict[str, Any]] = None
    ) -> Any:
        args = args or {}
        runtime = getattr(hub, "plugin_runtime", None)
        if runtime is not None:
            try:
                installed = runtime.list_installed()
                if plugin_id in installed:
                    return await runtime.invoke_command(plugin_id, command, args)
            except Exception:
                pass

        manager = hub.plugin_manager
        manager.discover()
        instance = manager.get_plugin(plugin_id)
        if instance is None:
            instance = await manager.start_plugin(plugin_id)
        if instance is None:
            raise HTTPException(status_code=404, detail="Plugin not found")
        commands = getattr(instance, "commands", None)
        if callable(commands):
            commands = commands()
        if not isinstance(commands, dict) or command not in commands:
            raise HTTPException(status_code=404, detail="Command not found")
        handler = commands[command]
        try:
            result = handler(**args)
        except TypeError:
            result = handler(args)
        if asyncio.iscoroutine(result) or inspect.isawaitable(result):
            result = await result
        return result

    @app.post("/plugins/{plugin_id}/command")
    async def invoke_plugin_command(plugin_id: str, request: Request):
        body = await request.json()
        command = body.get("command")
        args = body.get("args") or {}
        if not command:
            raise HTTPException(status_code=400, detail="command is required")
        try:
            result = await _invoke_plugin_command(plugin_id, command, args)
            return {"ok": True, "result": result}
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Web: Failed to invoke plugin command: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/plugins/inventory")
    async def plugin_inventory():
        try:
            return {"plugins": hub.plugin_inventory.list_nodes()}
        except Exception as e:
            logger.error(f"Web: Failed to list plugin inventory: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/plugins/status")
    async def plugin_inventory_status():
        try:
            return {"status": hub.plugin_inventory.status()}
        except Exception as e:
            logger.error(f"Web: Failed to get plugin inventory status: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/capabilities")
    async def capability_registry():
        try:
            return {"capabilities": hub.plugin_inventory.list_capabilities()}
        except Exception as e:
            logger.error(f"Web: Failed to list capabilities: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/capabilities/providers")
    async def capability_providers():
        try:
            providers: Dict[str, List[Dict[str, Any]]] = {}
            summary = {
                "modules": 0,
                "plugin_local": 0,
                "plugin_runtime": 0,
                "capabilities": 0,
            }

            module_registry = getattr(hub, "module_registry", None)
            if module_registry is not None:
                summary["modules"] = len(module_registry.hives)
                for module_id, hive in module_registry.hives.items():
                    try:
                        caps = (
                            hive.kernel.capabilities() if hive and hive.kernel else []
                        )
                    except Exception:
                        caps = []
                    if not caps:
                        continue
                    provider = {
                        "id": module_id,
                        "type": "module",
                        "display_name": getattr(hive.kernel, "display_name", module_id)
                        if hive and getattr(hive, "kernel", None)
                        else module_id,
                        "module_id": module_id,
                    }
                    for cap in caps:
                        if not cap:
                            continue
                        providers.setdefault(cap, []).append(provider)

            plugin_local_ids: set[str] = set()
            plugin_runtime_ids: set[str] = set()
            try:
                nodes = hub.plugin_inventory.list_nodes()
            except Exception:
                nodes = []
            for node in nodes:
                node_id = node.get("id")
                if not node_id:
                    continue
                source = str(node.get("source") or "").lower()
                provider_type = (
                    "plugin_runtime" if source == "runtime" else "plugin_local"
                )
                if provider_type == "plugin_runtime":
                    plugin_runtime_ids.add(node_id)
                else:
                    plugin_local_ids.add(node_id)
                caps = node.get("capabilities") or []
                if not caps:
                    continue
                provider = {
                    "id": node_id,
                    "type": provider_type,
                    "source": source,
                    "display_name": node.get("name") or node_id,
                    "hive": node.get("hive"),
                }
                for cap in caps:
                    if not cap:
                        continue
                    providers.setdefault(cap, []).append(provider)

            summary["plugin_local"] = len(plugin_local_ids)
            summary["plugin_runtime"] = len(plugin_runtime_ids)
            summary["capabilities"] = len(providers)
            return {"providers": providers, "summary": summary}
        except Exception as e:
            logger.error(f"Web: Failed to list capability providers: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/stability/metrics")
    async def stability_metrics():
        try:
            return get_integration_engine().get_lane_d_export()
        except Exception as e:
            logger.error(f"Web: Failed to get stability metrics: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/stability/reset")
    async def stability_reset():
        try:
            get_integration_engine().reset_metrics()
            return {"ok": True}
        except Exception as e:
            logger.error(f"Web: Failed to reset stability metrics: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/stability/config/{plugin_name}")
    async def stability_update_config(plugin_name: str, config: Dict[str, Any]):
        try:
            get_integration_engine().update_plugin_config(plugin_name, config)
            return {"ok": True}
        except Exception as e:
            logger.error(
                f"Web: Failed to update stability config for {plugin_name}: {e}"
            )
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/stability/stress-test/{plugin_name}")
    async def stability_stress_test(plugin_name: str, iterations: int = 20):
        try:
            # Running as thread since it takes time
            return await asyncio.to_thread(
                get_integration_engine().run_stress_test,
                plugin_name,
                iterations=iterations,
            )
        except Exception as e:
            logger.error(f"Web: Stability stress test failed: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/stability/auto-tune/{plugin_name}")
    async def stability_auto_tune(plugin_name: str):
        try:
            return await asyncio.to_thread(
                get_integration_engine().auto_tune_plugin, plugin_name
            )
        except Exception as e:
            logger.error(f"Web: Stability auto-tune failed: {e}")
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
            ref = body.get("ref") or body.get("re") or "main"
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
            ref = body.get("ref") or body.get("re")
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
    async def list_plugin_updates(
        plugin_id: Optional[str] = None,
        respect_auto_update: bool = False,
    ):
        try:
            updates = await hub.plugin_runtime.check_updates(plugin_id=plugin_id)
            if respect_auto_update:
                updates = [u for u in updates if u.get("auto_update")]
            return {"updates": updates}
        except Exception as e:
            logger.error(f"Web: Failed to check plugin updates: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/plugins/updates")
    async def apply_plugin_updates(request: Request):
        try:
            body = await request.json()
            plugin_id = body.get("id") or body.get("plugin_id")
            respect_auto_update = bool(
                body.get("respect_auto_update") or body.get("auto_only")
            )
            check_only = bool(body.get("check_only") or body.get("check"))
            if check_only:
                updates = await hub.plugin_runtime.check_updates(plugin_id=plugin_id)
                if respect_auto_update:
                    updates = [u for u in updates if u.get("auto_update")]
                return {"updates": updates}
            results = await hub.plugin_runtime.update_plugins(
                plugin_id=plugin_id, respect_auto_update=respect_auto_update
            )
            return {"ok": True, "results": results}
        except Exception as e:
            logger.error(f"Web: Failed to apply plugin updates: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/game_automation/imitation/status")
    async def game_imitation_status():
        return await _dispatch_game_automation("game.imitation.status", {})

    @app.post("/game_automation/imitation/start")
    async def game_imitation_start(request: Request):
        try:
            body = await request.json()
        except Exception:
            body = {}
        if body is not None and not isinstance(body, dict):
            raise HTTPException(status_code=400, detail="Payload must be a JSON object")
        return await _dispatch_game_automation("game.imitation.start", body or {})

    @app.post("/game_automation/imitation/stop")
    async def game_imitation_stop():
        return await _dispatch_game_automation("game.imitation.stop", {})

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

    def _normalize_llm_base(value: Optional[str], fallback: str) -> str:
        return (value or fallback).rstrip("/")

    def _coerce_chat_history(raw: Any, max_items: int = 12) -> List[Dict[str, str]]:
        if not isinstance(raw, list):
            return []
        messages: List[Dict[str, str]] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            role = str(item.get("role") or "").strip().lower()
            content = str(item.get("content") or "").strip()
            if not role or not content:
                continue
            if role not in {"user", "assistant", "system"}:
                continue
            messages.append({"role": role, "content": content})
            if len(messages) >= max_items:
                break
        return messages

    def _extract_chat_text(payload: Any) -> str:
        if isinstance(payload, dict):
            for key in ("response", "reply", "message", "content", "text"):
                value = payload.get(key)
                if isinstance(value, str) and value.strip():
                    return value.strip()
            # OpenAI-style response
            choices = payload.get("choices")
            if isinstance(choices, list) and choices:
                first = choices[0] or {}
                if isinstance(first, dict):
                    message = first.get("message")
                    if isinstance(message, dict):
                        content = message.get("content")
                        if isinstance(content, str) and content.strip():
                            return content.strip()
                    text = first.get("text")
                    if isinstance(text, str) and text.strip():
                        return text.strip()
        if isinstance(payload, str):
            return payload.strip()
        return ""

    def _local_agent_base(payload: Optional[Dict[str, Any]] = None) -> str:
        payload = payload or {}
        host = payload.get("local_agent_host") or os.getenv(
            "AAS_LOCAL_AGENT_HOST", "127.0.0.1"
        )
        port = payload.get("local_agent_port") or os.getenv(
            "AAS_LOCAL_AGENT_PORT", "8031"
        )
        return f"http://{host}:{port}"

    def _local_agent_token(payload: Optional[Dict[str, Any]] = None) -> Optional[str]:
        payload = payload or {}
        return payload.get("local_agent_token") or os.getenv("AAS_LOCAL_AGENT_TOKEN")

    def _strip_local_agent_fields(payload: Dict[str, Any]) -> Dict[str, Any]:
        reserved = {
            "via",
            "local_agent_host",
            "local_agent_port",
            "local_agent_token",
        }
        return {key: value for key, value in payload.items() if key not in reserved}

    async def _iter_local_agent_stream(path: str, payload: Dict[str, Any]):
        body = _strip_local_agent_fields(payload)
        body["stream"] = True
        base = _local_agent_base(payload)
        token = _local_agent_token(payload)
        headers = {"Accept": "text/event-stream", "Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream(
                "POST", f"{base}{path}", json=body, headers=headers
            ) as response:
                response.raise_for_status()
                async for chunk in response.aiter_bytes():
                    if chunk:
                        yield chunk

    async def _local_agent_post_json(
        path: str, payload: Dict[str, Any], timeout_s: float = 60.0
    ) -> Dict[str, Any]:
        body = _strip_local_agent_fields(payload)
        base = _local_agent_base(payload)
        token = _local_agent_token(payload)
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        async with httpx.AsyncClient(timeout=timeout_s) as client:
            res = await client.post(f"{base}{path}", json=body, headers=headers)
            res.raise_for_status()
            if not res.content:
                return {}
            return res.json()

    def _docker_cli_cmd(args: List[str]) -> List[str]:
        script = Path.cwd() / "scripts" / "docker.sh"
        if script.exists():
            return ["bash", str(script), *args]
        return ["docker", *args]

    def _stream_local_agent(path: str, payload: Dict[str, Any]) -> StreamingResponse:
        return StreamingResponse(
            _iter_local_agent_stream(path, payload), media_type="text/event-stream"
        )

    async def _fetch_json(url: str, timeout_s: float = 6.0) -> dict:
        async with httpx.AsyncClient(timeout=timeout_s) as client:
            res = await client.get(url)
            res.raise_for_status()
            return res.json()

    async def _invoke_integration(
        capability: str,
        payload: Optional[Dict[str, Any]] = None,
        provider: Optional[str] = None,
    ) -> Dict[str, Any]:
        try:
            result = await hub.capability_router.invoke(
                capability, args=payload or {}, provider=provider
            )
            return {"ok": True, "result": result}
        except Exception as exc:
            logger.error(f"Web: Integration invoke failed for {capability}: {exc}")
            raise HTTPException(status_code=500, detail=str(exc))

    async def _list_ollama_models() -> list:
        base = _normalize_llm_base(hub.config.ollama_url, "http://localhost:11434")
        data = await _fetch_json(f"{base}/api/tags", timeout_s=4.0)
        return data.get("models", []) if isinstance(data, dict) else []

    async def _list_lm_studio_models() -> list:
        base = _normalize_llm_base(hub.config.lm_studio_url, "http://localhost:1234")
        data = await _fetch_json(f"{base}/v1/models", timeout_s=4.0)
        if isinstance(data, dict):
            return data.get("data") or data.get("models") or []
        return []

    @app.get("/llm/ollama/models")
    async def list_ollama_models():
        base = _normalize_llm_base(hub.config.ollama_url, "http://localhost:11434")
        try:
            models = await _list_ollama_models()
            return {
                "success": True,
                "provider": "ollama",
                "url": base,
                "models": models,
            }
        except Exception as exc:
            return {
                "success": False,
                "provider": "ollama",
                "url": base,
                "models": [],
                "error": str(exc),
            }

    @app.get("/llm/lm-studio/models")
    async def list_lm_studio_models():
        base = _normalize_llm_base(hub.config.lm_studio_url, "http://localhost:1234")
        try:
            models = await _list_lm_studio_models()
            return {
                "success": True,
                "provider": "lm_studio",
                "url": base,
                "models": models,
            }
        except Exception as exc:
            return {
                "success": False,
                "provider": "lm_studio",
                "url": base,
                "models": [],
                "error": str(exc),
            }

    @app.post("/llm/warm")
    async def warm_llm_models(request: Request):
        body = await request.json()
        provider = (body.get("provider") or "").strip().lower()
        payload_models = body.get("models") if isinstance(body, dict) else None
        results: List[Dict[str, Any]] = []

        async def warm_ollama(models: List[str]) -> None:
            if not models:
                return
            base = _normalize_llm_base(hub.config.ollama_url, "http://localhost:11434")
            async with httpx.AsyncClient(timeout=30.0) as client:
                for model_name in models:
                    try:
                        chat_payload = {
                            "model": model_name,
                            "messages": [{"role": "user", "content": "warmup"}],
                            "stream": False,
                        }
                        res = await client.post(f"{base}/api/chat", json=chat_payload)
                        if res.status_code >= 400:
                            gen_payload = {
                                "model": model_name,
                                "prompt": "warmup",
                                "stream": False,
                            }
                            res = await client.post(
                                f"{base}/api/generate", json=gen_payload
                            )
                        res.raise_for_status()
                        results.append(
                            {"provider": "ollama", "model": model_name, "ok": True}
                        )
                    except Exception as exc:
                        results.append(
                            {
                                "provider": "ollama",
                                "model": model_name,
                                "ok": False,
                                "error": str(exc),
                            }
                        )

        async def warm_lm_studio(models: List[str]) -> None:
            if not models:
                return
            base = _normalize_llm_base(
                hub.config.lm_studio_url, "http://localhost:1234"
            )
            async with httpx.AsyncClient(timeout=30.0) as client:
                for model_name in models:
                    try:
                        payload = {
                            "model": model_name,
                            "messages": [{"role": "user", "content": "warmup"}],
                            "temperature": 0.2,
                        }
                        res = await client.post(
                            f"{base}/v1/chat/completions", json=payload
                        )
                        res.raise_for_status()
                        results.append(
                            {
                                "provider": "lm_studio",
                                "model": model_name,
                                "ok": True,
                            }
                        )
                    except Exception as exc:
                        results.append(
                            {
                                "provider": "lm_studio",
                                "model": model_name,
                                "ok": False,
                                "error": str(exc),
                            }
                        )

        if provider:
            models = payload_models if isinstance(payload_models, list) else []
            if provider == "ollama":
                await warm_ollama([str(m) for m in models])
            elif provider in {"lm_studio", "lm-studio"}:
                await warm_lm_studio([str(m) for m in models])
            else:
                raise HTTPException(status_code=400, detail="Unknown provider")
        else:
            ollama_models = body.get("ollama_models") or []
            lm_studio_models = body.get("lm_studio_models") or []
            if isinstance(ollama_models, list):
                await warm_ollama([str(m) for m in ollama_models])
            if isinstance(lm_studio_models, list):
                await warm_lm_studio([str(m) for m in lm_studio_models])

        return {"ok": True, "results": results}

    @app.get("/integrations/lmstudio/status")
    async def integration_lmstudio_status(
        provider: str | None = None,
        local_agent_host: str | None = None,
        local_agent_port: int | None = None,
        local_agent_token: str | None = None,
    ):
        payload = {
            "local_agent_host": local_agent_host,
            "local_agent_port": local_agent_port,
            "local_agent_token": local_agent_token,
        }
        payload = {k: v for k, v in payload.items() if v is not None}
        return await _invoke_integration("lmstudio.status", payload, provider)

    @app.get("/integrations/lmstudio/models")
    async def integration_lmstudio_models(
        provider: str | None = None,
        via: str | None = None,
        local_agent_host: str | None = None,
        local_agent_port: int | None = None,
        local_agent_token: str | None = None,
    ):
        payload = {
            "via": via,
            "local_agent_host": local_agent_host,
            "local_agent_port": local_agent_port,
            "local_agent_token": local_agent_token,
        }
        payload = {k: v for k, v in payload.items() if v is not None}
        return await _invoke_integration("lmstudio.models", payload, provider)

    @app.get("/integrations/lmstudio/models/download/status")
    async def integration_lmstudio_models_download_status(
        provider: str | None = None,
        via: str | None = None,
        local_agent_host: str | None = None,
        local_agent_port: int | None = None,
        local_agent_token: str | None = None,
    ):
        payload = {
            "via": via,
            "local_agent_host": local_agent_host,
            "local_agent_port": local_agent_port,
            "local_agent_token": local_agent_token,
        }
        payload = {k: v for k, v in payload.items() if v is not None}
        return await _invoke_integration(
            "lmstudio.models.download.status", payload, provider
        )

    @app.post("/integrations/lmstudio/models/{action}")
    async def integration_lmstudio_model_action(action: str, request: Request):
        body = await request.json()
        action = action.strip().lower()
        if action not in {"load", "unload", "download"}:
            raise HTTPException(status_code=400, detail="invalid lmstudio action")
        return await _invoke_integration(f"lmstudio.models.{action}", body)

    @app.post("/integrations/lmstudio/chat")
    async def integration_lmstudio_chat(request: Request):
        body = await request.json()
        return await _invoke_integration("lmstudio.chat", body)

    @app.post("/integrations/lmstudio/openai/responses")
    async def integration_lmstudio_openai_responses(request: Request):
        body = await request.json()
        return await _invoke_integration("lmstudio.openai.responses", body)

    @app.post("/integrations/lmstudio/anthropic/messages")
    async def integration_lmstudio_anthropic_messages(request: Request):
        body = await request.json()
        return await _invoke_integration("lmstudio.anthropic.messages", body)

    @app.post("/integrations/lmstudio/proxy")
    async def integration_lmstudio_proxy(request: Request):
        body = await request.json()
        return await _invoke_integration("lmstudio.proxy", body)

    @app.post("/integrations/lmstudio/openai/responses/stream")
    async def integration_lmstudio_openai_responses_stream(request: Request):
        body = await request.json()
        return _stream_local_agent("/lmstudio/openai/responses", body)

    @app.post("/integrations/lmstudio/proxy/stream")
    async def integration_lmstudio_proxy_stream(request: Request):
        body = await request.json()
        return _stream_local_agent("/lmstudio/proxy", body)

    async def _ws_stream_local_agent(
        websocket: WebSocket, request_id: str, path: str, payload: Dict[str, Any]
    ) -> None:
        try:
            async for chunk in _iter_local_agent_stream(path, payload):
                text = chunk.decode("utf-8", errors="ignore")
                if text:
                    await websocket.send_json(
                        {"type": "stream", "id": request_id, "data": text}
                    )
            await websocket.send_json({"type": "done", "id": request_id})
        except Exception as exc:
            await websocket.send_json(
                {"type": "error", "id": request_id, "error": str(exc)}
            )

    async def _ws_json_local_agent(
        websocket: WebSocket, request_id: str, path: str, payload: Dict[str, Any]
    ) -> None:
        try:
            data = await _local_agent_post_json(path, payload)
            await websocket.send_json(
                {"type": "response", "id": request_id, "data": data}
            )
        except Exception as exc:
            await websocket.send_json(
                {"type": "error", "id": request_id, "error": str(exc)}
            )

    @app.websocket("/integrations/lmstudio/ws")
    async def integration_lmstudio_ws(websocket: WebSocket) -> None:
        await websocket.accept()
        try:
            while True:
                message = await websocket.receive_json()
                req_type = message.get("type")
                request_id = message.get("id") or uuid.uuid4().hex
                payload = message.get("payload") or {}
                stream = bool(message.get("stream") or payload.get("stream"))

                if req_type == "ping":
                    await websocket.send_json({"type": "pong", "id": request_id})
                    continue
                if req_type in {"openai_chat", "openai-chat"}:
                    if stream:
                        await _ws_stream_local_agent(
                            websocket,
                            request_id,
                            "/lmstudio/openai/chat-completions",
                            payload,
                        )
                    else:
                        await _ws_json_local_agent(
                            websocket,
                            request_id,
                            "/lmstudio/openai/chat-completions",
                            payload,
                        )
                    continue
                if req_type in {"openai_responses", "openai-responses"}:
                    if stream:
                        await _ws_stream_local_agent(
                            websocket,
                            request_id,
                            "/lmstudio/openai/responses",
                            payload,
                        )
                    else:
                        await _ws_json_local_agent(
                            websocket,
                            request_id,
                            "/lmstudio/openai/responses",
                            payload,
                        )
                    continue
                if req_type in {"anthropic_messages", "anthropic-messages"}:
                    if stream:
                        await _ws_stream_local_agent(
                            websocket,
                            request_id,
                            "/lmstudio/anthropic/messages",
                            payload,
                        )
                    else:
                        await _ws_json_local_agent(
                            websocket,
                            request_id,
                            "/lmstudio/anthropic/messages",
                            payload,
                        )
                    continue
                if req_type == "proxy":
                    if stream:
                        await _ws_stream_local_agent(
                            websocket, request_id, "/lmstudio/proxy", payload
                        )
                    else:
                        await _ws_json_local_agent(
                            websocket, request_id, "/lmstudio/proxy", payload
                        )
                    continue

                await websocket.send_json(
                    {"type": "error", "id": request_id, "error": "Unknown type"}
                )
        except WebSocketDisconnect:
            return

    @app.get("/integrations/docker/status")
    async def integration_docker_status(
        provider: str | None = None,
        via: str | None = None,
        local_agent_host: str | None = None,
        local_agent_port: int | None = None,
        local_agent_token: str | None = None,
    ):
        payload = {
            "via": via,
            "local_agent_host": local_agent_host,
            "local_agent_port": local_agent_port,
            "local_agent_token": local_agent_token,
        }
        payload = {k: v for k, v in payload.items() if v is not None}
        return await _invoke_integration("docker.status", payload, provider)

    @app.get("/integrations/docker/ps")
    async def integration_docker_ps(
        provider: str | None = None,
        via: str | None = None,
        all: bool = False,
        local_agent_host: str | None = None,
        local_agent_port: int | None = None,
        local_agent_token: str | None = None,
    ):
        payload = {
            "all": all,
            "via": via,
            "local_agent_host": local_agent_host,
            "local_agent_port": local_agent_port,
            "local_agent_token": local_agent_token,
        }
        payload = {k: v for k, v in payload.items() if v is not None}
        return await _invoke_integration("docker.ps", payload, provider)

    @app.get("/integrations/docker/images")
    async def integration_docker_images(
        provider: str | None = None,
        via: str | None = None,
        all: bool = False,
        local_agent_host: str | None = None,
        local_agent_port: int | None = None,
        local_agent_token: str | None = None,
    ):
        payload = {
            "all": all,
            "via": via,
            "local_agent_host": local_agent_host,
            "local_agent_port": local_agent_port,
            "local_agent_token": local_agent_token,
        }
        payload = {k: v for k, v in payload.items() if v is not None}
        return await _invoke_integration("docker.images", payload, provider)

    @app.get("/integrations/docker/stats")
    async def integration_docker_stats(
        provider: str | None = None,
        via: str | None = None,
        all: bool = False,
        local_agent_host: str | None = None,
        local_agent_port: int | None = None,
        local_agent_token: str | None = None,
    ):
        payload = {
            "all": all,
            "via": via,
            "local_agent_host": local_agent_host,
            "local_agent_port": local_agent_port,
            "local_agent_token": local_agent_token,
        }
        payload = {k: v for k, v in payload.items() if v is not None}
        return await _invoke_integration("docker.stats", payload, provider)

    @app.post("/integrations/docker/logs")
    async def integration_docker_logs(request: Request):
        body = await request.json()
        return await _invoke_integration("docker.logs", body)

    @app.get("/integrations/docker/logs/stream")
    async def integration_docker_logs_stream(
        container: str,
        tail: int | None = 200,
        since: str | None = None,
        timestamps: bool = False,
        via: str | None = None,
    ):
        if via and via == "local_agent":
            raise HTTPException(
                status_code=400, detail="streaming not supported via local_agent"
            )
        if not container:
            raise HTTPException(status_code=400, detail="container required")

        args = ["logs", "-f"]
        if timestamps:
            args.append("--timestamps")
        if tail is not None:
            args.extend(["--tail", str(tail)])
        if since:
            args.extend(["--since", str(since)])
        args.append(container)
        cmd = _docker_cli_cmd(args)

        async def iter_logs():
            try:
                proc = await asyncio.create_subprocess_exec(
                    *cmd, stdout=PIPE, stderr=PIPE
                )
            except FileNotFoundError:
                yield b"event: error\ndata: docker_cli_not_found\n\n"
                return
            try:
                while True:
                    line = await proc.stdout.readline()
                    if not line:
                        break
                    text = line.decode("utf-8", errors="ignore").rstrip("\r\n")
                    if text:
                        yield f"data: {text}\n\n".encode("utf-8")
                stderr = await proc.stderr.read()
                if stderr:
                    detail = stderr.decode("utf-8", errors="ignore")
                    if detail:
                        yield f"event: error\ndata: {detail}\n\n".encode("utf-8")
            except asyncio.CancelledError:
                pass
            finally:
                if proc.returncode is None:
                    with contextlib.suppress(Exception):
                        proc.terminate()
                        await proc.wait()

        return StreamingResponse(iter_logs(), media_type="text/event-stream")

    @app.post("/integrations/docker/inspect")
    async def integration_docker_inspect(request: Request):
        body = await request.json()
        return await _invoke_integration("docker.inspect", body)

    @app.post("/integrations/docker/exec")
    async def integration_docker_exec(request: Request):
        body = await request.json()
        return await _invoke_integration("docker.exec", body)

    @app.post("/integrations/docker/compose/{action}")
    async def integration_docker_compose(action: str, request: Request):
        body = await request.json()
        action = action.strip().lower()
        if action not in {"up", "down", "ps", "logs", "build", "pull"}:
            raise HTTPException(status_code=400, detail="invalid compose action")
        capability = f"docker.compose.{action}"
        return await _invoke_integration(capability, body)

    @app.post("/merlin/chat")
    async def merlin_chat(request: Request):
        try:
            body = await request.json()
            message = str(body.get("message") or "").strip()
            if not message:
                raise HTTPException(status_code=400, detail="Message is required")

            provider = (
                str(
                    body.get("provider")
                    or getattr(hub.config, "merlin_chat_provider", None)
                    or "auto"
                )
                .strip()
                .lower()
            )
            model = (
                body.get("model")
                or getattr(hub.config, "merlin_chat_model", None)
                or None
            )
            system_prompt = body.get("system_prompt")
            history = _coerce_chat_history(body.get("history"))

            async def call_merlin_service() -> Optional[str]:
                try:
                    from core.integrations.merlin_client import MerlinClient

                    client = MerlinClient()
                    result = await asyncio.to_thread(
                        client.chat, message, body.get("user_id", "dashboard")
                    )
                    if isinstance(result, dict) and result.get("success"):
                        return _extract_chat_text(result.get("data"))
                except Exception:
                    return None
                return None

            async def call_lm_studio(selected_model: Optional[str]) -> Optional[str]:
                base = _normalize_llm_base(
                    hub.config.lm_studio_url, "http://localhost:1234"
                )
                resolved_model = selected_model
                if not resolved_model:
                    models = await _list_lm_studio_models()
                    if models:
                        candidate = models[0]
                        if isinstance(candidate, dict):
                            resolved_model = candidate.get("id")
                        elif isinstance(candidate, str):
                            resolved_model = candidate
                if not resolved_model:
                    return None
                messages = []
                if system_prompt:
                    messages.append({"role": "system", "content": str(system_prompt)})
                messages.extend(history)
                messages.append({"role": "user", "content": message})
                payload = {
                    "model": resolved_model,
                    "messages": messages,
                    "temperature": float(body.get("temperature", 0.7)),
                }
                async with httpx.AsyncClient(timeout=20.0) as client:
                    res = await client.post(f"{base}/v1/chat/completions", json=payload)
                    res.raise_for_status()
                    data = res.json()
                return _extract_chat_text(data)

            async def call_ollama(selected_model: Optional[str]) -> Optional[str]:
                base = _normalize_llm_base(
                    hub.config.ollama_url, "http://localhost:11434"
                )
                resolved_model = selected_model
                if not resolved_model:
                    models = await _list_ollama_models()
                    if models:
                        candidate = models[0]
                        if isinstance(candidate, dict):
                            resolved_model = candidate.get("name")
                        elif isinstance(candidate, str):
                            resolved_model = candidate
                if not resolved_model:
                    return None
                messages = []
                if system_prompt:
                    messages.append({"role": "system", "content": str(system_prompt)})
                messages.extend(history)
                messages.append({"role": "user", "content": message})
                payload = {
                    "model": resolved_model,
                    "messages": messages,
                    "stream": False,
                }
                async with httpx.AsyncClient(timeout=20.0) as client:
                    try:
                        res = await client.post(f"{base}/api/chat", json=payload)
                        res.raise_for_status()
                        data = res.json()
                        return _extract_chat_text(data.get("message") or data)
                    except httpx.HTTPError:
                        # Fallback to generate endpoint for older Ollama builds
                        prompt = "\n".join([m["content"] for m in messages])
                        gen_payload = {
                            "model": resolved_model,
                            "prompt": prompt,
                            "stream": False,
                        }
                        res = await client.post(
                            f"{base}/api/generate", json=gen_payload
                        )
                        res.raise_for_status()
                        data = res.json()
                        return _extract_chat_text(data)

            chosen_provider = provider
            response_text: Optional[str] = None

            if provider == "auto":
                try:
                    models = await _list_lm_studio_models()
                    if models:
                        response_text = await call_lm_studio(model)
                        chosen_provider = "lm_studio"
                except Exception:
                    response_text = None
                if not response_text:
                    try:
                        models = await _list_ollama_models()
                        if models:
                            response_text = await call_ollama(model)
                            chosen_provider = "ollama"
                    except Exception:
                        response_text = None
                if not response_text:
                    response_text = await call_merlin_service()
                    chosen_provider = "merlin"
            elif provider == "lm_studio":
                response_text = await call_lm_studio(model)
            elif provider == "ollama":
                response_text = await call_ollama(model)
            else:
                response_text = await call_merlin_service()

            if not response_text:
                raise HTTPException(status_code=502, detail="Merlin chat unavailable")

            return {
                "response": response_text,
                "provider": chosen_provider,
                "model": model,
            }
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Web: Merlin chat failed: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/tasks/{task_id}/start")
    async def start_task(task_id: str, actor: str = "Dashboard"):
        try:
            approval = hub.approvals.get_for_task(task_id, "execute")
            if approval and approval.status != "approved":
                return {
                    "ok": False,
                    "error": "execute gate pending approval",
                    "approval_id": approval.approval_id,
                }
            success = hub.tasks.claim_task(task_id=task_id, actor_name=actor)
            return {"ok": success}
        except Exception as e:
            logger.error(f"Web: Failed to start task {task_id}: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/guild/tasks/{task_id}/start")
    async def start_guild_task(task_id: str, actor: str = "Dashboard"):
        try:
            approval = hub.approvals.get_for_task(task_id, "execute")
            if approval and approval.status != "approved":
                return {
                    "ok": False,
                    "error": "execute gate pending approval",
                    "approval_id": approval.approval_id,
                }
            success = hub.tasks.claim_task(task_id=task_id, actor_name=actor)
            return {"ok": success}
        except Exception as e:
            logger.error(f"Web: Failed to start guild task {task_id}: {e}")
            raise HTTPException(status_code=500, detail=str(e))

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

    @app.post("/tasks/{task_id}/complete")
    async def complete_task(task_id: str):
        try:
            success = hub.tasks.complete_task(task_id)
            return {"ok": success}
        except Exception as e:
            logger.error(f"Web: Failed to complete task {task_id}: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/guild/tasks/{task_id}/complete")
    async def complete_guild_task(task_id: str):
        try:
            success = hub.tasks.complete_task(task_id)
            return {"ok": success}
        except Exception as e:
            logger.error(f"Web: Failed to complete guild task {task_id}: {e}")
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

    @app.get("/approvals")
    async def list_approvals(
        status: Optional[str] = None, task_id: Optional[str] = None
    ):
        """List approval requests."""
        try:
            approvals = hub.approvals.list(status=status, task_id=task_id)
            return {"ok": True, "approvals": [a.to_dict() for a in approvals]}
        except Exception as e:
            logger.error(f"Web: Failed to list approvals: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/approvals/{approval_id}")
    async def get_approval(approval_id: str):
        """Get a specific approval request."""
        approval = hub.approvals.get(approval_id)
        if not approval:
            raise HTTPException(status_code=404, detail="Approval not found")
        return {"ok": True, "approval": approval.to_dict()}

    @app.post("/approvals/request")
    async def request_approval(request: Request):
        """Request an approval gate for a task."""
        try:
            body = await request.json()
            task_id = body.get("task_id")
            gate = body.get("gate") or "claim"
            requested_by = body.get("requested_by", "web")
            targets = body.get("targets") or []
            metadata = body.get("metadata") or {}
            if not task_id:
                raise HTTPException(status_code=400, detail="task_id is required")

            approval = await hub.approvals.request(
                task_id=task_id,
                gate=gate,
                requested_by=requested_by,
                targets=targets,
                metadata=metadata,
            )
            return {"ok": True, "approval": approval.to_dict()}
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Web: Failed to request approval: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/approvals/{approval_id}/approve")
    async def approve_request(approval_id: str, request: Request):
        """Approve a pending request."""
        try:
            body = await request.json()
            decided_by = body.get("decided_by", "web")
            note = body.get("note")
            approval = await hub.approvals.approve(approval_id, decided_by, note)
            if not approval:
                raise HTTPException(status_code=404, detail="Approval not found")
            return {"ok": True, "approval": approval.to_dict()}
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Web: Failed to approve request: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/approvals/{approval_id}/reject")
    async def reject_request(approval_id: str, request: Request):
        """Reject a pending request."""
        try:
            body = await request.json()
            decided_by = body.get("decided_by", "web")
            note = body.get("note")
            approval = await hub.approvals.reject(approval_id, decided_by, note)
            if not approval:
                raise HTTPException(status_code=404, detail="Approval not found")
            return {"ok": True, "approval": approval.to_dict()}
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Web: Failed to reject request: {e}")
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

    @app.get("/registry/nodes")
    async def registry_nodes():
        try:
            return {"nodes": hub.plugin_inventory.list_nodes()}
        except Exception as e:
            logger.error(f"Web: Failed to list registry nodes: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/registry/capabilities")
    async def registry_capabilities():
        try:
            return {"capabilities": hub.plugin_inventory.list_capabilities()}
        except Exception as e:
            logger.error(f"Web: Failed to list registry capabilities: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/registry/status")
    async def registry_status():
        try:
            return {"status": hub.plugin_inventory.status()}
        except Exception as e:
            logger.error(f"Web: Failed to list registry status: {e}")
            raise HTTPException(status_code=500, detail=str(e))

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

    @app.get("/ui-imaging/list")
    async def ui_imaging_list(limit: int = 50):
        try:
            return {"images": _iter_ui_images(limit=max(1, min(limit, 200)))}
        except Exception as e:
            logger.error(f"Web: Failed to list ui images: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/ui-imaging/file")
    async def ui_imaging_file(path: str):
        file_path = _resolve_ui_image(path)
        return FileResponse(file_path)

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

    @app.get("/local-agent/status")
    async def local_agent_status(host: str | None = None, port: int | None = None):
        return hub.local_agent.status(host=host, port=port, check_http=True)

    @app.post("/local-agent/start")
    async def local_agent_start(request: Request):
        body = await request.json()
        result = hub.local_agent.start(
            host=body.get("host"),
            port=body.get("port"),
            token=body.get("token"),
            python_exe=body.get("python_exe"),
            log_file=body.get("log_file"),
            detached=body.get("detached", True),
            wait=body.get("wait", False),
            wait_timeout=body.get("wait_timeout", 10.0),
            env_overrides=body.get("env_overrides"),
        )
        return result

    @app.post("/local-agent/stop")
    async def local_agent_stop(request: Request):
        body = await request.json()
        return hub.local_agent.stop(
            force=body.get("force", False),
            timeout=body.get("timeout", 5.0),
        )

    @app.post("/local-agent/restart")
    async def local_agent_restart(request: Request):
        body = await request.json()
        return hub.local_agent.restart(
            host=body.get("host"),
            port=body.get("port"),
            token=body.get("token"),
            python_exe=body.get("python_exe"),
            log_file=body.get("log_file"),
            detached=body.get("detached", True),
            wait=body.get("wait", False),
            wait_timeout=body.get("wait_timeout", 10.0),
            env_overrides=body.get("env_overrides"),
        )

    @app.get("/local-agent/info")
    async def local_agent_info(host: str | None = None, port: int | None = None):
        return hub.local_agent.info(host=host, port=port)

    @app.post("/local-agent/tunnel/start")
    async def local_agent_tunnel_start(request: Request):
        body = await request.json()
        return hub.local_agent.tunnel_start(
            provider=body.get("provider"),
            funnel=body.get("funnel"),
            host=body.get("host"),
            port=body.get("port"),
            token=body.get("token"),
            roots=body.get("roots"),
            require_security=body.get("require_security", True),
        )

    @app.post("/local-agent/tunnel/stop")
    async def local_agent_tunnel_stop(request: Request):
        body = await request.json()
        return hub.local_agent.tunnel_stop(
            host=body.get("host"),
            port=body.get("port"),
            token=body.get("token"),
        )

    @app.get("/local-agent/tunnel/status")
    async def local_agent_tunnel_status(
        host: str | None = None, port: int | None = None, token: str | None = None
    ):
        return hub.local_agent.tunnel_status(host=host, port=port, token=token)

    @app.get("/tools/catalog")
    async def list_tool_catalog():
        return {"tools": hub.tool_catalog.list_tools()}

    @app.get("/tools/catalog/{tool_id}")
    async def get_tool_catalog(tool_id: str):
        tool = hub.tool_catalog.get_tool(tool_id)
        if not tool:
            raise HTTPException(status_code=404, detail="tool not found")
        return tool

    @app.post("/tools/catalog")
    async def add_tool_catalog(request: Request):
        body = await request.json()
        tool_id = body.get("tool_id")
        name = body.get("name")
        owner = body.get("owner")
        if not tool_id or not name or not owner:
            raise HTTPException(status_code=400, detail="tool_id, name, owner required")
        return hub.tool_catalog.add_tool(
            tool_id=tool_id,
            name=name,
            owner=owner,
            status=body.get("status", "proposed"),
            metadata=body.get("metadata"),
        )

    @app.post("/tools/catalog/{tool_id}/status")
    async def update_tool_status(tool_id: str, request: Request):
        body = await request.json()
        status = body.get("status")
        if not status:
            raise HTTPException(status_code=400, detail="status required")
        tool = hub.tool_catalog.update_status(tool_id, status)
        if not tool:
            raise HTTPException(status_code=404, detail="tool not found")
        return tool

    @app.get("/optimization/savings-report")
    async def optimization_savings_report(
        component_id: str | None = None, save: bool = False
    ):
        from core.optimization.savings_report import OptimizationSavingsReporter

        reporter = OptimizationSavingsReporter()
        components = (
            [c.strip() for c in component_id.split(",") if c.strip()]
            if component_id
            else None
        )
        report = reporter.build_report(components)
        if save:
            report["saved_path"] = reporter.save_report(report)
        return report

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

    swarm_proposals_path = Path("artifacts") / "swarm_proposals.json"
    swarm_seed = [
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

    def _normalize_swarm_proposal(raw: Dict[str, Any]) -> Dict[str, Any]:
        votes = raw.get("votes") or {}
        return {
            "id": raw.get("id"),
            "title": raw.get("title", "Untitled proposal"),
            "description": raw.get("description", ""),
            "votes": {
                "yes": int(votes.get("yes") or 0),
                "no": int(votes.get("no") or 0),
            },
            "status": raw.get("status", "voting"),
            "task_id": raw.get("task_id"),
            "task_error": raw.get("task_error"),
            "decided_at": raw.get("decided_at"),
        }

    def _load_swarm_proposals() -> List[Dict[str, Any]]:
        proposals: List[Dict[str, Any]] = []
        if swarm_proposals_path.exists():
            try:
                payload = json.loads(swarm_proposals_path.read_text(encoding="utf-8"))
                raw = payload.get("proposals") if isinstance(payload, dict) else payload
                if isinstance(raw, list):
                    proposals = [_normalize_swarm_proposal(item or {}) for item in raw]
            except Exception as exc:
                logger.warning(f"Swarm: Failed to read proposals: {exc}")
        if not proposals:
            proposals = [_normalize_swarm_proposal(item) for item in swarm_seed]
            _save_swarm_proposals(proposals)
        return proposals

    def _save_swarm_proposals(proposals: List[Dict[str, Any]]) -> None:
        try:
            swarm_proposals_path.parent.mkdir(parents=True, exist_ok=True)
            swarm_proposals_path.write_text(
                json.dumps({"proposals": proposals}, indent=2),
                encoding="utf-8",
            )
        except Exception as exc:
            logger.warning(f"Swarm: Failed to persist proposals: {exc}")

    bot_automations_path = Path("artifacts") / "automation" / "automations.json"
    runtime_service_toggles = getattr(hub, "runtime_service_toggles", None)
    runtime_service_estimator = getattr(hub, "runtime_service_estimator", None)
    if runtime_service_toggles is None:
        runtime_service_toggles = RuntimeServiceToggles(
            Path(
                os.getenv(
                    "AAS_RUNTIME_SERVICE_TOGGLES_FILE",
                    "artifacts/runtime_service_toggles.json",
                )
            ),
            defaults={
                "batch_auto_monitor": bool(
                    getattr(hub.config, "batch_auto_monitor", False)
                ),
                "github_loop": True,
                "ws_broadcaster": True,
                "maintenance_loop": True,
            },
        )
        with contextlib.suppress(Exception):
            setattr(hub, "runtime_service_toggles", runtime_service_toggles)

    def _normalize_bot_automation(raw: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": raw.get("id"),
            "label": raw.get("label") or raw.get("name") or raw.get("id"),
            "description": raw.get("description", ""),
            "enabled": bool(raw.get("enabled")),
            "updated_at": raw.get("updated_at"),
            "source": raw.get("source") or "custom",
        }

    def _load_bot_automations() -> List[Dict[str, Any]]:
        automations: List[Dict[str, Any]] = []
        if bot_automations_path.exists():
            try:
                payload = json.loads(bot_automations_path.read_text(encoding="utf-8"))
                raw = (
                    payload.get("automations") if isinstance(payload, dict) else payload
                )
                if isinstance(raw, list):
                    automations = [
                        _normalize_bot_automation(item or {}) for item in raw
                    ]
            except Exception as exc:
                logger.warning(f"Bot: Failed to read automations: {exc}")
        return automations

    def _save_bot_automations(automations: List[Dict[str, Any]]) -> None:
        try:
            bot_automations_path.parent.mkdir(parents=True, exist_ok=True)
            bot_automations_path.write_text(
                json.dumps({"automations": automations}, indent=2),
                encoding="utf-8",
            )
        except Exception as exc:
            logger.warning(f"Bot: Failed to persist automations: {exc}")

    def _build_builtin_automations() -> List[Dict[str, Any]]:
        services = {
            "batch_auto_monitor": bool(
                getattr(hub.config, "batch_auto_monitor", False)
            ),
            "github_loop": True,
            "ws_broadcaster": True,
            "maintenance_loop": True,
        }
        if runtime_service_toggles is not None:
            with contextlib.suppress(Exception):
                services.update(runtime_service_toggles.snapshot())

        estimates: Dict[str, Dict[str, float]] = {}
        if runtime_service_estimator is not None:
            with contextlib.suppress(Exception):
                estimates = runtime_service_estimator.estimate_savings(services)

        def _estimate(service_id: str) -> Dict[str, float]:
            row = estimates.get(service_id) or {}
            return {
                "estimated_cpu_pct": float(row.get("estimated_cpu_pct", 0.0)),
                "estimated_ram_mb": float(row.get("estimated_ram_mb", 0.0)),
            }

        batch_est = _estimate("batch_auto_monitor")
        github_est = _estimate("github_loop")
        ws_est = _estimate("ws_broadcaster")
        maintenance_est = _estimate("maintenance_loop")

        return [
            {
                "id": "batch_auto_monitor",
                "label": "Batch Auto Monitor",
                "description": "Auto-scan and submit OpenAI batch jobs.",
                "enabled": bool(services.get("batch_auto_monitor", False)),
                "source": "config",
                **batch_est,
            },
            {
                "id": "github_loop",
                "label": "GitHub Poll/Analyze Loop",
                "description": "Background GitHub polling and OpenAI reconcile loop.",
                "enabled": bool(services.get("github_loop", True)),
                "source": "runtime",
                **github_est,
            },
            {
                "id": "ws_broadcaster",
                "label": "WebSocket Broadcaster",
                "description": "Broadcast periodic health/agent updates to dashboard clients.",
                "enabled": bool(services.get("ws_broadcaster", True)),
                "source": "runtime",
                **ws_est,
            },
            {
                "id": "maintenance_loop",
                "label": "Workspace Maintenance Loop",
                "description": "Daily autonomous workspace maintenance loop.",
                "enabled": bool(services.get("maintenance_loop", True)),
                "source": "runtime",
                **maintenance_est,
            },
        ]

    async def _set_builtin_automation(automation_id: str, enabled: bool) -> bool:
        builtin_ids = {
            "batch_auto_monitor",
            "github_loop",
            "ws_broadcaster",
            "maintenance_loop",
        }
        if automation_id not in builtin_ids:
            return False

        if runtime_service_toggles is not None:
            with contextlib.suppress(Exception):
                runtime_service_toggles.set_enabled(automation_id, enabled)

        if automation_id == "batch_auto_monitor":
            hub.config.batch_auto_monitor = enabled
            from core.db_repositories import ConfigRepository

            with hub.db.get_session() as session:
                ConfigRepository.set(
                    session, "batch_auto_monitor", enabled, value_type="bool"
                )
            if hub.ws:
                await hub.ws.broadcast(
                    {
                        "event_type": "AUTO_MONITOR_TOGGLED",
                        "enabled": enabled,
                        "timestamp": datetime.now().isoformat(),
                    }
                )

        logger.info(
            f"{automation_id} {'enabled' if enabled else 'disabled'} (bot automation toggle)"
        )
        return True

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
    async def start_environment_scanner():
        """Start the active window monitoring for Mimicry Engine."""
        scanner = hub.environment_scanner
        asyncio.create_task(scanner.scan_loop(interval=1.0))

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

    def _resolve_entry_point(
        script_dir: Path, entry_point: str | None
    ) -> tuple[str | None, bool]:
        if not entry_point:
            return None, False
        entry_path = script_dir / entry_point
        if entry_path.exists():
            return entry_point, True
        # Attempt a shallow nested lookup (common for external archives).
        for child in script_dir.iterdir():
            if not child.is_dir():
                continue
            nested = child / entry_point
            if nested.exists():
                try:
                    return str(nested.relative_to(script_dir)), True
                except Exception:
                    return entry_point, True
        return entry_point, False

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
            setup_notes = []
            if not manifest.get("name"):
                validation_errors.append("Name is required")
            kind = _derive_kind(manifest)
            entry_point, entry_exists = _resolve_entry_point(
                script_dir, manifest.get("entry_point")
            )
            if not entry_point:
                if kind == "native":
                    validation_errors.append("Entry point is required")
                else:
                    note_label = "External" if kind == "external" else "Reference"
                    setup_notes.append(
                        f"{note_label} entry point not bundled; open source to continue."
                    )
            elif not entry_exists:
                if kind == "native":
                    validation_errors.append("Entry point missing")
                else:
                    note_label = "External" if kind == "external" else "Reference"
                    setup_notes.append(
                        f"{note_label} entry point not bundled; open source to continue."
                    )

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
                    "setup_notes": setup_notes,
                    "kind": kind,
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
            elif entry.get("kind") == "external":
                run_state = "External"
            elif entry.get("kind") == "reference":
                run_state = "Reference"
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

        heartbeat = hub.get_maelstrom_heartbeat() or {}
        payload = heartbeat.get("payload") if isinstance(heartbeat, dict) else None
        if isinstance(payload, dict):
            snapshot = payload
        else:
            snapshot = heartbeat if isinstance(heartbeat, dict) else {}
        active_bot = _get_case(snapshot, "ActiveBot", "activeBot", "botId", "bot_id")
        bot_running = bool(
            _get_case(snapshot, "BotRunning", "botRunning", "bot_running")
        )
        maelstrom_online = bool(snapshot)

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
            bot_id = id_match.group(1) if id_match else fallback_id
            status = "offline"
            if maelstrom_online:
                status = "idle"
            if active_bot and bot_id == active_bot:
                status = "running" if bot_running or maelstrom_online else "offline"
            return {
                "bot_id": bot_id,
                "name": name_match.group(1) if name_match else fallback_name,
                "source_file": str(path),
                "status": status,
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

    def _public_config() -> Dict[str, Any]:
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
            "self_review_enabled": getattr(hub.config, "self_review_enabled", True),
            "ollama_url": hub.config.ollama_url,
            "lm_studio_url": hub.config.lm_studio_url,
            "merlin_chat_provider": getattr(hub.config, "merlin_chat_provider", "auto"),
            "merlin_chat_model": getattr(hub.config, "merlin_chat_model", None),
            "ollama_model_pool": getattr(hub.config, "ollama_model_pool", []),
            "lm_studio_model_pool": getattr(hub.config, "lm_studio_model_pool", []),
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

    @app.get("/config/all")
    async def get_all_config():
        """Get all public configuration."""
        return _public_config()

    @app.get("/support/bundle")
    async def support_bundle(
        request: Request,
        include_logs: bool = True,
        max_lines: int = 200,
        max_files: int = 8,
    ):
        ctx = getattr(request.state, "auth", None) or auth_gate.authenticate_request(
            request
        )
        allowed = {"monitoring:read", "support:read"}
        if "*" not in ctx.scopes and not allowed.intersection(ctx.scopes):
            raise HTTPException(
                status_code=403, detail="Missing scope: monitoring:read"
            )

        max_lines = max(0, min(max_lines, 1000))
        max_files = max(0, min(max_files, 25))

        try:
            tasks_payload = hub.tasks.get_all_tasks()
        except Exception:
            tasks_payload = {"tasks": [], "total": 0, "status_counts": {}}

        try:
            agents_payload = (
                hub.collaboration.get_active_agents() if hub.collaboration else []
            )
        except Exception:
            agents_payload = []

        try:
            health_payload = await asyncio.to_thread(hub.get_health_summary)
        except Exception as exc:
            health_payload = {"error": str(exc)}

        system_status = None
        if system_status_path.exists():
            try:
                system_status = json.loads(
                    system_status_path.read_text(encoding="utf-8")
                )
            except Exception as exc:
                system_status = {"error": str(exc)}

        return {
            "generated_at": datetime.utcnow().isoformat() + "Z",
            "config": _public_config(),
            "health": health_payload,
            "tasks": {
                "total": tasks_payload.get("total", 0),
                "status_counts": tasks_payload.get("status_counts", {}),
            },
            "agents": {
                "total": len(agents_payload),
                "active": sum(
                    1 for agent in agents_payload if agent.get("active_tasks", 0) > 0
                ),
            },
            "system_status": system_status,
            "logs": (
                _collect_logs(max_files=max_files, max_lines=max_lines)
                if include_logs
                else []
            ),
        }

    @app.get("/ui/self-review/latest")
    async def ui_self_review_latest(request: Request):
        auth_gate.require_scope(request, "monitoring:read")
        manager = hub.ui_self_review
        path = getattr(manager, "latest_manifest_path", None)
        if not path or not Path(path).exists():
            return {}
        try:
            return json.loads(Path(path).read_text(encoding="utf-8"))
        except Exception as exc:
            return {"error": f"Failed to read latest self-review manifest: {exc}"}

    @app.post("/ui/self-review/run")
    async def ui_self_review_run(request: Request):
        auth_gate.require_scope(request, "monitoring:write")
        if not getattr(hub.config, "self_review_enabled", True):
            raise HTTPException(status_code=403, detail="Self-review is disabled")
        if not hub.config.allow_screenshots:
            raise HTTPException(status_code=403, detail="Screenshots are disabled")
        payload = await request.json()
        result = await asyncio.to_thread(
            hub.ui_self_review.run,
            target=payload.get("target", "mission_control"),
            app_path=payload.get("app_path"),
            window_title=payload.get("window_title"),
            panels=payload.get("panels"),
            screens=payload.get("screens"),
            dpi_scales=payload.get("dpi_scales"),
            close_on_finish=payload.get("close_on_finish", True),
            output_tag=payload.get("output_tag"),
        )
        return result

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
        context = monitoring_bundle.create_context(
            service="aas-hub", instance_id=getattr(hub.config, "instance_id", None)
        )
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
        elif isinstance(value, (list, dict)):
            value_type = "json"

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

    @app.get("/auth/github/url")
    async def github_oauth_url(request: Request, client_state: str | None = None):
        """Return the GitHub OAuth authorization URL (or fallback login URL)."""
        client_id = getattr(hub.config, "github_oauth_client_id", None)
        authorize_url = (
            getattr(hub.config, "github_oauth_authorize_url", None)
            or "https://github.com/login/oauth/authorize"
        )
        if not client_id:
            return {
                "configured": False,
                "url": "https://github.com/login",
                "message": "GitHub OAuth not configured (missing GITHUB_OAUTH_CLIENT_ID).",
            }

        redirect_uri = getattr(hub.config, "github_oauth_redirect_uri", None)
        if not redirect_uri:
            redirect_uri = str(request.base_url) + "auth/github/callback"
        scopes = getattr(hub.config, "github_oauth_scopes", None) or ""
        state = client_state or secrets.token_urlsafe(16)
        oauth_state_cache[state] = {
            "created_at": datetime.utcnow().isoformat(),
            "status": "pending",
            "token": None,
            "user": None,
            "error": None,
        }
        params = {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "scope": scopes,
            "state": state,
        }
        poll_url = str(request.base_url) + f"auth/github/session?state={state}"
        return {
            "configured": True,
            "url": f"{authorize_url}?{urlencode(params)}",
            "redirect_uri": redirect_uri,
            "state": state,
            "poll_url": poll_url,
        }

    @app.get("/auth/github/session")
    async def github_oauth_session(
        request: Request, state: str | None = None, consume: bool = False
    ):
        """Check the OAuth session state and return a token when ready."""
        if not state:
            raise HTTPException(status_code=400, detail="Missing state")
        entry = oauth_state_cache.get(state)
        if not entry:
            return {"status": "unknown"}
        status = entry.get("status") or "pending"
        payload = {
            "status": status,
            "error": entry.get("error"),
            "user": entry.get("user"),
            "token": entry.get("token"),
        }
        if consume and status == "ready":
            oauth_state_cache.pop(state, None)
        return payload

    @app.get("/auth/github/callback", response_class=HTMLResponse)
    async def github_oauth_callback(
        request: Request,
        code: str | None = None,
        state: str | None = None,
        error: str | None = None,
    ):
        """Capture GitHub OAuth callback data and exchange for a session token."""
        payload = {
            "received_at": datetime.utcnow().isoformat(),
            "code": code,
            "state": state,
            "error": error,
        }

        entry = oauth_state_cache.get(state) if state else None
        if entry is None and state:
            entry = {
                "created_at": datetime.utcnow().isoformat(),
                "status": "pending",
                "token": None,
                "user": None,
                "error": None,
            }
            oauth_state_cache[state] = entry

        if error:
            if entry is not None:
                entry.update({"status": "error", "error": error})
            headline = "GitHub login error"
            sub = "The authorization request returned an error."
        elif not code:
            if entry is not None:
                entry.update({"status": "error", "error": "missing_code"})
            headline = "GitHub login incomplete"
            sub = "Missing authorization code in the callback."
        else:
            client_id = getattr(hub.config, "github_oauth_client_id", None)
            secret_raw = getattr(hub.config, "github_oauth_client_secret", None)
            client_secret = (
                secret_raw.get_secret_value()
                if hasattr(secret_raw, "get_secret_value")
                else secret_raw
            )
            if not client_id or not client_secret:
                if entry is not None:
                    entry.update({"status": "error", "error": "missing_client_secret"})
                headline = "GitHub login not configured"
                sub = "Missing OAuth client ID or secret."
            else:
                redirect_uri = getattr(hub.config, "github_oauth_redirect_uri", None)
                if not redirect_uri:
                    redirect_uri = str(request.base_url) + "auth/github/callback"
                token_payload = {
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "code": code,
                    "redirect_uri": redirect_uri,
                    "state": state,
                }
                access_token = None
                token_error = None
                user: Dict[str, Any] = {}
                try:
                    async with httpx.AsyncClient(timeout=10) as client:
                        token_res = await client.post(
                            "https://github.com/login/oauth/access_token",
                            data=token_payload,
                            headers={"Accept": "application/json"},
                        )
                        token_data = token_res.json()
                        access_token = token_data.get("access_token")
                        token_error = token_data.get("error") or token_data.get(
                            "error_description"
                        )
                        if access_token:
                            user_res = await client.get(
                                "https://api.github.com/user",
                                headers={
                                    "Accept": "application/vnd.github+json",
                                    "Authorization": f"Bearer {access_token}",
                                },
                            )
                            if user_res.status_code == 200:
                                user = user_res.json()
                            email_res = await client.get(
                                "https://api.github.com/user/emails",
                                headers={
                                    "Accept": "application/vnd.github+json",
                                    "Authorization": f"Bearer {access_token}",
                                },
                            )
                            if email_res.status_code == 200:
                                emails = email_res.json()
                                primary = next(
                                    (
                                        item
                                        for item in emails
                                        if item.get("primary") and item.get("email")
                                    ),
                                    None,
                                )
                                if primary and primary.get("email"):
                                    user.setdefault("email", primary["email"])
                except Exception as exc:
                    token_error = str(exc)

                if not access_token:
                    if entry is not None:
                        entry.update(
                            {
                                "status": "error",
                                "error": token_error or "token_exchange_failed",
                            }
                        )
                    headline = "GitHub login failed"
                    sub = token_error or "Token exchange failed."
                else:
                    session_token = secrets.token_urlsafe(32)
                    subject = f"github:{user.get('login') or user.get('id') or 'user'}"
                    scopes = ["*"]
                    _register_session_token(
                        session_token,
                        subject=subject,
                        scopes=scopes,
                        provider="github",
                        user=user,
                    )
                    auth_gate._tokens[session_token] = scopes
                    auth_gate._has_auth = True
                    if entry is not None:
                        entry.update(
                            {
                                "status": "ready",
                                "token": session_token,
                                "user": user,
                                "error": None,
                            }
                        )
                    payload["token"] = session_token
                    payload["user"] = user
                    headline = "GitHub login complete"
                    sub = "Authorization succeeded. You can return to Mission Control."

        try:
            auth_dir.mkdir(parents=True, exist_ok=True)
            (auth_dir / "github_oauth_callback.json").write_text(
                json.dumps(payload, indent=2),
                encoding="utf-8",
            )
        except Exception as exc:
            logger.warning(f"Failed to persist GitHub OAuth callback: {exc}")

        body = f"""
        <html>
          <head>
            <title>Mission Control GitHub Login</title>
            <style>
              body {{ font-family: Arial, sans-serif; background:#0f172a; color:#e2e8f0; padding:32px; }}
              .card {{ background:#111827; border:1px solid #1e293b; border-radius:12px; padding:24px; max-width:720px; }}
              h1 {{ margin:0 0 12px 0; font-size:20px; }}
              p {{ margin:0 0 16px 0; color:#94a3b8; }}
              pre {{ background:#0b1220; padding:12px; border-radius:8px; color:#e2e8f0; overflow:auto; }}
            </style>
          </head>
          <body>
            <div class="card">
              <h1>{headline}</h1>
              <p>{sub}</p>
              <pre>{json.dumps(payload, indent=2)}</pre>
              <p>You can close this window and return to Mission Control.</p>
            </div>
          </body>
        </html>
        """
        response = HTMLResponse(body)
        if entry and entry.get("token"):
            response.set_cookie(
                "aas_token",
                entry["token"],
                httponly=True,
                samesite="lax",
            )
        return response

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

        active = []
        try:
            active = await asyncio.wait_for(
                asyncio.to_thread(hub.batch_manager.list_active_batches), timeout=3.0
            )
        except Exception as exc:
            logger.warning(f"Batch status lookup failed or timed out: {exc}")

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

    @app.get("/batch/summary")
    async def batch_summary():
        """Return aggregate batch monitoring stats without hitting remote APIs."""
        summary_path = Path("artifacts/batch/monitor_state.json")
        if summary_path.exists():
            try:
                payload = json.loads(summary_path.read_text(encoding="utf-8"))
                stats = payload.get("stats") or {}
                return {
                    "batches_submitted": stats.get("batches_submitted", 0),
                    "batches_completed": stats.get("batches_completed", 0),
                    "tasks_processed": stats.get("tasks_processed", 0),
                    "total_cost_saved": stats.get("total_cost_saved", 0),
                }
            except Exception as exc:
                logger.warning(f"Failed to read batch summary: {exc}")

        # Fallback: base summary on active batches (no remote calls).
        active = []
        try:
            active = await asyncio.wait_for(
                asyncio.to_thread(hub.batch_manager.list_active_batches), timeout=2.0
            )
        except Exception:
            active = []
        return {
            "batches_submitted": len(active),
            "batches_completed": 0,
            "tasks_processed": 0,
            "total_cost_saved": 0,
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
        proposals = _load_swarm_proposals()
        return {"proposals": proposals}

    @app.get("/bot/api/automations")
    async def list_bot_automations():
        custom = _load_bot_automations()
        builtins = _build_builtin_automations()
        builtin_ids = {item["id"] for item in builtins if item.get("id")}
        merged = builtins + [
            item for item in custom if item.get("id") not in builtin_ids
        ]
        return {"automations": merged}

    @app.put("/bot/api/automations/{automation_id}")
    async def update_bot_automation(automation_id: str, request: Request):
        body = await request.json()
        enabled = bool(body.get("enabled"))
        if await _set_builtin_automation(automation_id, enabled):
            builtins = {item["id"]: item for item in _build_builtin_automations()}
            return {"ok": True, "automation": builtins.get(automation_id)}
        automations = _load_bot_automations()
        existing = next(
            (item for item in automations if item.get("id") == automation_id), None
        )
        if existing is None:
            entry_obj: Dict[str, Any] = {
                "id": automation_id,
                "label": automation_id.replace("-", " ").replace("_", " ").title(),
            }
            automations.append(entry_obj)
        else:
            entry_obj = cast(Dict[str, Any], existing)
        entry_obj["enabled"] = bool(enabled)
        entry_obj["updated_at"] = datetime.utcnow().isoformat()
        _save_bot_automations(automations)
        return {"ok": True, "automation": _normalize_bot_automation(entry_obj)}

    @app.post("/swarm/vote")
    async def swarm_vote(request: Request):
        body = await request.json()
        proposal_id = body.get("id")
        vote = body.get("vote")
        if not proposal_id or vote not in {"yes", "no"}:
            raise HTTPException(status_code=400, detail="Invalid proposal vote")
        proposals = _load_swarm_proposals()
        proposal = next((p for p in proposals if p.get("id") == proposal_id), None)
        if not proposal:
            raise HTTPException(status_code=404, detail="Proposal not found")
        votes = proposal.get("votes") or {}
        yes_votes = int(votes.get("yes") or 0)
        no_votes = int(votes.get("no") or 0)
        if vote == "yes":
            yes_votes += 1
        else:
            no_votes += 1
        proposal["votes"] = {"yes": yes_votes, "no": no_votes}
        status = (proposal.get("status") or "voting").lower()
        task_id = proposal.get("task_id")
        if status == "voting":
            if vote == "yes":
                proposal["status"] = "accepted"
                proposal["decided_at"] = datetime.utcnow().isoformat()
                if not task_id:
                    try:
                        task_id = hub.tasks.add_task(
                            priority="medium",
                            title=f"Swarm Proposal: {proposal.get('title', 'Untitled')}",
                            description=(
                                f"{proposal.get('description', '')}\n\n"
                                f"Source proposal: {proposal_id}"
                            ),
                        )
                        proposal["task_id"] = task_id
                    except Exception as exc:
                        logger.error(
                            f"Swarm: Failed to create task for {proposal_id}: {exc}"
                        )
                        proposal["task_error"] = str(exc)
            else:
                proposal["status"] = "rejected"
                proposal["decided_at"] = datetime.utcnow().isoformat()
        _save_swarm_proposals(proposals)
        logger.info(f"Swarm: Human operator voted {vote} on {proposal_id}")
        return {
            "ok": True,
            "message": "Vote recorded in swarm consensus",
            "proposal": proposal,
            "task_id": task_id,
        }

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

    # Initialize unified webhook handler router
    try:
        from core.webhook import (
            AlertEnvelope,
            detect_and_convert,
            WebhookHandlerRouter,
            SlackHandler,
            LinearForwarder,
            EventBusHandler,
        )

        webhook_router = WebhookHandlerRouter()

        # Configure optional handlers
        slack_url = os.getenv("SLACK_WEBHOOK_URL")
        if slack_url:
            webhook_router.register_handler("slack", SlackHandler(slack_url))
            logger.info("Slack handler registered")

        linear_token = os.getenv("LINEAR_API_TOKEN")
        linear_project = os.getenv("LINEAR_PROJECT_ID")
        if linear_token and linear_project:
            webhook_router.register_handler(
                "linear",
                LinearForwarder(linear_token, linear_project),
            )
            logger.info("Linear forwarder registered")

        nats_url = os.getenv("NATS_URL", "nats://localhost:4222")
        webhook_router.register_handler("event_bus", EventBusHandler(nats_url))
        logger.info(f"Event bus handler registered ({nats_url})")

    except ImportError as e:
        logger.warning(f"Webhook handlers not fully initialized: {e}")
        webhook_router = None

    @app.post("/webhook/unified")
    async def handle_unified_webhook(request: Request):
        """
        Unified webhook endpoint for AlertManager, Linear, and Mesh events.

        Auto-detects webhook format and routes through configured handlers.

        Returns:
            {
                "success": bool,
                "trace_id": str,
                "source": str,
                "topic": str,
                "handlers": {
                    "handler_name": {
                        "success": bool,
                        "message": str,
                        "duration_ms": float
                    }
                }
            }
        """
        trace_id = str(uuid.uuid4())

        try:
            # Read request body
            body = await request.json()

            # Auto-detect and convert to AlertEnvelope
            envelope = detect_and_convert(body)
            envelope.trace_id = trace_id

            # Route through handlers
            if webhook_router is None:
                logger.warning("Webhook router not initialized")
                return {
                    "success": False,
                    "trace_id": trace_id,
                    "error": "Webhook router not initialized",
                }

            handler_results = await webhook_router.route(envelope)

            # Format response
            handler_responses = {
                name: {
                    "success": result.success,
                    "message": result.message,
                    "duration_ms": result.duration_ms,
                }
                for name, result in handler_results.items()
            }

            # Determine overall success (metrics handler always succeeds)
            # At least metrics should succeed
            all_success = any(r.success for r in handler_results.values())

            return {
                "success": all_success,
                "trace_id": trace_id,
                "source": envelope.source.value,
                "topic": envelope.topic,
                "severity": envelope.severity.value,
                "handlers": handler_responses,
            }

        except ValueError as e:
            logger.error(f"Invalid webhook format: {e}")
            return {
                "success": False,
                "trace_id": trace_id,
                "error": f"Invalid webhook format: {e}",
            }
        except Exception as e:
            logger.error(f"Webhook processing failed: {e}", exc_info=True)
            return {
                "success": False,
                "trace_id": trace_id,
                "error": f"Processing failed: {e}",
            }

    try:
        from core.web.achievements import register_achievements_routes

        register_achievements_routes(app, hub)
    except Exception as e:
        logger.error(f"Failed to register achievements routes: {e}")

    # --- Custom Metrics Endpoints (Phase 2B Tier 1) ---
    from core.metrics.custom_registry import get_custom_metrics_registry, MetricType

    custom_metrics_registry = get_custom_metrics_registry(
        phase2_registry.metrics_hub.registry
        if hasattr(phase2_registry, "metrics_hub")
        else None
    )

    @app.post("/metrics/custom/submit")
    async def submit_custom_metric(request: Request):
        """Submit a custom metric.

        Request body:
        {
            "metric_name": "request_latency_ms",
            "metric_type": "gauge",  # gauge, counter, histogram
            "value": 42.5,
            "labels": {"service": "api", "endpoint": "/health"},
            "ttl_seconds": 3600,
            "help_text": "Request latency in milliseconds",
            "unit": "ms"
        }
        """
        try:
            payload = await request.json()

            metric_name = payload.get("metric_name")
            metric_type = payload.get("metric_type", "gauge")
            value = payload.get("value")
            labels = payload.get("labels", {})
            ttl_seconds = payload.get("ttl_seconds")
            help_text = payload.get("help_text")
            unit = payload.get("unit")

            if not metric_name or value is None:
                return {"success": False, "error": "metric_name and value are required"}

            success, error = custom_metrics_registry.submit_metric(
                metric_name=metric_name,
                metric_type=metric_type,
                value=value,
                labels=labels,
                ttl_seconds=ttl_seconds,
                help_text=help_text,
                unit=unit,
            )

            if success:
                return {
                    "success": True,
                    "message": f"Metric '{metric_name}' submitted successfully",
                    "metric_name": metric_name,
                    "metric_type": metric_type,
                    "value": value,
                }
            else:
                return {"success": False, "error": error}

        except Exception as e:
            logger.error(f"Failed to submit custom metric: {e}")
            return {"success": False, "error": str(e)}

    @app.get("/metrics/custom")
    async def list_custom_metrics(request: Request):
        """List all active custom metrics."""
        try:
            metrics = custom_metrics_registry.list_metrics()
            stats = custom_metrics_registry.get_stats()

            return {
                "success": True,
                "metrics": metrics,
                "stats": stats,
            }

        except Exception as e:
            logger.error(f"Failed to list custom metrics: {e}")
            return {"success": False, "error": str(e)}

    @app.get("/metrics/custom/{metric_name}")
    async def get_custom_metric(metric_name: str, request: Request):
        """Get a specific custom metric."""
        try:
            entry = custom_metrics_registry.get_metric(metric_name)

            if entry:
                return {
                    "success": True,
                    "metric_name": metric_name,
                    "metric_type": entry.schema.metric_type.value,
                    "value": entry.schema.value,
                    "labels": entry.schema.labels,
                    "unit": entry.schema.unit,
                    "created_at": datetime.fromtimestamp(
                        entry.created_at, tz=timezone.utc
                    ).isoformat(),
                    "ttl_remaining_seconds": int(entry.time_to_live()),
                    "help_text": entry.schema.help_text,
                }
            else:
                return {
                    "success": False,
                    "error": f"Metric '{metric_name}' not found or expired",
                }

        except Exception as e:
            logger.error(f"Failed to get custom metric: {e}")
            return {"success": False, "error": str(e)}

    @app.delete("/metrics/custom/{metric_name}")
    async def delete_custom_metric(metric_name: str, request: Request):
        """Delete a custom metric."""
        try:
            deleted = custom_metrics_registry.delete_metric(metric_name)

            if deleted:
                return {
                    "success": True,
                    "message": f"Metric '{metric_name}' deleted",
                    "metric_name": metric_name,
                }
            else:
                return {"success": False, "error": f"Metric '{metric_name}' not found"}

        except Exception as e:
            logger.error(f"Failed to delete custom metric: {e}")
            return {"success": False, "error": str(e)}

    @app.post("/metrics/custom/cleanup")
    async def cleanup_custom_metrics(request: Request):
        """Manually trigger cleanup of expired metrics."""
        try:
            removed = custom_metrics_registry.cleanup()

            return {
                "success": True,
                "message": f"Cleaned up {removed} expired metrics",
                "metrics_removed": removed,
                "stats": custom_metrics_registry.get_stats(),
            }

        except Exception as e:
            logger.error(f"Failed to cleanup custom metrics: {e}")
            return {"success": False, "error": str(e)}

    # --- End Custom Metrics Endpoints ---

    # --- Multi-Region Monitoring Endpoints ---
    @app.get("/monitoring/regions")
    async def list_regions(request: Request):
        """List all configured monitoring regions."""
        try:
            monitor = get_multi_region_monitor()
            regions = {}
            for region_id, region_config in monitor.regions.items():
                regions[region_id] = {
                    "name": region_config.region_name,
                    "enabled": region_config.enabled,
                    "services": region_config.services,
                    "prometheus_url": region_config.prometheus_url,
                    "grafana_url": region_config.grafana_url,
                }
            return {"success": True, "regions": regions}
        except Exception as e:
            logger.error(f"Failed to list regions: {e}")
            return {"success": False, "error": str(e)}

    @app.post("/monitoring/metrics/{region_id}")
    async def record_region_metric(region_id: str, request: Request):
        """Record a metric for a specific region."""
        try:
            data = await request.json()
            metric_name = data.get("name")
            value = data.get("value")
            service_name = data.get("service")
            labels = data.get("labels", {})

            if not metric_name or value is None:
                return {
                    "success": False,
                    "error": "Missing required fields: name, value",
                }

            monitor = get_multi_region_monitor()
            monitor.record_metric(
                region_id=region_id,
                metric_name=metric_name,
                value=value,
                service_name=service_name or "unknown",
                labels=labels,
            )
            return {"success": True, "message": f"Metric recorded for {region_id}"}
        except Exception as e:
            logger.error(f"Failed to record metric: {e}")
            return {"success": False, "error": str(e)}

    @app.post("/monitoring/incidents/{region_id}")
    async def report_region_incident(region_id: str, request: Request):
        """Report an incident in a specific region."""
        try:
            data = await request.json()
            incident_id = data.get("incident_id")
            service = data.get("service")
            severity = data.get("severity", "warning")
            description = data.get("description", "")

            if not incident_id or not service:
                return {
                    "success": False,
                    "error": "Missing required fields: incident_id, service",
                }

            monitor = get_multi_region_monitor()
            monitor.report_incident(
                incident_id=incident_id,
                region_id=region_id,
                service=service,
                severity=severity,
                description=description,
            )
            return {"success": True, "message": f"Incident reported for {region_id}"}
        except Exception as e:
            logger.error(f"Failed to report incident: {e}")
            return {"success": False, "error": str(e)}

    @app.post("/monitoring/incidents/{incident_id}/resolve")
    async def resolve_incident(incident_id: str, request: Request):
        """Resolve an incident by ID."""
        try:
            monitor = get_multi_region_monitor()
            monitor.resolve_incident(incident_id)
            return {"success": True, "message": f"Incident {incident_id} resolved"}
        except Exception as e:
            logger.error(f"Failed to resolve incident: {e}")
            return {"success": False, "error": str(e)}

    @app.get("/monitoring/status")
    async def get_global_monitoring_status(request: Request):
        """Get global multi-region monitoring status."""
        try:
            monitor = get_multi_region_monitor()
            return {"success": True, "status": monitor.get_global_status()}
        except Exception as e:
            logger.error(f"Failed to get global status: {e}")
            return {"success": False, "error": str(e)}

    @app.get("/monitoring/status/{region_id}")
    async def get_region_monitoring_status(region_id: str, request: Request):
        """Get status for a specific region."""
        try:
            monitor = get_multi_region_monitor()
            status = monitor.get_region_status(region_id)
            if status is None:
                return {"success": False, "error": f"Region {region_id} not found"}
            return {"success": True, "status": status}
        except Exception as e:
            logger.error(f"Failed to get region status: {e}")
            return {"success": False, "error": str(e)}

    @app.get("/monitoring/incidents")
    async def list_incidents(
        request: Request, region_id: Optional[str] = None, active_only: bool = True
    ):
        """List incidents, optionally filtered by region."""
        try:
            monitor = get_multi_region_monitor()
            incidents = monitor.list_incidents(
                region_id=region_id, active_only=active_only
            )
            return {"success": True, "incidents": incidents}
        except Exception as e:
            logger.error(f"Failed to list incidents: {e}")
            return {"success": False, "error": str(e)}

    # --- End Multi-Region Monitoring Endpoints ---

    @app.get("/governance/chimera/status")
    async def get_chimera_governance_status():
        """Run the Chimera V2 contract suite and return structured results."""
        try:
            import sys
            import re
            from core.paths import repo_root, artifacts_dir

            summary_rel_path = "artifacts/chimera/live_status.md"
            summary_abs_path = repo_root() / summary_rel_path

            # Ensure the directory exists
            summary_abs_path.parent.mkdir(parents=True, exist_ok=True)

            script_path = (
                repo_root() / "Library/scripts/run_chimera_v2_contract_suite.py"
            )

            cmd = [
                sys.executable,
                str(script_path),
                "--summary-md",
                str(summary_rel_path),
            ]

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=str(repo_root()),
            )
            stdout, stderr = await process.communicate()

            stdout_text = stdout.decode()
            stderr_text = stderr.decode()

            # Parse markers
            # [CHIMERA_CONTRACT_STEP] index=1 status=PASS code=STEP_OK label="Validate Chimera V2 contract surfaces"
            # [CHIMERA_CONTRACT_SUITE] status=PASS code=ALL_CHECKS_PASS commands_run=7 summary_md=artifacts/chimera/live_status.md

            steps = []
            step_pattern = re.compile(
                r"\[CHIMERA_CONTRACT_STEP\] index=(\d+) status=(\w+) code=(\w+) label=(.*)"
            )
            suite_pattern = re.compile(
                r"\[CHIMERA_CONTRACT_SUITE\] status=(\w+) code=(\w+) commands_run=(\d+) summary_md=(.*)"
            )

            overall_status = "UNKNOWN"
            suite_code = "UNKNOWN"

            for line in stdout_text.splitlines():
                step_match = step_pattern.search(line)
                if step_match:
                    steps.append(
                        {
                            "index": int(step_match.group(1)),
                            "status": step_match.group(2),
                            "code": step_match.group(3),
                            "label": json.loads(step_match.group(4)),
                        }
                    )

                suite_match = suite_pattern.search(line)
                if suite_match:
                    overall_status = suite_match.group(1)
                    suite_code = suite_match.group(2)

            # Read the markdown for any additional context if needed,
            # but for now, we return the structured data.

            warnings = []
            if "overlap" in stdout_text.lower() or "overlap" in stderr_text.lower():
                warnings.append(
                    "Detected potential authority overlap in contract validation."
                )

            return {
                "success": True,
                "overall_status": overall_status,
                "suite_code": suite_code,
                "steps": steps,
                "warnings": warnings,
                "timestamp": datetime.now().isoformat(),
                "summary_md_path": summary_rel_path,
            }

        except Exception as e:
            logger.error(f"Failed to get Chimera governance status: {e}")
            return {"success": False, "error": str(e)}

    return app
