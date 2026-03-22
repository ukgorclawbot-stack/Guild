from typing import Dict, Any, List, Optional
from fastapi import FastAPI, Request, HTTPException
from loguru import logger
from core.managers import ManagerHub

def register_tasks_routes(app: FastAPI, hub: ManagerHub):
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
