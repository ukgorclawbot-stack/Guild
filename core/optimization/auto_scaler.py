"""Auto-scaling decision helper for optimization plan."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Optional

try:
    from core.optimization.config_manager import ScalingPolicy
except Exception:  # pragma: no cover - fallback when config dependencies are missing

    @dataclass
    class ScalingPolicy:
        metric_name: str
        scale_up_threshold: float
        scale_down_threshold: float
        min_instances: int
        max_instances: int
        cooldown_seconds: int


class AutoScaler:
    """Make scaling decisions based on a scaling policy."""

    def __init__(self) -> None:
        self._last_scaled_at: Optional[float] = None

    def evaluate(
        self,
        metric_value: float,
        policy: ScalingPolicy,
        current_instances: int,
        now: Optional[float] = None,
    ) -> int:
        timestamp = now if now is not None else time.time()
        if self._last_scaled_at is not None:
            if timestamp - self._last_scaled_at < policy.cooldown_seconds:
                return current_instances

        new_instances = current_instances
        if metric_value > policy.scale_up_threshold:
            new_instances = min(policy.max_instances, current_instances + 1)
        elif metric_value < policy.scale_down_threshold:
            new_instances = max(policy.min_instances, current_instances - 1)

        if new_instances != current_instances:
            self._last_scaled_at = timestamp
        return new_instances
