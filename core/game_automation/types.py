"""Unified data contracts for game automation and GAM."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4

from .state_types import AudioState, GameEvent, StructuredState, VisualState
from .strategy_optimizer import (
    ActionType,
    GameAction,
    GameState,
    Objective,
    ObjectiveType,
    Strategy,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _default_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:8]}"


@dataclass
class Action:
    action_type: str
    parameters: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Decision:
    action: Action
    confidence: float = 0.0
    reasoning: str = ""
    expected_outcome: Dict[str, Any] = field(default_factory=dict)
    priority: int = 0
    timestamp: datetime = field(default_factory=_utcnow)


@dataclass
class PerformanceFeedback:
    success_rate: float = 0.0
    latency_ms: float = 0.0
    reward: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ModelMetadata:
    model_id: str = field(default_factory=lambda: _default_id("model"))
    version: str = "0.0.1"
    created_at: datetime = field(default_factory=_utcnow)
    tags: List[str] = field(default_factory=list)


__all__ = [
    "AudioState",
    "GameEvent",
    "StructuredState",
    "VisualState",
    "ActionType",
    "GameAction",
    "GameState",
    "Objective",
    "ObjectiveType",
    "Strategy",
    "Action",
    "Decision",
    "PerformanceFeedback",
    "ModelMetadata",
    "_utcnow",
    "_default_id",
]
