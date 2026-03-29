"""Generalized wrapper around strategy adaptation for swarm use cases."""

from __future__ import annotations

from typing import Any

from core.game_automation.strategy_optimizer import (
    GameState,
    Objective,
    ObjectiveType,
    StrategyOptimizer,
)


def _clamp_ratio(value: Any, *, default: float) -> float:
    try:
        ratio = float(value)
    except (TypeError, ValueError):
        return default
    return max(0.0, min(1.0, ratio))


def _build_enemies(context_snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    enemies = context_snapshot.get("enemies")
    if isinstance(enemies, list):
        return [dict(enemy) for enemy in enemies]

    threat_level = _clamp_ratio(
        context_snapshot.get("threat_level")
        or context_snapshot.get("failure_pressure")
        or context_snapshot.get("blocker_pressure"),
        default=0.0,
    )
    estimated_enemy_count = int(round(threat_level * 4))
    return [
        {
            "name": f"blocker_{index + 1}",
            "hp": 20 + int(threat_level * 40),
            "power": 10 + int(threat_level * 20),
        }
        for index in range(estimated_enemy_count)
    ]


def _build_items(context_snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    items = context_snapshot.get("items")
    if isinstance(items, list):
        return [dict(item) for item in items]

    recovery_hint = context_snapshot.get("recovery_options") or []
    if not isinstance(recovery_hint, list):
        return []
    return [
        {"name": str(item), "type": "recovery"}
        for item in recovery_hint
        if str(item).strip()
    ]


def _build_game_state(context_snapshot: dict[str, Any]) -> GameState:
    resource_availability = _clamp_ratio(
        context_snapshot.get("resource_availability"),
        default=0.75,
    )
    player_hp = int(context_snapshot.get("player_hp") or round(resource_availability * 100))
    player_mp = int(context_snapshot.get("player_mp") or round(resource_availability * 60))

    return GameState(
        player_hp=max(1, min(100, player_hp)),
        player_mp=max(0, min(100, player_mp)),
        player_position=tuple(context_snapshot.get("player_position") or (0.0, 0.0)),
        enemies=_build_enemies(context_snapshot),
        items=_build_items(context_snapshot),
        objectives=[
            str(item)
            for item in (context_snapshot.get("objectives") or [])
            if str(item).strip()
        ],
        environment=dict(context_snapshot.get("environment") or {}),
        metadata=dict(context_snapshot.get("metadata") or {}),
        confidence=float(context_snapshot.get("confidence") or 0.0),
    )


def _build_objectives(objective_specs: list[dict[str, Any]]) -> list[Objective]:
    if not objective_specs:
        return [Objective(objective_type=ObjectiveType.EFFICIENCY, weight=1.0)]

    objectives: list[Objective] = []
    for spec in objective_specs:
        objective_name = str(spec.get("objective_type") or "").strip().lower()
        if not objective_name:
            continue
        objective_type = ObjectiveType(objective_name)
        objectives.append(
            Objective(
                objective_type=objective_type,
                weight=float(spec.get("weight", 1.0) or 1.0),
                target_value=spec.get("target_value"),
            )
        )

    return objectives or [Objective(objective_type=ObjectiveType.EFFICIENCY, weight=1.0)]


async def adapt_swarm_strategy_selection(
    *,
    context_snapshot: dict[str, Any],
    objective_specs: list[dict[str, Any]] | None = None,
    context_changes: dict[str, Any] | None = None,
    max_adaptation_time: float = 0.2,
    optimizer: StrategyOptimizer | None = None,
) -> dict[str, Any]:
    game_state = _build_game_state(context_snapshot)
    objectives = _build_objectives(list(objective_specs or []))
    resolved_optimizer = optimizer or StrategyOptimizer()

    strategies, adaptation_success = await resolved_optimizer.adapt_strategy_selection(
        game_state=game_state,
        objectives=objectives,
        context_changes=dict(context_changes or {}),
        max_adaptation_time=max_adaptation_time,
    )

    return {
        "ok": True,
        "adaptation_success": adaptation_success,
        "strategies": [strategy.to_dict() for strategy in strategies],
        "objective_count": len(objectives),
        "context_snapshot": game_state.to_dict(),
        "applied_context_changes": dict(context_changes or {}),
    }
