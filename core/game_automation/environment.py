"""Environment model primitives for game automation."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _parse_timestamp(value: Any) -> datetime:
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=timezone.utc)
    if isinstance(value, str):
        cleaned = value.strip()
        if cleaned.endswith("Z"):
            cleaned = cleaned[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(cleaned)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed
        except ValueError:
            return _utcnow()
    return _utcnow()


@dataclass
class EnvironmentEntity:
    entity_id: str
    entity_type: str
    attributes: Dict[str, Any] = field(default_factory=dict)
    updated_at: datetime = field(default_factory=_utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "entity_id": self.entity_id,
            "entity_type": self.entity_type,
            "attributes": self.attributes,
            "updated_at": self.updated_at.isoformat(),
        }


@dataclass
class EnvironmentAction:
    action_id: str
    action_type: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    issued_at: datetime = field(default_factory=_utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "action_id": self.action_id,
            "action_type": self.action_type,
            "parameters": self.parameters,
            "issued_at": self.issued_at.isoformat(),
        }


@dataclass
class EnvironmentObservation:
    observation_id: str
    timestamp: datetime
    entities: List[EnvironmentEntity] = field(default_factory=list)
    features: Dict[str, Any] = field(default_factory=dict)
    raw_state: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "observation_id": self.observation_id,
            "timestamp": self.timestamp.isoformat(),
            "entities": [entity.to_dict() for entity in self.entities],
            "features": self.features,
            "raw_state": self.raw_state,
        }


class EnvironmentModel:
    """Baseline environment model to normalize raw game state."""

    def __init__(self, model_id: Optional[str] = None) -> None:
        self.model_id = model_id or f"env_{uuid4().hex[:8]}"
        self._entities: Dict[str, EnvironmentEntity] = {}

    @property
    def entities(self) -> Dict[str, EnvironmentEntity]:
        return self._entities

    def update_from_raw_state(
        self, raw_state: Dict[str, Any]
    ) -> EnvironmentObservation:
        timestamp = _parse_timestamp(raw_state.get("timestamp") or raw_state.get("ts"))
        observation_id = (
            raw_state.get("observation_id")
            or raw_state.get("obs_id")
            or f"obs_{uuid4().hex[:8]}"
        )

        entities = self._extract_entities(raw_state)
        for entity in entities:
            self._entities[entity.entity_id] = entity

        features = (
            raw_state.get("features")
            if isinstance(raw_state.get("features"), dict)
            else {}
        )

        return EnvironmentObservation(
            observation_id=str(observation_id),
            timestamp=timestamp,
            entities=entities,
            features=features,
            raw_state=raw_state,
        )

    def _extract_entities(self, raw_state: Dict[str, Any]) -> List[EnvironmentEntity]:
        entities: List[EnvironmentEntity] = []
        raw_entities = raw_state.get("entities")
        if isinstance(raw_entities, list):
            for index, entry in enumerate(raw_entities):
                if isinstance(entry, dict):
                    entity_id = (
                        entry.get("entity_id")
                        or entry.get("id")
                        or entry.get("name")
                        or f"entity_{index}"
                    )
                    entity_type = (
                        entry.get("entity_type") or entry.get("type") or "entity"
                    )
                    attributes = {
                        key: value
                        for key, value in entry.items()
                        if key not in {"entity_id", "id", "name", "entity_type", "type"}
                    }
                    entities.append(
                        EnvironmentEntity(
                            entity_id=str(entity_id),
                            entity_type=str(entity_type),
                            attributes=attributes,
                        )
                    )
                else:
                    entities.append(
                        EnvironmentEntity(
                            entity_id=f"entity_{index}",
                            entity_type="entity",
                            attributes={"value": entry},
                        )
                    )
            return entities

        player_state = raw_state.get("player")
        if isinstance(player_state, dict):
            entities.append(
                EnvironmentEntity(
                    entity_id="player",
                    entity_type="player",
                    attributes=player_state,
                )
            )
            return entities

        entities.append(
            EnvironmentEntity(
                entity_id="global",
                entity_type="global",
                attributes=raw_state,
            )
        )
        return entities
