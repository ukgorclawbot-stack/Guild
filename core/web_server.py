import os
import asyncio
from pathlib import Path
from typing import Dict, Any
from fastapi import FastAPI
from loguru import logger

from core.managers import ManagerHub
from core.paths import (
    artifacts_dir,
    public_dir as repo_public_dir,
)
from core.ws_manager import setup_websocket_routes, manager as ws_manager
from core.observability import configure_otel
from core.security.auth import AuthGate
from core.coordination.routes import build_coordination_router

# Extracted route modules
from core.web.public import register_public_routes
from core.web.middleware import (
    register_auth_middleware,
    register_cors_middleware,
    register_honeybadger_middleware,
)
from core.web.phase2 import register_phase2_routes
from core.web.health import register_health_routes
from core.web.system import register_system_routes
from core.web.hives import register_hives_routes
from core.web.swarm import register_swarm_routes
from core.web.tasks import register_tasks_routes
from core.web.tools_files import register_tools_files_routes
from core.web.automation import register_automation_routes
from core.web.agents import register_agents_routes
from core.web.collaboration import register_collaboration_routes
from core.web.merlin import register_merlin_routes
from core.web.plugins import register_plugins_routes
from core.web.game_automation import register_game_automation_routes
from core.web.knowledge import register_knowledge_routes
from core.web.code import register_code_routes
from core.web.integrations import register_integrations_routes
from core.web.local_agent import register_local_agent_routes
from core.web.research import register_research_routes
from core.web.approvals import register_approvals_routes
from core.web.ui_imaging import register_ui_imaging_routes
from core.web.batch import register_batch_routes
from core.web.patch import register_patch_routes
from core.web.config import register_config_routes
from core.web.auth import register_auth_routes
from core.web.maelstrom import register_maelstrom_routes
from core.web.intelligence import register_intelligence_routes
from core.web.monitoring import register_monitoring_routes
from core.web.webhooks import register_webhook_routes


def create_app(hub: ManagerHub) -> FastAPI:
    """
    Initialize and configure the AAS Mission Control web application.
    """
    app = FastAPI(
        title="AAS Mission Control",
        description="Unified management interface for AaroneousAutomationSuite",
        version="3.1.0",
        openapi_tags=[
            {"name": "Maelstrom", "description": "Project Maelstrom API endpoints."}
        ],
    )

    auth_gate = AuthGate(hub.config)
    ui_imaging_dir = Path(
        os.getenv(
            "AAS_UI_IMAGING_DIR",
            artifacts_dir() / "ui_audits",
        )
    )

    # Middleware
    register_cors_middleware(app)
    register_auth_middleware(app, auth_gate=auth_gate)
    register_honeybadger_middleware(app)

    # Static Files
    public_dir = repo_public_dir()
    register_public_routes(app, public_dir=public_dir)

    # WebSocket setup
    setup_websocket_routes(app)
    hub.ws = ws_manager

    # Service Discovery & Coordination
    app.include_router(build_coordination_router(hub))

    # Register extracted route modules
    register_health_routes(app, hub)
    register_phase2_routes(app)
    register_system_routes(app)
    register_hives_routes(app, hub)
    register_swarm_routes(app, hub)
    register_tasks_routes(app, hub)
    register_tools_files_routes(app, hub, auth_gate)
    register_automation_routes(app, hub)
    register_agents_routes(app, hub, auth_gate)
    register_collaboration_routes(app, hub)
    register_merlin_routes(app, hub)
    register_plugins_routes(app, hub)
    register_game_automation_routes(app, hub)
    register_knowledge_routes(app, hub)
    register_code_routes(app, hub)
    register_integrations_routes(app, hub)
    register_local_agent_routes(app, hub)
    register_research_routes(app, hub)
    register_approvals_routes(app, hub)
    register_ui_imaging_routes(app, hub, ui_imaging_dir)
    register_batch_routes(app, hub)
    register_patch_routes(app, hub)
    register_config_routes(app, hub)
    register_auth_routes(app, hub)
    register_maelstrom_routes(app, hub)
    register_intelligence_routes(app, hub)
    register_monitoring_routes(app, hub, auth_gate)
    register_webhook_routes(app, hub)

    # Startup Events
    @app.on_event("startup")
    async def on_startup():
        logger.info("🚀 AAS Mission Control starting up...")

        # Initialize Coordination
        try:
            coord_manager = getattr(hub, "coordination", None)
            if coord_manager and hasattr(coord_manager, "start"):
                await asyncio.to_thread(coord_manager.start)
        except Exception as exc:
            logger.warning(f"Coordination startup failed: {exc}")

        # Initialize Datadog logging if configured
        try:
            from core.integrations.datadog import (
                datadog_configured,
                send_datadog_log,
            )

            if datadog_configured():
                send_datadog_log("AAS Web Server initialized", level="info")
        except Exception as exc:
            logger.warning(f"Datadog startup failed: {exc}")

    # OTEL Instrumentation
    if configure_otel(service_name="aas-hub"):
        try:
            from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
            FastAPIInstrumentor.instrument_app(app)
        except Exception as e:
            logger.warning(f"FastAPI instrumentation skipped: {e}")

    return app
