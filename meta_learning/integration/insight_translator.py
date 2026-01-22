"""Translate meta-learning insights into AAS-compatible formats."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..core.base import BaseComponent


@dataclass
class TranslationResult:
    """Result of translating an insight."""

    insight_id: str
    translated_payload: Dict[str, Any]
    target_component: str
    translation_timestamp: datetime


class InsightTranslator(BaseComponent):
    """Translates insights to AAS component formats."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("insight_translator", config)
        self.translation_rules = self.config.get("translation_rules", {})
        self.default_priority = self.config.get("default_priority", "medium")

    def initialize(self) -> None:
        """Initialize translator."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for InsightTranslator")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate translator configuration."""
        return True

    async def translate_insights_for_component(
        self, insights: List[Dict[str, Any]], component: Any
    ) -> List[Dict[str, Any]]:
        """Translate insights for a target component."""
        translated: List[Dict[str, Any]] = []
        component_id = getattr(component, "component_id", "unknown")
        for insight in insights:
            translated.append(
                {
                    "insight_id": insight.get("insight_id"),
                    "component_id": component_id,
                    "payload": insight.get("insight_data", {}),
                    "priority": insight.get(
                        "implementation_priority", self.default_priority
                    ),
                }
            )
        return translated

    async def translate_component_feedback(
        self, feedback: Dict[str, Any], component: Any
    ) -> Dict[str, Any]:
        """Translate component feedback into meta-learning format."""
        return {
            "component_id": getattr(component, "component_id", "unknown"),
            "feedback": feedback,
            "timestamp": datetime.now().isoformat(),
        }

    def get_status(self) -> Dict[str, Any]:
        """Return translator status."""
        return {
            "translation_rules": len(self.translation_rules),
            "default_priority": self.default_priority,
        }
