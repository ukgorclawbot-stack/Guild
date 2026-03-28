"""Action classification for game automation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

from ..control.validation import (
    ActionValidationResult,
    ActionValidator,
    build_basic_action_specs,
)
from .catalog import ActionCatalog


@dataclass(frozen=True)
class ActionClassification:
    action: str
    category: str
    confidence: float
    matched_alias: Optional[str] = None
    reason: Optional[str] = None
    validation: Optional[Dict[str, Any]] = None

    def as_dict(self) -> Dict[str, Any]:
        return {
            "action": self.action,
            "category": self.category,
            "confidence": self.confidence,
            "matched_alias": self.matched_alias,
            "reason": self.reason,
            "validation": self.validation,
        }


class ActionClassifier:
    """Classify actions into a taxonomy with light validation."""

    def __init__(
        self,
        catalog: ActionCatalog,
        validator: Optional[ActionValidator] = None,
        action_fields: Tuple[str, ...] = (
            "action",
            "action_type",
            "type",
            "name",
            "command",
        ),
    ) -> None:
        self.catalog = catalog
        if validator is None:
            validator = ActionValidator(allow_unknown_actions=True)
            validator.register_specs(build_basic_action_specs())
        self.validator = validator
        self.action_fields = action_fields

    def classify(self, payload: Dict[str, Any]) -> ActionClassification:
        action_name, matched_field = self._extract_action_name(payload)
        inferred = False
        if not action_name:
            action_name, matched_field = self._infer_action_name(payload)
            inferred = True

        normalized = self._normalize(action_name) if action_name else "unknown"
        definition = self.catalog.resolve(normalized)
        if definition:
            matched_alias = normalized if normalized != definition.name else None
            confidence = 0.9 if not inferred else 0.65
            reason = None if matched_field is None else f"matched:{matched_field}"
            validation = self._validate(definition.name, payload)
            return ActionClassification(
                action=definition.name,
                category=definition.category,
                confidence=confidence,
                matched_alias=matched_alias,
                reason=reason,
                validation=validation,
            )

        validation = (
            self._validate(normalized, payload) if normalized != "unknown" else None
        )
        return ActionClassification(
            action=normalized,
            category="unknown",
            confidence=0.1,
            matched_alias=None,
            reason="unrecognized action",
            validation=validation,
        )

    def _extract_action_name(
        self, payload: Dict[str, Any]
    ) -> Tuple[Optional[str], Optional[str]]:
        for field in self.action_fields:
            value = payload.get(field)
            if isinstance(value, str) and value.strip():
                return value.strip(), field
        return None, None

    def _infer_action_name(
        self, payload: Dict[str, Any]
    ) -> Tuple[Optional[str], Optional[str]]:
        if "route_name" in payload or "route" in payload:
            return "follow_route", "route"
        if "x" in payload and "y" in payload:
            return "move", "position"
        if any(key in payload for key in ("element", "selector", "element_id")):
            return "click", "element"
        if "spell" in payload:
            return "cast_spell", "spell"
        if "target" in payload:
            return "attack", "target"
        if "key" in payload or "direction" in payload:
            return "press", "key"
        if "duration" in payload and len(payload) == 1:
            return "wait", "duration"
        return None, None

    @staticmethod
    def _normalize(value: Optional[str]) -> str:
        if not value:
            return "unknown"
        return value.strip().lower().replace(" ", "_")

    def _validate(
        self, action_name: str, payload: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        validation_payload = dict(payload)
        validation_payload.setdefault("action", action_name)
        result: ActionValidationResult = self.validator.validate(validation_payload)
        return result.as_dict()
