"""Emergent behavior monitoring for capability discovery."""

from __future__ import annotations

import threading
import uuid
from collections import deque
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional

from ..config import get_config
from ..core.base import BaseComponent
from ..strategy.strategy import LearningStrategy
from .types import (
    BehaviorType,
    Capability,
    CapabilityType,
    EmergentBehavior,
    EvolutionTrack,
)


class EmergentBehaviorMonitor(BaseComponent):
    """Monitors synthesis sessions for emergent behaviors."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("behavior_monitor", config)
        self.global_config = get_config()
        discovery_config = getattr(self.global_config, "capability_discovery", {})
        monitor_config = discovery_config.get("behavior_monitor", {})

        self.statistical_threshold = self.config.get(
            "statistical_threshold",
            monitor_config.get("statistical_threshold", 2.0),
        )
        self.confidence_threshold = self.config.get(
            "confidence_threshold",
            monitor_config.get("confidence_threshold", 0.7),
        )
        self.monitoring_window_size = self.config.get(
            "monitoring_window_size",
            monitor_config.get("monitoring_window_size", 10),
        )

        self._performance_window = deque(maxlen=self.monitoring_window_size)
        self._behavior_history: List[EmergentBehavior] = []
        self._domains_seen: set[str] = set()
        self._capability_evolution: Dict[str, EvolutionTrack] = {}
        self._lock = threading.Lock()

    def initialize(self) -> None:
        """Initialize the behavior monitor."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for EmergentBehaviorMonitor")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate monitor configuration."""
        if self.statistical_threshold <= 0:
            self.logger.error("statistical_threshold must be positive")
            return False
        if not (0.0 <= self.confidence_threshold <= 1.0):
            self.logger.error("confidence_threshold must be between 0 and 1")
            return False
        if self.monitoring_window_size < 3:
            self.logger.error("monitoring_window_size must be at least 3")
            return False
        return True

    def monitor_synthesis_process(
        self, synthesis_session: Any
    ) -> List[EmergentBehavior]:
        """Monitor a synthesis session and detect emergent behaviors."""
        try:
            results = self._normalize_results(synthesis_session)
            if not results:
                return []

            behaviors: List[EmergentBehavior] = []
            performances = [
                r["performance"] for r in results if r.get("performance") is not None
            ]
            if len(performances) < 2:
                return []

            with self._lock:
                baseline_values = list(self._performance_window) + performances

            mean, std = self._calculate_stats(baseline_values)
            if std <= 0:
                return []

            for result in results:
                performance = result.get("performance")
                if performance is None:
                    continue

                z_score = (performance - mean) / std
                detection_context = {
                    "mean": mean,
                    "std": std,
                    "z_score": z_score,
                    "domain": result.get("domain"),
                    "metadata": result.get("metadata", {}),
                }

                behavior = self._detect_statistical_behavior(
                    result, z_score, detection_context
                )
                if behavior:
                    behaviors.append(behavior)

                novelty_behavior = self._detect_novelty_behavior(
                    result, detection_context
                )
                if novelty_behavior:
                    behaviors.append(novelty_behavior)

                cross_domain_behavior = self._detect_cross_domain_behavior(
                    result, detection_context, mean, std
                )
                if cross_domain_behavior:
                    behaviors.append(cross_domain_behavior)

            with self._lock:
                self._performance_window.extend(performances)
                self._behavior_history.extend(behaviors)
                for result in results:
                    domain = result.get("domain")
                    if domain:
                        self._domains_seen.add(domain)

            return behaviors

        except Exception as exc:
            self.logger.error(f"Error monitoring synthesis process: {exc}")
            return []

    def detect_capability_emergence(self, behaviors: Any) -> List[Capability]:
        """Convert emergent behaviors into capability candidates."""
        if not behaviors:
            return []

        if behaviors and not isinstance(behaviors[0], EmergentBehavior):
            behaviors = self.monitor_synthesis_process({"strategy_results": behaviors})

        grouped = self.classify_emergent_behaviors(behaviors)
        capabilities: List[Capability] = []

        behavior_to_capability = {
            BehaviorType.PERFORMANCE_ANOMALY: CapabilityType.OPTIMIZATION,
            BehaviorType.UNEXPECTED_SUCCESS: CapabilityType.EMERGENT,
            BehaviorType.NOVEL_PATTERN: CapabilityType.PATTERN_RECOGNITION,
            BehaviorType.CROSS_DOMAIN_EMERGENCE: CapabilityType.TRANSFER,
            BehaviorType.SYNTHESIS_INNOVATION: CapabilityType.SYNTHESIS,
        }

        for behavior_type, items in grouped.items():
            if not items:
                continue
            cap_type = behavior_to_capability.get(
                behavior_type, CapabilityType.EMERGENT
            )
            avg_delta = sum(b.performance_delta for b in items) / len(items)
            avg_confidence = sum(b.confidence_score for b in items) / len(items)
            domains = {
                b.detection_context.get("domain")
                for b in items
                if b.detection_context.get("domain")
            }

            capability = Capability(
                id=f"cap_{behavior_type.value}_{uuid.uuid4().hex[:8]}",
                name=f"{behavior_type.value.replace('_', ' ').title()} Capability",
                capability_type=cap_type,
                description=f"Derived from {len(items)} emergent behaviors of type {behavior_type.value}.",
                source_behaviors=[b.id for b in items],
                performance_characteristics={
                    "average_delta": avg_delta,
                    "average_confidence": avg_confidence,
                },
                domain_applicability=(
                    sorted(filter(None, domains)) if domains else ["general"]
                ),
                transferability_score=min(1.0, max(0.0, avg_confidence)),
                validation_results=[],
                discovered_at=datetime.now(),
            )
            capabilities.append(capability)

        return capabilities

    def classify_emergent_behaviors(
        self, behaviors: List[EmergentBehavior]
    ) -> Dict[BehaviorType, List[EmergentBehavior]]:
        """Group emergent behaviors by behavior type."""
        grouped: Dict[BehaviorType, List[EmergentBehavior]] = {}
        for behavior in behaviors:
            grouped.setdefault(behavior.behavior_type, []).append(behavior)
        return grouped

    def track_capability_evolution(
        self, capability_id: str, performance_data: Iterable[Any]
    ) -> EvolutionTrack:
        """Track performance evolution of a capability."""
        history: List[Dict[str, Any]] = []
        values: List[float] = []

        for item in performance_data:
            if isinstance(item, dict):
                score = float(item.get("score", item.get("performance", 0.0)))
                timestamp = item.get("timestamp", datetime.now())
            else:
                score = float(item)
                timestamp = datetime.now()
            history.append({"timestamp": timestamp, "score": score})
            values.append(score)

        trend = self._calculate_trend(values)
        evolution = EvolutionTrack(
            capability_id=capability_id,
            history=history,
            trend=trend,
            last_updated=datetime.now(),
        )

        with self._lock:
            self._capability_evolution[capability_id] = evolution

        return evolution

    def _normalize_results(self, synthesis_session: Any) -> List[Dict[str, Any]]:
        """Normalize synthesis session into a list of result dictionaries."""
        if synthesis_session is None:
            return []

        if isinstance(synthesis_session, list):
            return self._normalize_list(synthesis_session)

        if isinstance(synthesis_session, dict):
            if "strategy_results" in synthesis_session:
                return self._normalize_list(synthesis_session["strategy_results"])
            if "strategies" in synthesis_session:
                return self._normalize_list(synthesis_session["strategies"])
            if "validated_strategies" in synthesis_session:
                return self._normalize_list(synthesis_session["validated_strategies"])
            if "candidate_strategies" in synthesis_session:
                return self._normalize_list(synthesis_session["candidate_strategies"])

        return []

    def _normalize_list(self, items: List[Any]) -> List[Dict[str, Any]]:
        results = []
        for item in items:
            if isinstance(item, LearningStrategy):
                results.append(self._strategy_to_result(item))
            elif isinstance(item, dict):
                results.append(self._dict_to_result(item))
        return results

    def _strategy_to_result(self, strategy: LearningStrategy) -> Dict[str, Any]:
        performance = self._extract_strategy_performance(strategy)
        domain = None
        if strategy.domain_applicability:
            domain = self._normalize_domain(strategy.domain_applicability[0])

        metadata = {
            "novelty_score": strategy.parameters.get("novelty_score"),
            "fitness_score": strategy.parameters.get("fitness_score"),
            "validation_status": strategy.validation_status,
            "algorithm_type": getattr(
                strategy.algorithm_type, "value", str(strategy.algorithm_type)
            ),
        }

        return {
            "strategy_id": strategy.id,
            "performance": performance,
            "domain": domain or "general",
            "metadata": metadata,
        }

    def _dict_to_result(self, data: Dict[str, Any]) -> Dict[str, Any]:
        performance = data.get("performance")
        if performance is None:
            performance = data.get("fitness_score", data.get("score"))
        return {
            "strategy_id": data.get("strategy_id", data.get("id", uuid.uuid4().hex)),
            "performance": performance,
            "domain": self._normalize_domain(data.get("domain", "general")),
            "metadata": data.get("metadata", {}),
        }

    def _extract_strategy_performance(self, strategy: LearningStrategy) -> float:
        for key in ("fitness_score", "validation_confidence", "novelty_score"):
            value = strategy.parameters.get(key)
            if isinstance(value, (int, float)):
                return float(value)

        avg_performance = strategy.get_average_performance("accuracy")
        if avg_performance is not None:
            return float(avg_performance)

        return 0.0

    def _detect_statistical_behavior(
        self, result: Dict[str, Any], z_score: float, context: Dict[str, Any]
    ) -> Optional[EmergentBehavior]:
        if abs(z_score) < self.statistical_threshold:
            return None

        behavior_type = (
            BehaviorType.UNEXPECTED_SUCCESS
            if z_score > 0
            else BehaviorType.PERFORMANCE_ANOMALY
        )

        confidence = min(1.0, abs(z_score) / (self.statistical_threshold * 1.5))
        significance = min(1.0, abs(z_score) / (self.statistical_threshold * 2.0))
        description = (
            "Unexpected performance spike"
            if z_score > 0
            else "Significant performance drop"
        )

        return EmergentBehavior(
            id=f"behavior_{uuid.uuid4().hex[:10]}",
            behavior_type=behavior_type,
            description=description,
            detection_context=context,
            statistical_significance=significance,
            confidence_score=confidence,
            source_strategies=[result.get("strategy_id", "unknown")],
            performance_delta=result.get("performance", 0.0) - context["mean"],
            detected_at=datetime.now(),
        )

    def _detect_novelty_behavior(
        self, result: Dict[str, Any], context: Dict[str, Any]
    ) -> Optional[EmergentBehavior]:
        novelty_score = context.get("metadata", {}).get("novelty_score")
        if novelty_score is None:
            return None
        if novelty_score < self.confidence_threshold:
            return None

        return EmergentBehavior(
            id=f"behavior_{uuid.uuid4().hex[:10]}",
            behavior_type=BehaviorType.NOVEL_PATTERN,
            description="High novelty pattern detected",
            detection_context=context,
            statistical_significance=min(1.0, novelty_score),
            confidence_score=min(1.0, novelty_score),
            source_strategies=[result.get("strategy_id", "unknown")],
            performance_delta=result.get("performance", 0.0) - context["mean"],
            detected_at=datetime.now(),
        )

    def _detect_cross_domain_behavior(
        self,
        result: Dict[str, Any],
        context: Dict[str, Any],
        mean: float,
        std: float,
    ) -> Optional[EmergentBehavior]:
        domain = result.get("domain")
        performance = result.get("performance", 0.0)

        if not domain or domain in self._domains_seen:
            return None
        if performance < mean + std:
            return None

        confidence = min(1.0, (performance - mean) / (std * 2.0))

        return EmergentBehavior(
            id=f"behavior_{uuid.uuid4().hex[:10]}",
            behavior_type=BehaviorType.CROSS_DOMAIN_EMERGENCE,
            description="Cross-domain emergent behavior detected",
            detection_context=context,
            statistical_significance=confidence,
            confidence_score=confidence,
            source_strategies=[result.get("strategy_id", "unknown")],
            performance_delta=performance - mean,
            detected_at=datetime.now(),
        )

    def _calculate_stats(self, values: List[float]) -> tuple[float, float]:
        mean = sum(values) / len(values)
        variance = sum((value - mean) ** 2 for value in values) / len(values)
        std = variance**0.5
        return mean, std

    def _calculate_trend(self, values: List[float]) -> str:
        if len(values) < 2:
            return "insufficient_data"
        slope = values[-1] - values[0]
        if slope > 0.05:
            return "improving"
        if slope < -0.05:
            return "declining"
        return "stable"

    def _normalize_domain(self, domain: Any) -> str:
        if domain is None:
            return "general"
        if hasattr(domain, "value"):
            return str(domain.value)
        return str(domain)
