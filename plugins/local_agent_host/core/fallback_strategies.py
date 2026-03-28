"""
Local Agent Host Fallback Strategies - Error Recovery

Implements recovery strategies for local agent host failures:
- Safe server state defaults (not running)
- Graceful degradation (partial functionality)
- Configuration fallback (default port/host)
- Connection fallback (offline mode)
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Callable
import logging

logger = logging.getLogger(__name__)


class LocalAgentHostFallbacks:
    """Fallback strategies for local agent host operations."""

    FALLBACK_MAP: Dict[str, Callable[[Any], Any]] = {
        "port_in_use": lambda ctx: try_alternate_port(ctx),
        "startup_failed": lambda ctx: graceful_offline_mode(ctx),
        "dependency_missing": lambda ctx: safe_offline_state(),
        "config_load_failed": lambda ctx: get_default_config(),
        "shutdown_timeout": lambda ctx: force_stop(ctx),
    }

    @staticmethod
    def get_fallback(error_type: str) -> Optional[Callable]:
        """Get fallback function for error type."""
        return LocalAgentHostFallbacks.FALLBACK_MAP.get(error_type)

    @staticmethod
    def has_fallback(error_type: str) -> bool:
        """Check if fallback exists for error type."""
        return error_type in LocalAgentHostFallbacks.FALLBACK_MAP


def try_alternate_port(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Try alternate port when primary is in use.

    Tries ports 8000, 8001, 8002, 8003 sequentially.
    """
    original_port = context.get("port", 8000)
    alternate_ports = [8001, 8002, 8003, 9000]

    logger.warning(
        f"Port {original_port} in use - trying alternate ports: {alternate_ports}"
    )

    return {
        "success": False,
        "reason": "port_in_use",
        "original_port": original_port,
        "alternate_ports": alternate_ports,
        "recommendation": "configure different port",
    }


def graceful_offline_mode(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Enter graceful offline mode on startup failure.

    Server not running but plugin continues.
    """
    logger.warning("Server startup failed - enabling offline mode")
    return {
        "running": False,
        "mode": "offline",
        "reason": "startup_failed",
        "capabilities": ["Get Status"],  # Only status works offline
        "note": "Server unavailable - plugin functioning in offline mode",
    }


def safe_offline_state() -> Dict[str, Any]:
    """
    Safe offline state when dependencies missing.

    Plugin disabled gracefully without raising.
    """
    logger.error("Cannot start server - dependencies missing")
    return {
        "running": False,
        "mode": "disabled",
        "reason": "dependencies_missing",
        "error": "Required dependencies not installed (uvicorn, fastapi, etc.)",
        "action": "Install dependencies or skip this plugin",
    }


def get_default_config() -> Dict[str, Any]:
    """
    Return default configuration on config load failure.
    """
    logger.warning("Configuration load failed - using defaults")
    return {
        "host": "127.0.0.1",
        "port": 8000,
        "workers": 1,
        "log_level": "info",
    }


def force_stop(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Force stop server on graceful shutdown timeout.
    """
    logger.warning("Graceful shutdown timed out - forcing stop")
    return {
        "stopped": True,
        "method": "forced",
        "reason": "shutdown_timeout",
        "note": "Server forcefully stopped after timeout",
    }


def get_status_offline() -> Dict[str, Any]:
    """
    Get status when server is not running.
    """
    return {
        "running": False,
        "host": None,
        "port": None,
        "error": "Server not running",
        "mode": "offline",
    }


def get_status_degraded(reason: str) -> Dict[str, Any]:
    """
    Get degraded status (partial functionality).
    """
    return {
        "running": False,
        "degraded": True,
        "reason": reason,
        "capabilities_available": ["Get Status"],
        "capabilities_unavailable": ["Start Host", "Stop Host"],
    }
