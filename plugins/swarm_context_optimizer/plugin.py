"""Expose generalized strategy adaptation as a Guild swarm tool."""

from __future__ import annotations

from typing import Any

from core.swarm_context_optimizer import adapt_swarm_strategy_selection


class SwarmContextOptimizerPlugin:
    id = "swarm_context_optimizer"
    version = "0.1.0"
    capabilities = [
        "swarm.context.optimize",
        "swarm.tools.health",
    ]

    def commands(self) -> dict[str, Any]:
        return {
            "swarm.context.optimize": self.optimize_context,
            "swarm.tools.health": self.health,
        }

    def health(self) -> dict[str, Any]:
        return {
            "ok": True,
            "plugin": self.id,
            "version": self.version,
        }

    async def optimize_context(self, request: dict[str, Any]) -> dict[str, Any]:
        context_snapshot = request.get("context_snapshot")
        if not isinstance(context_snapshot, dict):
            return {"ok": False, "error": "context_snapshot must be a dictionary"}

        objective_specs = request.get("objective_specs") or []
        context_changes = request.get("context_changes") or {}
        max_adaptation_time = float(request.get("max_adaptation_time") or 0.2)

        return await adapt_swarm_strategy_selection(
            context_snapshot=dict(context_snapshot),
            objective_specs=list(objective_specs),
            context_changes=dict(context_changes),
            max_adaptation_time=max_adaptation_time,
        )


def register(hub: Any | None = None) -> SwarmContextOptimizerPlugin:
    del hub
    return SwarmContextOptimizerPlugin()
