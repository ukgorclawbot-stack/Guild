from fastapi import FastAPI, Request
from loguru import logger
from core.managers import ManagerHub

def register_remote_routes(app: FastAPI, hub: ManagerHub):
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
