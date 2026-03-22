import json
import asyncio
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional
from fastapi import FastAPI, Request, HTTPException
from loguru import logger
from core.managers import ManagerHub
from core.security.auth import AuthGate

def register_monitoring_routes(app: FastAPI, hub: ManagerHub, auth_gate: AuthGate):
    logs_dir = hub.config.logs_dir if hasattr(hub.config, "logs_dir") else Path("logs")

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

        system_status_path = Path("SYSTEM_STATUS.json")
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
