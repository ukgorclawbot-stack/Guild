"""Safety guardrails for game automation actions."""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, Optional, Tuple


@dataclass
class GuardrailConfig:
    allowed_actions: Iterable[str] = field(
        default_factory=lambda: (
            "move",
            "follow_route",
            "press",
            "click",
            "open_menu",
            "close_menu",
            "cast_spell",
            "attack",
            "interact",
            "wait",
        )
    )
    blocked_keys: Iterable[str] = field(
        default_factory=lambda: ("alt+f4", "alt+tab", "win", "cmd")
    )
    max_actions_per_minute: int = 300


class SafetyGuardrails:
    """Simple guardrails for action validation and rate limiting."""

    def __init__(self, config: Optional[GuardrailConfig] = None) -> None:
        self.config = config or GuardrailConfig()
        self._allowed_actions = {
            action.lower() for action in self.config.allowed_actions
        }
        self._blocked_keys = {key.lower() for key in self.config.blocked_keys}
        self._action_timestamps: deque[float] = deque(
            maxlen=max(1, self.config.max_actions_per_minute)
        )

    def validate_action(
        self, action_type: str, parameters: Optional[Dict[str, Any]] = None
    ) -> Tuple[bool, str]:
        action_type = (action_type or "").lower()
        params = parameters or {}

        if action_type not in self._allowed_actions:
            return False, f"Action '{action_type}' not allowed"

        if action_type == "press":
            key = str(params.get("key") or params.get("direction") or "").lower()
            if key and key in self._blocked_keys:
                return False, f"Key '{key}' blocked by guardrails"

        if not self._check_rate_limit():
            return False, "Action rate limit exceeded"

        return True, "ok"

    def _check_rate_limit(self) -> bool:
        now = time.time()
        window_start = now - 60
        while self._action_timestamps and self._action_timestamps[0] < window_start:
            self._action_timestamps.popleft()
        if len(self._action_timestamps) >= self.config.max_actions_per_minute:
            return False
        self._action_timestamps.append(now)
        return True
