from typing import Optional, Dict, Any, List, cast
from pathlib import Path
import json
from datetime import datetime
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from loguru import logger
from core.managers import ManagerHub
from core.runtime_service_toggles import RuntimeServiceToggles

def register_automation_routes(app: FastAPI, hub: ManagerHub):
    bot_automations_path = Path("artifacts/automation/automations.json")

    def _normalize_bot_automation(raw: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": raw.get("id"),
            "label": raw.get("label") or raw.get("id"),
            "enabled": bool(raw.get("enabled", False)),
            "updated_at": raw.get("updated_at"),
        }

    def _load_bot_automations() -> List[Dict[str, Any]]:
        if not bot_automations_path.exists():
            return []
        try:
            payload = json.loads(bot_automations_path.read_text(encoding="utf-8"))
            raw = payload.get("automations") if isinstance(payload, dict) else payload
            if isinstance(raw, list):
                return [_normalize_bot_automation(item or {}) for item in raw]
        except Exception as exc:
            logger.error(f"Failed to load bot automations: {exc}")
        return []

    def _save_bot_automations(automations: List[Dict[str, Any]]) -> None:
        try:
            bot_automations_path.parent.mkdir(parents=True, exist_ok=True)
            bot_automations_path.write_text(
                json.dumps({"automations": automations}, indent=2),
                encoding="utf-8",
            )
        except Exception as exc:
            logger.error(f"Failed to save bot automations: {exc}")

    def _build_builtin_automations() -> List[Dict[str, Any]]:
        services = {
            "batch_auto_monitor": hub.config.batch_auto_monitor,
            "github_loop": hub.config.github_sync_enabled,
            "ws_broadcaster": hub.config.agent_ws_enabled,
            "maintenance_loop": True,
        }
        return [
            {
                "id": sid,
                "label": sid.replace("_", " ").title(),
                "enabled": enabled,
                "builtin": True,
            }
            for sid, enabled in services.items()
        ]

    async def _set_builtin_automation(automation_id: str, enabled: bool) -> bool:
        if automation_id == "batch_auto_monitor":
            hub.config.batch_auto_monitor = enabled
            from core.db_repositories import ConfigRepository
            with hub.db.get_session() as session:
                ConfigRepository.set(session, "batch_auto_monitor", enabled, value_type="bool")
            return True
        return False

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

    @app.get("/optimization/savings-report")
    async def optimization_savings_report(
        component_id: str | None = None, save: bool = False
    ):
        from core.optimization.savings_report import OptimizationSavingsReporter

        reporter = OptimizationSavingsReporter()
        components = (
            [component_id]
            if component_id
            else None
        )
        report = reporter.build_report(components)
        if save:
            report["saved_path"] = reporter.save_report(report)
        return report

    @app.post("/workspace/maintenance")
    async def workspace_maintenance():
        try:
            import asyncio
            # Run maintenance in a separate thread to avoid blocking
            asyncio.create_task(
                asyncio.to_thread(hub.workspace.auto_maintain_workspace)
            )
            return {"ok": True, "message": "Maintenance triggered"}
        except Exception as e:
            logger.error(f"Web: Maintenance trigger failed: {e}")
            raise HTTPException(status_code=500, detail=str(e))
