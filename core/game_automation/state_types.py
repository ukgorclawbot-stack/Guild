"""Shared state types for game automation and GAM."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class VisualState:
    frame_id: str
    resolution: str
    entities: List[Dict[str, Any]] = field(default_factory=list)
    ui_elements: List[Dict[str, Any]] = field(default_factory=list)
    confidence: float = 0.0
    features: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AudioState:
    cues: List[Dict[str, Any]] = field(default_factory=list)
    confidence: float = 0.0
    features: Dict[str, Any] = field(default_factory=dict)


@dataclass
class StructuredState:
    data: Dict[str, Any] = field(default_factory=dict)
    confidence: float = 0.0


@dataclass
class GameEvent:
    event_type: str
    timestamp: datetime = field(default_factory=_utcnow)
    payload: Dict[str, Any] = field(default_factory=dict)
    confidence: float = 0.0
