"""Optimization depth management for recursive optimization."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional
from datetime import datetime

from ..core.base import BaseComponent


@dataclass
class DepthConfiguration:
    """Configuration for recursion depth management."""

    max_depth: int
    depth_increment_strategy: str
    safety_margin: float
    performance_threshold: float
    stability_requirement: float


@dataclass
class DepthAnalysis:
    """Analysis of recursion depth impact and safety."""

    current_depth: int
    recommended_depth: int
    safety_score: float
    performance_impact: float
    stability_impact: float
    depth_justification: str


class OptimizationDepthManager(BaseComponent):
    """Manages recursive optimization depth safely."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("optimization_depth_manager", config)

        self.max_depth = self.config.get("max_depth", 5)
        self.depth_increment_strategy = self.config.get(
            "depth_increment_strategy", "conservative"
        )
        self.safety_margin = self.config.get("safety_margin", 0.2)
        self.performance_threshold = self.config.get("performance_threshold", 0.75)
        self.stability_requirement = self.config.get("stability_requirement", 0.8)

        self.depth_history: List[DepthAnalysis] = []
        self.depth_performance_correlation: Dict[int, List[float]] = {}
        self.depth_metrics = {
            "max_depth_achieved": 0,
            "depth_changes": 0,
            "safety_violations": 0,
            "performance_improvements": 0,
        }

    def initialize(self) -> None:
        """Initialize depth manager."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for OptimizationDepthManager")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate depth configuration."""
        if self.max_depth < 1:
            self.logger.error("max_depth must be >= 1")
            return False
        if not (0.0 <= self.safety_margin <= 1.0):
            self.logger.error("safety_margin must be between 0 and 1")
            return False
        return True

    async def manage_recursion_depth(
        self, current_depth: int, optimization_request: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Manage recursive optimization depth safely and effectively."""
        requested_depth = optimization_request.get("desired_depth")
        performance = optimization_request.get("performance_score", 1.0)
        stability = optimization_request.get("stability_score", 1.0)

        if requested_depth is None:
            if stability < self.stability_requirement and current_depth > 0:
                requested_depth = current_depth - 1
            elif (
                performance < self.performance_threshold
                and current_depth < self.max_depth
            ):
                requested_depth = current_depth + 1
            else:
                requested_depth = current_depth

        safety_status = await self.validate_depth_safety(requested_depth)
        safe_to_proceed = safety_status["safe_to_proceed"]

        analysis = DepthAnalysis(
            current_depth=current_depth,
            recommended_depth=requested_depth,
            safety_score=safety_status["safety_score"],
            performance_impact=performance,
            stability_impact=stability,
            depth_justification=safety_status["reason"],
        )
        self.depth_history.append(analysis)

        if requested_depth != current_depth:
            self.depth_metrics["depth_changes"] += 1
            self.depth_metrics["max_depth_achieved"] = max(
                self.depth_metrics["max_depth_achieved"], requested_depth
            )

        return {
            "requested_depth": requested_depth,
            "safe_to_proceed": safe_to_proceed,
            "depth_analysis": analysis,
            "reason": safety_status["reason"],
        }

    async def validate_depth_safety(self, proposed_depth: int) -> Dict[str, Any]:
        """Validate that proposed recursion depth is safe."""
        if proposed_depth < 0 or proposed_depth > self.max_depth:
            self.depth_metrics["safety_violations"] += 1
            return {
                "safe_to_proceed": False,
                "safety_score": 0.0,
                "reason": "depth_out_of_bounds",
            }

        safety_score = (
            1.0 - (proposed_depth / max(1, self.max_depth)) * self.safety_margin
        )
        return {
            "safe_to_proceed": True,
            "safety_score": max(0.0, min(1.0, safety_score)),
            "reason": "depth_within_limits",
        }

    async def optimize_depth_strategy(
        self, performance_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Optimize depth management strategy based on performance feedback."""
        improvement_rate = float(performance_data.get("improvement_rate", 0.0))
        stability_score = float(performance_data.get("stability_score", 1.0))

        if improvement_rate > 0.1 and stability_score >= self.stability_requirement:
            self.max_depth = min(self.max_depth + 1, 10)
        elif stability_score < self.stability_requirement:
            self.max_depth = max(1, self.max_depth - 1)

        return {
            "new_max_depth": self.max_depth,
            "strategy": self.depth_increment_strategy,
            "timestamp": datetime.now().isoformat(),
        }

    async def get_depth_status(self) -> Dict[str, Any]:
        """Get current depth management status."""
        return {
            "current_max_depth": self.max_depth,
            "depth_metrics": self.depth_metrics,
            "depth_history_length": len(self.depth_history),
            "performance_correlation": dict(self.depth_performance_correlation),
        }
