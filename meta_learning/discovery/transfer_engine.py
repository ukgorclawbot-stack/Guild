"""Cross-domain knowledge transfer engine."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional

from ..config import get_config
from ..core.base import BaseComponent
from ..core.types import Domain
from ..strategy.strategy import LearningStrategy
from .types import (
    AdaptedStrategy,
    DomainPattern,
    FailurePattern,
    TransferResult,
    TransferableElement,
)


class CrossDomainTransferEngine(BaseComponent):
    """Enables cross-domain knowledge transfer and adaptation."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("transfer_engine", config)
        self.global_config = get_config()
        discovery_config = getattr(self.global_config, "capability_discovery", {})
        transfer_config = discovery_config.get("transfer_engine", {})

        self.similarity_threshold = self.config.get(
            "similarity_threshold",
            transfer_config.get("similarity_threshold", 0.6),
        )
        self.adaptation_confidence = self.config.get(
            "adaptation_confidence",
            transfer_config.get("adaptation_confidence", 0.8),
        )
        self.max_adaptation_attempts = self.config.get(
            "max_adaptation_attempts",
            transfer_config.get("max_adaptation_attempts", 3),
        )

        self._pattern_cache: Dict[str, List[DomainPattern]] = {}
        self._transfer_history: List[TransferResult] = []

    def initialize(self) -> None:
        """Initialize the transfer engine."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for CrossDomainTransferEngine")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate transfer configuration."""
        if not (0.0 <= self.similarity_threshold <= 1.0):
            self.logger.error("similarity_threshold must be between 0 and 1")
            return False
        if not (0.0 <= self.adaptation_confidence <= 1.0):
            self.logger.error("adaptation_confidence must be between 0 and 1")
            return False
        if self.max_adaptation_attempts < 1:
            self.logger.error("max_adaptation_attempts must be >= 1")
            return False
        return True

    def extract_domain_patterns(
        self, strategies: Iterable[LearningStrategy], domain: Any
    ) -> List[DomainPattern]:
        """Extract domain patterns from strategies."""
        domain_key = self._normalize_domain(domain)
        patterns: List[DomainPattern] = []

        for strategy in strategies:
            parameter_keys = list(strategy.parameters.keys())
            confidence = self._estimate_extraction_confidence(strategy)
            pattern = DomainPattern(
                id=f"pattern_{strategy.id}_{uuid.uuid4().hex[:6]}",
                domain=domain_key,
                pattern_type=getattr(
                    strategy.algorithm_type, "value", str(strategy.algorithm_type)
                ),
                abstract_representation={
                    "parameter_keys": parameter_keys,
                    "tags": list(strategy.tags),
                    "algorithm_type": getattr(
                        strategy.algorithm_type, "value", str(strategy.algorithm_type)
                    ),
                },
                transferability_indicators=self._derive_transferability_indicators(
                    strategy
                ),
                success_contexts=[
                    {
                        "strategy_id": strategy.id,
                        "performance": strategy.get_average_performance("accuracy"),
                    }
                ],
                extraction_confidence=confidence,
            )
            patterns.append(pattern)

        self._pattern_cache[domain_key] = patterns
        return patterns

    def identify_transferable_elements(
        self, source_domain: Any, target_domain: Any
    ) -> List[TransferableElement]:
        """Identify transferable elements between domains."""
        source_key = self._normalize_domain(source_domain)
        target_key = self._normalize_domain(target_domain)

        source_patterns = self._pattern_cache.get(source_key, [])
        target_patterns = self._pattern_cache.get(target_key, [])

        transferable: List[TransferableElement] = []
        for source_pattern in source_patterns:
            for target_pattern in target_patterns:
                similarity = self._calculate_similarity(source_pattern, target_pattern)
                if similarity < self.similarity_threshold:
                    continue

                requirements = self._derive_adaptation_requirements(
                    source_pattern, target_pattern
                )
                element = TransferableElement(
                    id=f"transfer_{uuid.uuid4().hex[:8]}",
                    source_domain=source_key,
                    target_domain=target_key,
                    element_type=source_pattern.pattern_type,
                    adaptation_requirements=requirements,
                    transfer_confidence=similarity,
                    constraint_compatibility={"parameter_overlap": True},
                )
                transferable.append(element)

        return transferable

    def adapt_strategy_for_domain(
        self,
        strategy: LearningStrategy,
        target_domain: Any,
        constraints: Optional[Dict[str, Any]] = None,
    ) -> AdaptedStrategy:
        """Adapt a strategy for a target domain while respecting constraints."""
        constraints = constraints or {}
        target_key = self._normalize_domain(target_domain)
        adapted_parameters = dict(strategy.parameters)
        notes: List[str] = []
        compatibility: Dict[str, bool] = {}

        required_params = constraints.get("required_parameters", [])
        missing_params = [p for p in required_params if p not in adapted_parameters]
        if missing_params:
            compatibility["required_parameters"] = False
            notes.append(f"Missing required parameters: {', '.join(missing_params)}")
        else:
            compatibility["required_parameters"] = True

        forbidden_params = constraints.get("forbidden_parameters", [])
        removed = [p for p in forbidden_params if p in adapted_parameters]
        for key in removed:
            adapted_parameters.pop(key, None)
        if removed:
            compatibility["forbidden_parameters"] = True
            notes.append(f"Removed forbidden parameters: {', '.join(removed)}")
        elif forbidden_params:
            compatibility["forbidden_parameters"] = True

        max_parameters = constraints.get("max_parameters")
        if isinstance(max_parameters, int) and max_parameters > 0:
            if len(adapted_parameters) > max_parameters:
                keep_keys = list(required_params)
                remaining = [
                    k for k in sorted(adapted_parameters.keys()) if k not in keep_keys
                ]
                keep_keys.extend(remaining[: max_parameters - len(keep_keys)])
                adapted_parameters = {
                    k: adapted_parameters[k]
                    for k in keep_keys
                    if k in adapted_parameters
                }
                notes.append("Trimmed parameters to meet max_parameters constraint")
            compatibility["max_parameters"] = len(adapted_parameters) <= max_parameters

        confidence = self.adaptation_confidence
        if any(value is False for value in compatibility.values()):
            confidence *= 0.5

        domain_applicability = list(strategy.domain_applicability)
        try:
            domain_enum = Domain(target_key)
        except Exception:
            domain_enum = Domain.GENERAL
        if domain_enum not in domain_applicability:
            domain_applicability.append(domain_enum)

        adapted_strategy = LearningStrategy(
            id=f"adapted_{strategy.id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            name=f"{strategy.name} (Adapted)",
            description=f"{strategy.description} Adapted for {target_key}.",
            algorithm_type=strategy.algorithm_type,
            parameters=adapted_parameters,
            performance_history=list(strategy.performance_history),
            synthesis_lineage=strategy.synthesis_lineage,
            domain_applicability=domain_applicability,
            computational_requirements=strategy.computational_requirements,
            mathematical_foundation=strategy.mathematical_foundation,
            tags=list({*strategy.tags, "adapted", "transfer"}),
            validation_status=strategy.validation_status,
        )

        return AdaptedStrategy(
            id=adapted_strategy.id,
            source_strategy_id=strategy.id,
            target_domain=target_key,
            parameters=adapted_parameters,
            adaptation_notes=notes,
            transfer_confidence=confidence,
            constraint_compatibility=compatibility,
            strategy=adapted_strategy,
        )

    def measure_transfer_effectiveness(
        self,
        adapted_strategy: AdaptedStrategy,
        target_metrics: Optional[Dict[str, Any]] = None,
    ) -> TransferResult:
        """Measure transfer effectiveness and return result."""
        target_metrics = target_metrics or {}
        baseline = float(
            target_metrics.get(
                "baseline_performance",
                target_metrics.get("baseline", 0.5),
            )
        )
        adapted_score = float(
            target_metrics.get(
                "adapted_performance",
                target_metrics.get("adapted", baseline),
            )
        )

        improvement = adapted_score - baseline
        effectiveness = max(0.0, min(1.0, adapted_score))

        failure_reasons: List[str] = []
        if effectiveness < self.adaptation_confidence and improvement <= 0:
            failure_reasons.append("effectiveness_below_threshold")
        if improvement < 0:
            failure_reasons.append("negative_performance_delta")

        success = not failure_reasons

        result = TransferResult(
            transfer_id=f"transfer_{uuid.uuid4().hex[:10]}",
            source_strategy_id=adapted_strategy.source_strategy_id,
            adapted_strategy_id=adapted_strategy.id,
            effectiveness_score=effectiveness,
            performance_improvement=improvement,
            adaptation_success=success,
            failure_reasons=failure_reasons,
            validation_metrics={
                "baseline": baseline,
                "adapted": adapted_score,
                "confidence": adapted_strategy.transfer_confidence,
            },
        )

        self._transfer_history.append(result)
        return result

    def analyze_transfer_failures(
        self, failed_transfers: Iterable[TransferResult]
    ) -> List[FailurePattern]:
        """Analyze failed transfers and extract failure patterns."""
        failure_counts: Dict[str, List[str]] = {}
        for transfer in failed_transfers:
            for reason in transfer.failure_reasons:
                failure_counts.setdefault(reason, []).append(transfer.transfer_id)

        patterns = []
        for reason, transfer_ids in failure_counts.items():
            patterns.append(
                FailurePattern(
                    reason=reason,
                    count=len(transfer_ids),
                    example_transfer_ids=transfer_ids[:3],
                )
            )

        return patterns

    def _calculate_similarity(
        self, source: DomainPattern, target: DomainPattern
    ) -> float:
        source_keys = set(source.abstract_representation.get("parameter_keys", []))
        target_keys = set(target.abstract_representation.get("parameter_keys", []))
        if not source_keys or not target_keys:
            return 0.0

        intersection = source_keys & target_keys
        union = source_keys | target_keys
        jaccard = len(intersection) / len(union)

        type_bonus = 0.2 if source.pattern_type == target.pattern_type else 0.0
        similarity = min(1.0, jaccard + type_bonus)
        return similarity

    def _derive_adaptation_requirements(
        self, source: DomainPattern, target: DomainPattern
    ) -> List[str]:
        source_keys = set(source.abstract_representation.get("parameter_keys", []))
        target_keys = set(target.abstract_representation.get("parameter_keys", []))
        missing = target_keys - source_keys
        if not missing:
            return []
        return [f"Add parameter: {key}" for key in sorted(missing)]

    def _derive_transferability_indicators(
        self, strategy: LearningStrategy
    ) -> List[str]:
        indicators = []
        if Domain.GENERAL in strategy.domain_applicability:
            indicators.append("general_domain")
        if strategy.validation_status in {"validated", "uncertain"}:
            indicators.append("validated_strategy")
        if strategy.parameters.get("novelty_score", 0.0) > 0.5:
            indicators.append("novelty_signal")
        return indicators

    def _estimate_extraction_confidence(self, strategy: LearningStrategy) -> float:
        avg_performance = strategy.get_average_performance("accuracy")
        if avg_performance is None:
            return 0.6
        return max(0.0, min(1.0, avg_performance))

    def _normalize_domain(self, domain: Any) -> str:
        if domain is None:
            return "general"
        if hasattr(domain, "value"):
            return str(domain.value)
        return str(domain)
