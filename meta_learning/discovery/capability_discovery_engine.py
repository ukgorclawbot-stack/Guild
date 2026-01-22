"""Capability discovery engine orchestrator."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from ..config import get_config
from ..core.base import BaseComponent, TaskAnalysis
from ..core.types import AlgorithmType
from .behavior_monitor import EmergentBehaviorMonitor
from .transfer_engine import CrossDomainTransferEngine
from .types import (
    Capability,
    CapabilityRecommendation,
    CapabilityType,
    CatalogEntry,
    DiscoveredCapability,
    ValidationResult,
)


class CapabilityDiscoveryEngine(BaseComponent):
    """Orchestrates emergent capability discovery and cataloging."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("capability_discovery", config)
        self.global_config = get_config()
        discovery_config = getattr(self.global_config, "capability_discovery", {})
        engine_config = discovery_config.get("discovery_engine", {})

        self.validation_threshold = self.config.get(
            "validation_threshold",
            engine_config.get("validation_threshold", 0.75),
        )
        self.catalog_search_limit = self.config.get(
            "catalog_search_limit",
            engine_config.get("catalog_search_limit", 50),
        )
        self.recommendation_count = self.config.get(
            "recommendation_count",
            engine_config.get("recommendation_count", 5),
        )
        self.storage_path = Path(
            self.config.get(
                "catalog_storage_path",
                engine_config.get("catalog_storage_path", "capability_catalog"),
            )
        )
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.catalog_file = self.storage_path / "catalog.json"

        self.behavior_monitor = EmergentBehaviorMonitor(
            self.config.get("behavior_monitor", {})
        )
        self.transfer_engine = CrossDomainTransferEngine(
            self.config.get("transfer_engine", {})
        )

        self._catalog: Dict[str, CatalogEntry] = {}
        self._load_catalog()

    def initialize(self) -> None:
        """Initialize the discovery engine."""
        if self._initialized:
            return
        if not self.validate_config():
            raise ValueError("Invalid configuration for CapabilityDiscoveryEngine")
        self._initialized = True

    def validate_config(self) -> bool:
        """Validate discovery configuration."""
        if not (0.0 <= self.validation_threshold <= 1.0):
            self.logger.error("validation_threshold must be between 0 and 1")
            return False
        if self.catalog_search_limit < 1:
            self.logger.error("catalog_search_limit must be >= 1")
            return False
        if self.recommendation_count < 1:
            self.logger.error("recommendation_count must be >= 1")
            return False
        return True

    def discover_capabilities(
        self, synthesis_results: Any
    ) -> List[DiscoveredCapability]:
        """Discover capabilities from synthesis results."""
        behaviors = self.behavior_monitor.monitor_synthesis_process(synthesis_results)
        capabilities = self.behavior_monitor.detect_capability_emergence(behaviors)
        discovered: List[DiscoveredCapability] = []

        for capability in capabilities:
            related_behaviors = [
                behavior
                for behavior in behaviors
                if behavior.id in capability.source_behaviors
            ]
            evidence_score = (
                sum(b.confidence_score for b in related_behaviors)
                / len(related_behaviors)
                if related_behaviors
                else 0.0
            )
            self.catalog_capability(capability, {"evidence_score": evidence_score})
            discovered.append(
                DiscoveredCapability(
                    capability=capability,
                    behaviors=related_behaviors,
                    evidence_score=evidence_score,
                )
            )

        return discovered

    def catalog_capability(
        self, capability: Capability, metadata: Optional[Dict[str, Any]] = None
    ) -> CatalogEntry:
        """Catalog a capability with metadata."""
        metadata = metadata or {}
        search_tags = self._build_search_tags(capability)
        entry = CatalogEntry(
            capability=capability,
            metadata=metadata,
            indexed_at=datetime.now(),
            search_tags=search_tags,
        )
        self._catalog[capability.id] = entry
        self._save_catalog()
        return entry

    def search_capabilities(self, query_criteria: Dict[str, Any]) -> List[CatalogEntry]:
        """Search the capability catalog based on criteria."""
        text_query = query_criteria.get("text") or query_criteria.get("query")
        domain = query_criteria.get("domain")
        capability_type = query_criteria.get("capability_type")

        if domain is not None:
            domain = self._normalize_domain(domain)
        if capability_type is not None and hasattr(capability_type, "value"):
            capability_type = capability_type.value

        results: List[CatalogEntry] = []
        for entry in self._catalog.values():
            if domain and domain not in entry.capability.domain_applicability:
                continue
            if capability_type and entry.capability.capability_type.value != str(
                capability_type
            ):
                continue
            if text_query and not self._matches_text_query(entry, text_query):
                continue
            results.append(entry)

        results.sort(key=lambda e: e.capability.transferability_score, reverse=True)
        return results[: self.catalog_search_limit]

    def recommend_capabilities_for_task(
        self, task_analysis: TaskAnalysis
    ) -> List[CapabilityRecommendation]:
        """Recommend capabilities based on task analysis."""
        task_domain = self._extract_task_domain(task_analysis)
        recommendations: List[CapabilityRecommendation] = []

        for entry in self._catalog.values():
            score, reason, matched_domains = self._score_capability_for_task(
                entry.capability, task_domain, task_analysis.recommended_algorithms
            )
            if score <= 0:
                continue
            recommendations.append(
                CapabilityRecommendation(
                    capability_id=entry.capability.id,
                    score=score,
                    reason=reason,
                    matched_domains=matched_domains,
                )
            )

        recommendations.sort(key=lambda r: r.score, reverse=True)
        return recommendations[: self.recommendation_count]

    def validate_capability_claims(
        self, capability: Capability, validation_data: Dict[str, Any]
    ) -> ValidationResult:
        """Validate capability claims with provided data."""
        metrics = validation_data.get("metrics") or {}
        scores = validation_data.get("scores")
        if scores is None:
            scores = list(metrics.values()) if metrics else []

        if scores:
            validation_score = sum(scores) / len(scores)
        else:
            validation_score = 0.0

        passed = validation_score >= self.validation_threshold
        result = ValidationResult(
            capability_id=capability.id,
            validation_score=validation_score,
            passed=passed,
            metrics={
                k: float(v) for k, v in metrics.items() if isinstance(v, (int, float))
            },
            validated_at=datetime.now(),
            notes=validation_data.get("notes") or [],
        )

        capability.validation_results.append(
            {
                "validation_score": validation_score,
                "passed": passed,
                "metrics": result.metrics,
                "validated_at": result.validated_at.isoformat(),
            }
        )
        capability.last_validated = result.validated_at
        if capability.id in self._catalog:
            self._catalog[capability.id].capability = capability
        else:
            self._catalog[capability.id] = CatalogEntry(
                capability=capability,
                metadata={},
                indexed_at=datetime.now(),
                search_tags=self._build_search_tags(capability),
            )
        self._save_catalog()
        return result

    def _build_search_tags(self, capability: Capability) -> List[str]:
        tags = {
            capability.name.lower(),
            capability.capability_type.value,
        }
        tags.update(domain.lower() for domain in capability.domain_applicability)
        tags.update(capability.description.lower().split())
        return sorted(tags)

    def _matches_text_query(self, entry: CatalogEntry, query: str) -> bool:
        query_lower = str(query).lower()
        if query_lower in entry.capability.name.lower():
            return True
        if query_lower in entry.capability.description.lower():
            return True
        return any(query_lower in tag for tag in entry.search_tags)

    def _extract_task_domain(self, task_analysis: TaskAnalysis) -> Optional[str]:
        if getattr(task_analysis, "task_domain", None):
            return self._normalize_domain(task_analysis.task_domain)
        if "domain" in task_analysis.estimated_resources:
            return self._normalize_domain(
                task_analysis.estimated_resources.get("domain")
            )
        return None

    def _score_capability_for_task(
        self,
        capability: Capability,
        task_domain: Optional[str],
        recommended_algorithms: Iterable[AlgorithmType],
    ) -> tuple[float, str, List[str]]:
        matched_domains: List[str] = []
        domain_score = 0.0
        if task_domain:
            if task_domain in capability.domain_applicability:
                domain_score = 1.0
                matched_domains.append(task_domain)
            elif "general" in capability.domain_applicability:
                domain_score = 0.6
                matched_domains.append("general")

        algorithm_bonus = 0.0
        for algorithm in recommended_algorithms:
            if (
                algorithm == AlgorithmType.OPTIMIZATION
                and capability.capability_type.value == "optimization"
            ):
                algorithm_bonus = 0.1
            elif (
                algorithm == AlgorithmType.META_LEARNING
                and capability.capability_type.value == "transfer"
            ):
                algorithm_bonus = 0.1

        score = (
            domain_score * 0.6
            + capability.transferability_score * 0.3
            + algorithm_bonus
        )
        reason = "domain match" if domain_score > 0 else "transferability match"
        return score, reason, matched_domains

    def _save_catalog(self) -> None:
        data = [self._serialize_entry(entry) for entry in self._catalog.values()]
        with open(self.catalog_file, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2)

    def _load_catalog(self) -> None:
        if not self.catalog_file.exists():
            return
        try:
            with open(self.catalog_file, "r", encoding="utf-8") as file:
                data = json.load(file)
        except Exception as exc:
            self.logger.error(f"Failed to load capability catalog: {exc}")
            return

        for entry_data in data:
            entry = self._deserialize_entry(entry_data)
            if entry:
                self._catalog[entry.capability.id] = entry

    def _serialize_entry(self, entry: CatalogEntry) -> Dict[str, Any]:
        return {
            "capability": entry.capability.to_dict(),
            "metadata": entry.metadata,
            "indexed_at": entry.indexed_at.isoformat(),
            "search_tags": entry.search_tags,
        }

    def _deserialize_entry(self, data: Dict[str, Any]) -> Optional[CatalogEntry]:
        capability_data = data.get("capability")
        if not capability_data:
            return None

        capability = Capability(
            id=capability_data["id"],
            name=capability_data["name"],
            capability_type=CapabilityType(capability_data["capability_type"]),
            description=capability_data["description"],
            source_behaviors=capability_data.get("source_behaviors", []),
            performance_characteristics=capability_data.get(
                "performance_characteristics", {}
            ),
            domain_applicability=capability_data.get(
                "domain_applicability", ["general"]
            ),
            transferability_score=capability_data.get("transferability_score", 0.0),
            validation_results=capability_data.get("validation_results", []),
            discovered_at=datetime.fromisoformat(capability_data["discovered_at"]),
            last_validated=(
                datetime.fromisoformat(capability_data["last_validated"])
                if capability_data.get("last_validated")
                else None
            ),
        )

        return CatalogEntry(
            capability=capability,
            metadata=data.get("metadata", {}),
            indexed_at=datetime.fromisoformat(data["indexed_at"]),
            search_tags=data.get("search_tags", []),
        )

    def _normalize_domain(self, domain: Any) -> str:
        if domain is None:
            return "general"
        if hasattr(domain, "value"):
            return str(domain.value)
        return str(domain)
