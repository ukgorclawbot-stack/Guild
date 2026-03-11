"""
Plugin Consolidation Manager for AAS Optimization.

This module provides intelligent plugin analysis and consolidation capabilities
to reduce resource overhead and improve system efficiency.
"""

import ast
import hashlib
import json
import logging
import os
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from threading import Lock
from typing import Any, Dict, List, Optional, Set, Tuple, Union
import importlib.util
import inspect

from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)

logger = logging.getLogger(__name__)


@dataclass
class PluginCapability:
    """Represents a capability provided by a plugin."""

    name: str
    description: str
    input_types: Set[str] = field(default_factory=set)
    output_types: Set[str] = field(default_factory=set)
    dependencies: Set[str] = field(default_factory=set)
    complexity_score: float = 0.0
    usage_frequency: int = 0


@dataclass
class PluginMetadata:
    """Metadata about a plugin."""

    name: str
    path: str
    version: str
    author: str
    description: str
    capabilities: List[PluginCapability] = field(default_factory=list)
    dependencies: Set[str] = field(default_factory=set)
    resource_usage: Dict[str, float] = field(default_factory=dict)
    last_used: Optional[float] = None
    usage_count: int = 0
    file_size: int = 0
    code_complexity: float = 0.0


@dataclass
class ConsolidationRecommendation:
    """Recommendation for plugin consolidation."""

    consolidation_type: str  # 'merge', 'replace', 'remove', 'optimize'
    plugins: List[str]
    target_plugin: Optional[str] = None
    confidence_score: float = 0.0
    estimated_savings: Dict[str, float] = field(default_factory=dict)
    migration_complexity: str = "low"  # 'low', 'medium', 'high'
    description: str = ""
    risks: List[str] = field(default_factory=list)


class PluginAnalyzer:
    """Analyzes plugin code and capabilities."""

    def __init__(self):
        self._lock = Lock()

    def analyze_plugin_file(self, plugin_path: str) -> PluginMetadata:
        """Analyze a plugin file and extract metadata."""
        try:
            path_obj = Path(plugin_path)
            if not path_obj.exists():
                raise FileNotFoundError(f"Plugin file not found: {plugin_path}")

            # Basic file information
            file_size = path_obj.stat().st_size

            # Read and parse the plugin file
            with open(plugin_path, "r", encoding="utf-8") as f:
                content = f.read()

            # Extract metadata from code
            metadata = self._extract_metadata_from_code(content, plugin_path)
            metadata.file_size = file_size
            metadata.code_complexity = self._calculate_code_complexity(content)

            # Analyze capabilities
            metadata.capabilities = self._extract_capabilities(content)

            return metadata

        except Exception as e:
            logger.error(f"Failed to analyze plugin {plugin_path}: {e}")
            return PluginMetadata(
                name=Path(plugin_path).stem,
                path=plugin_path,
                version="unknown",
                author="unknown",
                description="Analysis failed",
            )

    def _extract_metadata_from_code(
        self, content: str, plugin_path: str
    ) -> PluginMetadata:
        """Extract metadata from plugin code."""
        name = Path(plugin_path).stem
        version = "unknown"
        author = "unknown"
        description = ""
        dependencies = set()

        try:
            # Parse AST to extract information
            tree = ast.parse(content)

            # Look for module docstring
            if (
                tree.body
                and isinstance(tree.body[0], ast.Expr)
                and isinstance(tree.body[0].value, ast.Constant)
            ):
                description = tree.body[0].value.value or ""

            # Extract imports for dependencies
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        dependencies.add(alias.name.split(".")[0])
                elif isinstance(node, ast.ImportFrom):
                    if node.module:
                        dependencies.add(node.module.split(".")[0])

            # Look for version and author in comments or variables
            version_match = re.search(r'__version__\s*=\s*["\']([^"\']+)["\']', content)
            if version_match:
                version = version_match.group(1)

            author_match = re.search(r'__author__\s*=\s*["\']([^"\']+)["\']', content)
            if author_match:
                author = author_match.group(1)

        except Exception as e:
            logger.debug(f"AST parsing failed for {plugin_path}: {e}")

        return PluginMetadata(
            name=name,
            path=plugin_path,
            version=version,
            author=author,
            description=description,
            dependencies=dependencies,
        )

    def _calculate_code_complexity(self, content: str) -> float:
        """Calculate code complexity score."""
        try:
            tree = ast.parse(content)
            complexity = 0

            for node in ast.walk(tree):
                # Count complexity-adding constructs
                if isinstance(node, (ast.If, ast.While, ast.For, ast.Try)):
                    complexity += 1
                elif isinstance(node, ast.FunctionDef):
                    complexity += len(node.args.args)  # Parameter complexity
                elif isinstance(node, ast.ClassDef):
                    complexity += 2  # Classes add complexity

            # Normalize by lines of code
            lines = len([line for line in content.split("\n") if line.strip()])
            return complexity / max(lines, 1) * 100

        except Exception:
            return 0.0

    def _extract_capabilities(self, content: str) -> List[PluginCapability]:
        """Extract capabilities from plugin code."""
        capabilities = []

        try:
            tree = ast.parse(content)

            # Look for function definitions as capabilities
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    if not node.name.startswith("_"):  # Public functions
                        capability = PluginCapability(
                            name=node.name,
                            description=ast.get_docstring(node) or "",
                            complexity_score=len(node.body),
                        )

                        # Analyze function signature for types
                        for arg in node.args.args:
                            if arg.annotation:
                                capability.input_types.add(
                                    self._extract_type_name(arg.annotation)
                                )

                        if node.returns:
                            capability.output_types.add(
                                self._extract_type_name(node.returns)
                            )

                        capabilities.append(capability)

        except Exception as e:
            logger.debug(f"Capability extraction failed: {e}")

        return capabilities

    def _extract_type_name(self, annotation) -> str:
        """Extract type name from AST annotation."""
        if isinstance(annotation, ast.Name):
            return annotation.id
        elif isinstance(annotation, ast.Constant):
            return str(annotation.value)
        elif isinstance(annotation, ast.Attribute):
            return annotation.attr
        else:
            return "Any"


class ConsolidationEngine:
    """Engine for generating consolidation recommendations."""

    def __init__(self):
        self.similarity_threshold = 0.7
        self.usage_threshold = 0.1  # 10% usage threshold

    def analyze_consolidation_opportunities(
        self, plugins: List[PluginMetadata]
    ) -> List[ConsolidationRecommendation]:
        """Analyze plugins and generate consolidation recommendations."""
        recommendations = []

        # Find similar plugins for merging
        recommendations.extend(self._find_merge_opportunities(plugins))

        # Find redundant plugins for removal
        recommendations.extend(self._find_removal_opportunities(plugins))

        # Find replacement opportunities
        recommendations.extend(self._find_replacement_opportunities(plugins))

        # Find optimization opportunities
        recommendations.extend(self._find_optimization_opportunities(plugins))

        # Sort by confidence score
        recommendations.sort(key=lambda x: x.confidence_score, reverse=True)

        return recommendations

    def _find_merge_opportunities(
        self, plugins: List[PluginMetadata]
    ) -> List[ConsolidationRecommendation]:
        """Find plugins that can be merged together."""
        recommendations = []

        # Group plugins by similar capabilities
        capability_groups = defaultdict(list)

        for plugin in plugins:
            capability_signature = self._get_capability_signature(plugin)
            capability_groups[capability_signature].append(plugin)

        # Analyze groups for merge opportunities
        for signature, group_plugins in capability_groups.items():
            if len(group_plugins) > 1:
                # Calculate similarity scores
                similarities = []
                for i in range(len(group_plugins)):
                    for j in range(i + 1, len(group_plugins)):
                        similarity = self._calculate_plugin_similarity(
                            group_plugins[i], group_plugins[j]
                        )
                        similarities.append(
                            (similarity, group_plugins[i], group_plugins[j])
                        )

                # Find high-similarity pairs
                for similarity, plugin1, plugin2 in similarities:
                    if similarity > self.similarity_threshold:
                        estimated_savings = self._estimate_merge_savings(
                            plugin1, plugin2
                        )

                        recommendation = ConsolidationRecommendation(
                            consolidation_type="merge",
                            plugins=[plugin1.name, plugin2.name],
                            target_plugin=f"{plugin1.name}_{plugin2.name}_merged",
                            confidence_score=similarity,
                            estimated_savings=estimated_savings,
                            migration_complexity=self._assess_merge_complexity(
                                plugin1, plugin2
                            ),
                            description=f"Merge {plugin1.name} and {plugin2.name} due to {similarity:.1%} similarity",
                            risks=self._assess_merge_risks(plugin1, plugin2),
                        )
                        recommendations.append(recommendation)

        return recommendations

    def _find_removal_opportunities(
        self, plugins: List[PluginMetadata]
    ) -> List[ConsolidationRecommendation]:
        """Find plugins that can be safely removed."""
        recommendations = []

        for plugin in plugins:
            # Check if plugin is rarely used
            if plugin.usage_count == 0 or (plugin.last_used and plugin.usage_count < 5):
                estimated_savings = {
                    "memory_mb": plugin.file_size / (1024 * 1024),
                    "cpu_percent": 0.5,  # Estimated CPU overhead
                    "disk_mb": plugin.file_size / (1024 * 1024),
                }

                recommendation = ConsolidationRecommendation(
                    consolidation_type="remove",
                    plugins=[plugin.name],
                    confidence_score=0.8 if plugin.usage_count == 0 else 0.6,
                    estimated_savings=estimated_savings,
                    migration_complexity="low",
                    description=f"Remove unused plugin {plugin.name}",
                    risks=["Potential functionality loss if plugin is needed later"],
                )
                recommendations.append(recommendation)

        return recommendations

    def _find_replacement_opportunities(
        self, plugins: List[PluginMetadata]
    ) -> List[ConsolidationRecommendation]:
        """Find plugins that can be replaced with more efficient alternatives."""
        recommendations = []

        # Look for plugins with high complexity but low usage
        for plugin in plugins:
            if (
                plugin.code_complexity > 50
                and plugin.usage_count < 10
                and len(plugin.capabilities) > 0
            ):

                # Find simpler alternatives
                alternatives = self._find_simpler_alternatives(plugin, plugins)

                for alternative in alternatives:
                    estimated_savings = {
                        "memory_mb": (plugin.file_size - alternative.file_size)
                        / (1024 * 1024),
                        "cpu_percent": (
                            plugin.code_complexity - alternative.code_complexity
                        )
                        / 10,
                        "complexity_reduction": plugin.code_complexity
                        - alternative.code_complexity,
                    }

                    recommendation = ConsolidationRecommendation(
                        consolidation_type="replace",
                        plugins=[plugin.name],
                        target_plugin=alternative.name,
                        confidence_score=0.7,
                        estimated_savings=estimated_savings,
                        migration_complexity="medium",
                        description=f"Replace complex plugin {plugin.name} with simpler {alternative.name}",
                        risks=[
                            "Potential feature differences",
                            "Migration effort required",
                        ],
                    )
                    recommendations.append(recommendation)

        return recommendations

    def _find_optimization_opportunities(
        self, plugins: List[PluginMetadata]
    ) -> List[ConsolidationRecommendation]:
        """Find plugins that can be optimized in place."""
        recommendations = []

        for plugin in plugins:
            optimization_potential = 0.0
            optimization_reasons = []

            # Check for high complexity
            if plugin.code_complexity > 30:
                optimization_potential += 0.3
                optimization_reasons.append("High code complexity")

            # Check for large file size
            if plugin.file_size > 100 * 1024:  # > 100KB
                optimization_potential += 0.2
                optimization_reasons.append("Large file size")

            # Check for many dependencies
            if len(plugin.dependencies) > 10:
                optimization_potential += 0.2
                optimization_reasons.append("Many dependencies")

            if optimization_potential > 0.4:
                estimated_savings = {
                    "memory_mb": plugin.file_size
                    * optimization_potential
                    / (1024 * 1024),
                    "cpu_percent": plugin.code_complexity * optimization_potential / 10,
                    "load_time_ms": len(plugin.dependencies)
                    * optimization_potential
                    * 10,
                }

                recommendation = ConsolidationRecommendation(
                    consolidation_type="optimize",
                    plugins=[plugin.name],
                    confidence_score=optimization_potential,
                    estimated_savings=estimated_savings,
                    migration_complexity="low",
                    description=f"Optimize {plugin.name}: {', '.join(optimization_reasons)}",
                    risks=["Potential behavior changes during optimization"],
                )
                recommendations.append(recommendation)

        return recommendations

    def _get_capability_signature(self, plugin: PluginMetadata) -> str:
        """Generate a signature for plugin capabilities."""
        capability_names = sorted([cap.name for cap in plugin.capabilities])
        return hashlib.md5("|".join(capability_names).encode()).hexdigest()[:8]

    def _calculate_plugin_similarity(
        self, plugin1: PluginMetadata, plugin2: PluginMetadata
    ) -> float:
        """Calculate similarity score between two plugins."""
        # Capability similarity
        caps1 = set(cap.name for cap in plugin1.capabilities)
        caps2 = set(cap.name for cap in plugin2.capabilities)

        if not caps1 and not caps2:
            capability_similarity = 1.0
        elif not caps1 or not caps2:
            capability_similarity = 0.0
        else:
            capability_similarity = len(caps1.intersection(caps2)) / len(
                caps1.union(caps2)
            )

        # Dependency similarity
        deps1 = plugin1.dependencies
        deps2 = plugin2.dependencies

        if not deps1 and not deps2:
            dependency_similarity = 1.0
        elif not deps1 or not deps2:
            dependency_similarity = 0.0
        else:
            dependency_similarity = len(deps1.intersection(deps2)) / len(
                deps1.union(deps2)
            )

        # Size similarity (normalized)
        size_diff = abs(plugin1.file_size - plugin2.file_size)
        max_size = max(plugin1.file_size, plugin2.file_size)
        size_similarity = 1.0 - (size_diff / max_size) if max_size > 0 else 1.0

        # Weighted average
        return (
            capability_similarity * 0.5
            + dependency_similarity * 0.3
            + size_similarity * 0.2
        )

    def _estimate_merge_savings(
        self, plugin1: PluginMetadata, plugin2: PluginMetadata
    ) -> Dict[str, float]:
        """Estimate resource savings from merging two plugins."""
        return {
            "memory_mb": (plugin1.file_size + plugin2.file_size) * 0.3 / (1024 * 1024),
            "cpu_percent": (plugin1.code_complexity + plugin2.code_complexity)
            * 0.2
            / 10,
            "load_time_ms": len(plugin1.dependencies.union(plugin2.dependencies)) * 5,
        }

    def _assess_merge_complexity(
        self, plugin1: PluginMetadata, plugin2: PluginMetadata
    ) -> str:
        """Assess the complexity of merging two plugins."""
        total_complexity = plugin1.code_complexity + plugin2.code_complexity
        dependency_conflicts = len(
            plugin1.dependencies.symmetric_difference(plugin2.dependencies)
        )

        if total_complexity > 100 or dependency_conflicts > 5:
            return "high"
        elif total_complexity > 50 or dependency_conflicts > 2:
            return "medium"
        else:
            return "low"

    def _assess_merge_risks(
        self, plugin1: PluginMetadata, plugin2: PluginMetadata
    ) -> List[str]:
        """Assess risks of merging two plugins."""
        risks = []

        if plugin1.dependencies.symmetric_difference(plugin2.dependencies):
            risks.append("Dependency conflicts may occur")

        if plugin1.code_complexity > 50 or plugin2.code_complexity > 50:
            risks.append("High complexity may introduce bugs")

        if len(plugin1.capabilities) + len(plugin2.capabilities) > 10:
            risks.append("Merged plugin may become too complex")

        return risks

    def _find_simpler_alternatives(
        self, plugin: PluginMetadata, all_plugins: List[PluginMetadata]
    ) -> List[PluginMetadata]:
        """Find simpler alternatives to a complex plugin."""
        alternatives = []

        for candidate in all_plugins:
            if (
                candidate.name != plugin.name
                and candidate.code_complexity < plugin.code_complexity * 0.7
                and self._has_similar_capabilities(plugin, candidate)
            ):
                alternatives.append(candidate)

        return alternatives

    def _has_similar_capabilities(
        self, plugin1: PluginMetadata, plugin2: PluginMetadata
    ) -> bool:
        """Check if two plugins have similar capabilities."""
        caps1 = set(cap.name for cap in plugin1.capabilities)
        caps2 = set(cap.name for cap in plugin2.capabilities)

        if not caps1 or not caps2:
            return False

        overlap = len(caps1.intersection(caps2))
        return overlap / len(caps1) > 0.5  # At least 50% capability overlap


class PluginConsolidationManager(LifecycleStateMixin):
    """
    Main manager for plugin consolidation analysis and recommendations.
    """

    def __init__(self, plugin_directories: Optional[List[str]] = None):
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.plugin_directories = plugin_directories or ["plugins", "core/plugins"]
        self.analyzer = PluginAnalyzer()
        self.engine = ConsolidationEngine()
        self._lock = Lock()
        self._plugin_cache: Dict[str, PluginMetadata] = {}
        self._transition_state(LifecycleState.RUNNING)

    def get_status(self) -> Dict[str, Any]:
        return (
            StatusPayloadBuilder("PluginConsolidationManager")
            .with_lifecycle_state(self._lifecycle_state)
            .with_health_status(HealthStatus.HEALTHY)
            .with_metrics({
                "directories_count": len(self.plugin_directories),
                "plugin_cache_count": len(self._plugin_cache),
            })
            .build()
        )

    def health_check(self) -> HealthCheckResult:
        checks = {
            "lifecycle_running": self.is_running(),
            "plugin_cache_ok": isinstance(self._plugin_cache, dict),
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message="PluginConsolidationManager operational",
            checks=checks,
        )

    def scan_plugins(self) -> List[PluginMetadata]:
        """Scan all plugin directories and analyze plugins."""
        plugins = []

        for directory in self.plugin_directories:
            if not os.path.exists(directory):
                logger.warning(f"Plugin directory not found: {directory}")
                continue

            for root, dirs, files in os.walk(directory):
                for file in files:
                    if file.endswith(".py") and not file.startswith("__"):
                        plugin_path = os.path.join(root, file)

                        # Check cache first
                        cache_key = f"{plugin_path}:{os.path.getmtime(plugin_path)}"
                        if cache_key in self._plugin_cache:
                            plugins.append(self._plugin_cache[cache_key])
                        else:
                            metadata = self.analyzer.analyze_plugin_file(plugin_path)
                            self._plugin_cache[cache_key] = metadata
                            plugins.append(metadata)

        return plugins

    def generate_consolidation_report(self) -> Dict[str, Any]:
        """Generate a comprehensive consolidation report."""
        with self._lock:
            plugins = self.scan_plugins()
            recommendations = self.engine.analyze_consolidation_opportunities(plugins)

            # Calculate summary statistics
            total_plugins = len(plugins)
            total_size_mb = sum(p.file_size for p in plugins) / (1024 * 1024)
            avg_complexity = sum(p.code_complexity for p in plugins) / max(
                total_plugins, 1
            )

            # Group recommendations by type
            recommendations_by_type = defaultdict(list)
            for rec in recommendations:
                recommendations_by_type[rec.consolidation_type].append(rec)

            # Calculate potential savings
            total_savings = {
                "memory_mb": sum(
                    sum(r.estimated_savings.get("memory_mb", 0) for r in recs)
                    for recs in recommendations_by_type.values()
                ),
                "cpu_percent": sum(
                    sum(r.estimated_savings.get("cpu_percent", 0) for r in recs)
                    for recs in recommendations_by_type.values()
                ),
                "plugins_reduced": len(
                    [
                        r
                        for r in recommendations
                        if r.consolidation_type in ["merge", "remove"]
                    ]
                ),
            }

            return {
                "summary": {
                    "total_plugins": total_plugins,
                    "total_size_mb": round(total_size_mb, 2),
                    "average_complexity": round(avg_complexity, 2),
                    "recommendations_count": len(recommendations),
                    "potential_savings": total_savings,
                },
                "plugins": [
                    {
                        "name": p.name,
                        "path": p.path,
                        "size_kb": round(p.file_size / 1024, 2),
                        "complexity": round(p.code_complexity, 2),
                        "capabilities_count": len(p.capabilities),
                        "dependencies_count": len(p.dependencies),
                        "usage_count": p.usage_count,
                    }
                    for p in plugins
                ],
                "recommendations": [
                    {
                        "type": r.consolidation_type,
                        "plugins": r.plugins,
                        "target_plugin": r.target_plugin,
                        "confidence": round(r.confidence_score, 2),
                        "savings": r.estimated_savings,
                        "complexity": r.migration_complexity,
                        "description": r.description,
                        "risks": r.risks,
                    }
                    for r in recommendations
                ],
                "recommendations_by_type": {
                    rtype: len(recs) for rtype, recs in recommendations_by_type.items()
                },
            }

    def get_consolidation_recommendations(
        self, consolidation_type: Optional[str] = None, min_confidence: float = 0.5
    ) -> List[ConsolidationRecommendation]:
        """Get filtered consolidation recommendations."""
        plugins = self.scan_plugins()
        recommendations = self.engine.analyze_consolidation_opportunities(plugins)

        # Apply filters
        filtered = [
            r
            for r in recommendations
            if r.confidence_score >= min_confidence
            and (
                consolidation_type is None or r.consolidation_type == consolidation_type
            )
        ]

        return filtered

    def validate_consolidation_safety(
        self, recommendation: ConsolidationRecommendation
    ) -> Dict[str, Any]:
        """Validate the safety of a consolidation recommendation."""
        safety_checks = {
            "dependency_conflicts": [],
            "usage_impact": "low",
            "rollback_possible": True,
            "estimated_downtime": "< 1 minute",
            "safety_score": 0.8,
        }

        # Check for dependency conflicts
        if recommendation.consolidation_type == "merge":
            plugins = self.scan_plugins()
            plugin_map = {p.name: p for p in plugins}

            for plugin_name in recommendation.plugins:
                if plugin_name in plugin_map:
                    plugin = plugin_map[plugin_name]
                    # Check for external dependencies
                    external_deps = [
                        dep
                        for dep in plugin.dependencies
                        if not any(dep in p.name for p in plugins)
                    ]
                    safety_checks["dependency_conflicts"].extend(external_deps)

        # Assess usage impact
        if any("high" in risk.lower() for risk in recommendation.risks):
            safety_checks["usage_impact"] = "high"
            safety_checks["safety_score"] *= 0.6
        elif any("medium" in risk.lower() for risk in recommendation.risks):
            safety_checks["usage_impact"] = "medium"
            safety_checks["safety_score"] *= 0.8

        # Check rollback possibility
        if recommendation.migration_complexity == "high":
            safety_checks["rollback_possible"] = False
            safety_checks["estimated_downtime"] = "5-10 minutes"
            safety_checks["safety_score"] *= 0.7

        return safety_checks


# Global consolidation manager instance
plugin_consolidation_manager = PluginConsolidationManager()
