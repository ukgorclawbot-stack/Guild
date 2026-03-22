import os
from typing import Dict, Any, List
from pathlib import Path
from fastapi import FastAPI, Request, HTTPException
from loguru import logger
from core.managers import ManagerHub

def register_config_routes(app: FastAPI, hub: ManagerHub):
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
        def _has_encryption_key() -> bool:
            return bool(os.getenv("AAS_ENCRYPTION_KEY"))

        def _fake_maelstrom_enabled() -> bool:
            return bool(os.getenv("MAELSTROM_FAKE_HEARTBEAT", "false").lower() == "true")

        try:
            from core.integrations.ngrok import ngrok_configured
        except Exception:
            ngrok_configured = False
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
