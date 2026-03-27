"""Advanced scheduling hints for mesh provider selection.

Extends provider scoring with:
- Cost metrics (1-100 scale)
- Latency hints (milliseconds)
- Affinity labels (region, tier, zone, etc.)
- Composite scoring algorithm
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from loguru import logger


@dataclass
class SchedulingHints:
    """Scheduling metadata for a provider.

    Attributes:
        cost: Cost metric (1-100, lower is cheaper). None = unknown.
        latency_ms: Estimated latency in milliseconds. None = unknown.
        affinity: Labels for affinity matching (region, tier, zone, etc.).
    """

    cost: Optional[int] = None
    latency_ms: Optional[int] = None
    affinity: Dict[str, str] = field(default_factory=dict)

    def validate(self) -> bool:
        """Validate scheduling hints.

        Returns:
            True if valid, False otherwise.
        """
        if self.cost is not None and not (1 <= self.cost <= 100):
            logger.warning(f"Invalid cost metric: {self.cost} (must be 1-100)")
            return False

        if self.latency_ms is not None and self.latency_ms < 0:
            logger.warning(f"Invalid latency: {self.latency_ms} (must be >= 0)")
            return False

        if not isinstance(self.affinity, dict):
            logger.warning(f"Invalid affinity: {self.affinity} (must be dict)")
            return False

        return True

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        result = {}
        if self.cost is not None:
            result["cost"] = self.cost
        if self.latency_ms is not None:
            result["latencyMs"] = self.latency_ms
        if self.affinity:
            result["affinity"] = self.affinity
        return result

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> SchedulingHints:
        """Create from dictionary (typically from JSON payload)."""
        return SchedulingHints(
            cost=data.get("cost"),
            latency_ms=data.get("latencyMs"),
            affinity=data.get("affinity", {}),
        )


@dataclass
class ProviderScore:
    """Scored provider for selection.

    Attributes:
        provider_key: Provider identifier.
        score: Composite score (0.0-1.0, higher is better).
        cost_score: Cost component (0.0-1.0).
        latency_score: Latency component (0.0-1.0).
        affinity_matches: Count of matching affinity labels.
        reasons: Explanation of scoring.
    """

    provider_key: str
    score: float
    cost_score: Optional[float] = None
    latency_score: Optional[float] = None
    affinity_matches: int = 0
    reasons: List[str] = field(default_factory=list)

    def __lt__(self, other: ProviderScore) -> bool:
        """Compare for sorting (higher score = better)."""
        if self.score != other.score:
            return self.score > other.score  # Reverse: higher is better
        return self.provider_key < other.provider_key  # Tiebreaker: alphabetical


class SchedulingScorer:
    """Score providers based on scheduling hints."""

    # Cost range for normalization (1 = cheap, 100 = expensive)
    COST_MIN = 1
    COST_MAX = 100

    # Latency range for normalization (0ms = best, 5000ms = acceptable)
    LATENCY_MIN = 0
    LATENCY_MAX = 5000

    @classmethod
    def score_providers(
        cls,
        providers: List[Dict[str, Any]],
        requirements: Optional[SchedulingHints] = None,
        weights: Optional[Dict[str, float]] = None,
    ) -> List[ProviderScore]:
        """Score a list of providers based on scheduling hints.

        Args:
            providers: List of provider entries (with optional schedulingHints).
            requirements: Scheduling requirements to match against.
            weights: Scoring weights (cost, latency, affinity). Default: equal.

        Returns:
            Sorted list of ProviderScore (best first).
        """
        if weights is None:
            weights = {"cost": 0.33, "latency": 0.33, "affinity": 0.34}

        scores = []

        for provider in providers:
            provider_key = provider.get("provider", {}).get("hiveId", "unknown")
            hints_data = provider.get("schedulingHints", {})

            try:
                hints = SchedulingHints.from_dict(hints_data)
                if not hints.validate():
                    hints = SchedulingHints()  # Use defaults if invalid
            except Exception as e:
                logger.warning(
                    f"Failed to parse scheduling hints for {provider_key}: {e}"
                )
                hints = SchedulingHints()

            # Score cost component
            cost_score = cls._score_cost(hints.cost)

            # Score latency component
            latency_score = cls._score_latency(hints.latency_ms)

            # Score affinity component
            affinity_matches = 0
            if requirements and requirements.affinity:
                affinity_matches = cls._count_affinity_matches(
                    hints.affinity, requirements.affinity
                )

            # Composite score: weighted average
            component_scores = []
            reasons = []

            if cost_score is not None:
                component_scores.append(("cost", cost_score, weights.get("cost", 0.33)))
                reasons.append(f"cost={hints.cost} (score={cost_score:.2f})")

            if latency_score is not None:
                component_scores.append(
                    ("latency", latency_score, weights.get("latency", 0.33))
                )
                reasons.append(
                    f"latency={hints.latency_ms}ms (score={latency_score:.2f})"
                )

            if affinity_matches > 0:
                affinity_score = cls._score_affinity(affinity_matches)
                component_scores.append(
                    ("affinity", affinity_score, weights.get("affinity", 0.34))
                )
                reasons.append(
                    f"affinity_matches={affinity_matches} (score={affinity_score:.2f})"
                )

            # If no scores, use default (neutral)
            if not component_scores:
                final_score = 0.5
            else:
                total_weight = sum(w for _, _, w in component_scores)
                weighted_sum = sum(s * w for _, s, w in component_scores)
                final_score = weighted_sum / total_weight if total_weight > 0 else 0.5

            scores.append(
                ProviderScore(
                    provider_key=provider_key,
                    score=final_score,
                    cost_score=cost_score,
                    latency_score=latency_score,
                    affinity_matches=affinity_matches,
                    reasons=reasons,
                )
            )

        # Sort by score (descending), then by provider_key
        scores.sort()
        return scores

    @classmethod
    def _score_cost(cls, cost: Optional[int]) -> Optional[float]:
        """Score cost metric (0.0-1.0, higher is better = cheaper).

        Args:
            cost: Cost metric (1-100).

        Returns:
            Score (0.0-1.0) or None if unknown.
        """
        if cost is None:
            return None

        # Normalize to 0.0-1.0 (higher score = lower cost)
        if cost < cls.COST_MIN:
            return 1.0
        if cost > cls.COST_MAX:
            return 0.0

        return 1.0 - (cost - cls.COST_MIN) / (cls.COST_MAX - cls.COST_MIN)

    @classmethod
    def _score_latency(cls, latency_ms: Optional[int]) -> Optional[float]:
        """Score latency metric (0.0-1.0, higher is better = lower latency).

        Args:
            latency_ms: Latency in milliseconds.

        Returns:
            Score (0.0-1.0) or None if unknown.
        """
        if latency_ms is None:
            return None

        # Normalize to 0.0-1.0 (higher score = lower latency)
        if latency_ms < cls.LATENCY_MIN:
            return 1.0
        if latency_ms > cls.LATENCY_MAX:
            return 0.0

        return 1.0 - (latency_ms - cls.LATENCY_MIN) / (
            cls.LATENCY_MAX - cls.LATENCY_MIN
        )

    @classmethod
    def _score_affinity(cls, matches: int) -> float:
        """Score affinity matches.

        More matches = higher score, but with diminishing returns.

        Args:
            matches: Number of matching affinity labels.

        Returns:
            Score (0.0-1.0).
        """
        # Simple scoring: 1 match = 0.5, 2 matches = 0.75, 3+ matches = 1.0
        if matches <= 0:
            return 0.0
        if matches == 1:
            return 0.5
        if matches == 2:
            return 0.75
        return 1.0

    @classmethod
    def _count_affinity_matches(
        cls, provider_affinity: Dict[str, str], requirements: Dict[str, str]
    ) -> int:
        """Count matching affinity labels.

        Args:
            provider_affinity: Provider's affinity labels.
            requirements: Required affinity labels.

        Returns:
            Count of matching labels.
        """
        matches = 0
        for key, required_value in requirements.items():
            if provider_affinity.get(key) == required_value:
                matches += 1
        return matches

    @classmethod
    def select_best(
        cls,
        providers: List[Dict[str, Any]],
        requirements: Optional[SchedulingHints] = None,
        weights: Optional[Dict[str, float]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Select the best provider based on scheduling hints.

        Args:
            providers: List of provider entries.
            requirements: Scheduling requirements.
            weights: Scoring weights.

        Returns:
            Best provider entry, or None if empty list.
        """
        scores = cls.score_providers(providers, requirements, weights)
        if not scores:
            return None

        # Return the provider with the highest score
        best_score = scores[0]
        for provider in providers:
            if provider.get("provider", {}).get("hiveId") == best_score.provider_key:
                return provider

        return None
