"""Bidirectional communication hub between meta-learning and AAS."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Deque, Dict, List, Optional

from ..core.base import BaseComponent


@dataclass
class CommunicationMessage:
    """Message exchanged between systems."""

    message_id: str
    component_id: str
    payload: Dict[str, Any]
    direction: str
    timestamp: datetime


class BidirectionalCommunicationHub(BaseComponent):
    """Handles bidirectional communication with AAS components."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("bidirectional_communication_hub", config)
        self.message_limit = self.config.get("message_limit", 500)
        self._registered_components: Dict[str, Dict[str, Any]] = {}
        self._messages: Deque[CommunicationMessage] = deque(maxlen=self.message_limit)

    def initialize(self) -> None:
        """Initialize communication hub."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for BidirectionalCommunicationHub")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate configuration."""
        if self.message_limit < 1:
            self.logger.error("message_limit must be >= 1")
            return False
        return True

    async def register_component(
        self, component_id: str, metadata: Dict[str, Any]
    ) -> None:
        """Register a component for communication."""
        self._registered_components[component_id] = metadata

    async def send_to_component(
        self, component_id: str, payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Send a payload to a component."""
        message = CommunicationMessage(
            message_id=f"msg_{len(self._messages) + 1}",
            component_id=component_id,
            payload=payload,
            direction="outbound",
            timestamp=datetime.now(),
        )
        self._messages.append(message)
        return {"sent": True, "message_id": message.message_id}

    async def receive_from_component(
        self, component_id: str, payload: Dict[str, Any]
    ) -> None:
        """Record a message from a component."""
        message = CommunicationMessage(
            message_id=f"msg_{len(self._messages) + 1}",
            component_id=component_id,
            payload=payload,
            direction="inbound",
            timestamp=datetime.now(),
        )
        self._messages.append(message)

    async def broadcast(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Broadcast payload to all registered components."""
        for component_id in self._registered_components:
            await self.send_to_component(component_id, payload)
        return {"broadcast": True, "targets": len(self._registered_components)}

    def get_status(self) -> Dict[str, Any]:
        """Return communication hub status."""
        return {
            "registered_components": len(self._registered_components),
            "message_count": len(self._messages),
        }
