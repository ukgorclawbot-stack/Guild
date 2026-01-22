"""
Plugin Strategy Data Models

This module defines data models for plugin integration strategies,
including comprehensive strategy definitions, deployment plans, and success metrics.
"""

from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from enum import Enum


class StrategyType(Enum):
    """Types of integration strategies"""

    API_WRAPPER = "api_wrapper"
    PLUGIN_BRIDGE = "plugin_bridge"
    MICROSERVICE = "microservice"
    LIBRARY_INTEGRATION = "library_integration"
    HYBRID = "hybrid"


class DeploymentPhase(Enum):
    """Deployment phases"""

    DEVELOPMENT = "development"
    TESTING = "testing"
    STAGING = "staging"
    PRODUCTION = "production"
    MONITORING = "monitoring"


@dataclass
class IntegrationComponent:
    """Individual component of an integration strategy"""

    component_type: str
    name: str
    elements: List[Dict[str, Any]]
    implementation_priority: int
    dependencies: List[str] = field(default_factory=list)
    estimated_effort: str = "medium"  # low, medium, high
    optimization_focus: List[str] = field(default_factory=list)
    performance_optimizations: List[str] = field(default_factory=list)
    maintainability_features: List[str] = field(default_factory=list)
    optimization_applied: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {
            "component_type": self.component_type,
            "name": self.name,
            "elements": self.elements,
            "implementation_priority": self.implementation_priority,
            "dependencies": self.dependencies,
            "estimated_effort": self.estimated_effort,
            "optimization_focus": self.optimization_focus,
            "performance_optimizations": self.performance_optimizations,
            "maintainability_features": self.maintainability_features,
            "optimization_applied": self.optimization_applied,
        }


@dataclass
class IntegrationStrategy:
    """Integration strategy synthesized by Chimera"""

    strategy_id: str
    components: List[IntegrationComponent]
    optimization_criteria: List[str]
    synthesis_method: str
    confidence_score: float
    estimated_performance: Dict[str, float]
    implementation_steps: List[str]
    validation_requirements: List[str]
    strategy_type: StrategyType = StrategyType.HYBRID

    def __post_init__(self):
        """Post-initialization processing"""
        # Convert dict components to IntegrationComponent objects if needed
        processed_components = []
        for component in self.components:
            if isinstance(component, dict):
                processed_components.append(
                    IntegrationComponent(
                        component_type=component.get("component_type", "unknown"),
                        name=component.get("name", "UnnamedComponent"),
                        elements=component.get("elements", []),
                        implementation_priority=component.get(
                            "implementation_priority", 999
                        ),
                        dependencies=component.get("dependencies", []),
                        estimated_effort=component.get("estimated_effort", "medium"),
                        optimization_focus=component.get("optimization_focus", []),
                        performance_optimizations=component.get(
                            "performance_optimizations", []
                        ),
                        maintainability_features=component.get(
                            "maintainability_features", []
                        ),
                        optimization_applied=component.get("optimization_applied"),
                    )
                )
            else:
                processed_components.append(component)

        self.components = processed_components

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {
            "strategy_id": self.strategy_id,
            "components": [comp.to_dict() for comp in self.components],
            "optimization_criteria": self.optimization_criteria,
            "synthesis_method": self.synthesis_method,
            "confidence_score": self.confidence_score,
            "estimated_performance": self.estimated_performance,
            "implementation_steps": self.implementation_steps,
            "validation_requirements": self.validation_requirements,
            "strategy_type": self.strategy_type.value,
        }


@dataclass
class EffortEstimate:
    """Implementation effort estimation"""

    total_hours: float
    component_breakdown: List[Dict[str, Any]]
    recommended_team_size: int
    estimated_timeline_weeks: float
    complexity_multiplier: float
    confidence_level: float

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {
            "total_hours": self.total_hours,
            "component_breakdown": self.component_breakdown,
            "recommended_team_size": self.recommended_team_size,
            "estimated_timeline_weeks": self.estimated_timeline_weeks,
            "complexity_multiplier": self.complexity_multiplier,
            "confidence_level": self.confidence_level,
        }


@dataclass
class CapabilityBenefits:
    """Expected capability benefits from strategy implementation"""

    new_capabilities: List[str]
    enhanced_capabilities: List[str]
    performance_improvements: Dict[str, float]
    user_experience_improvements: List[str]
    operational_benefits: List[str]
    quantitative_estimates: Dict[str, float]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {
            "new_capabilities": self.new_capabilities,
            "enhanced_capabilities": self.enhanced_capabilities,
            "performance_improvements": self.performance_improvements,
            "user_experience_improvements": self.user_experience_improvements,
            "operational_benefits": self.operational_benefits,
            "quantitative_estimates": self.quantitative_estimates,
        }


@dataclass
class RiskAssessment:
    """Integration risk assessment"""

    technical_risks: List[str]
    operational_risks: List[str]
    compatibility_risks: List[str]
    performance_risks: List[str]
    mitigation_strategies: Dict[str, str]
    overall_assessment: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {
            "technical_risks": self.technical_risks,
            "operational_risks": self.operational_risks,
            "compatibility_risks": self.compatibility_risks,
            "performance_risks": self.performance_risks,
            "mitigation_strategies": self.mitigation_strategies,
            "overall_assessment": self.overall_assessment,
        }


@dataclass
class DeploymentPhaseInfo:
    """Information about a deployment phase"""

    phase: str
    steps: List[str]
    estimated_duration_days: int
    success_criteria: List[str]
    dependencies: List[str] = field(default_factory=list)
    rollback_triggers: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {
            "phase": self.phase,
            "steps": self.steps,
            "estimated_duration_days": self.estimated_duration_days,
            "success_criteria": self.success_criteria,
            "dependencies": self.dependencies,
            "rollback_triggers": self.rollback_triggers,
        }


@dataclass
class DeploymentPlan:
    """Comprehensive deployment plan"""

    phases: List[DeploymentPhaseInfo]
    total_estimated_duration_days: int
    rollback_plan: List[str]
    monitoring_requirements: List[str]
    resource_requirements: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        """Post-initialization processing"""
        # Convert dict phases to DeploymentPhaseInfo objects if needed
        processed_phases = []
        for phase in self.phases:
            if isinstance(phase, dict):
                processed_phases.append(
                    DeploymentPhaseInfo(
                        phase=phase.get("phase", "unknown"),
                        steps=phase.get("steps", []),
                        estimated_duration_days=phase.get("estimated_duration_days", 1),
                        success_criteria=phase.get("success_criteria", []),
                        dependencies=phase.get("dependencies", []),
                        rollback_triggers=phase.get("rollback_triggers", []),
                    )
                )
            else:
                processed_phases.append(phase)

        self.phases = processed_phases

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {
            "phases": [phase.to_dict() for phase in self.phases],
            "total_estimated_duration_days": self.total_estimated_duration_days,
            "rollback_plan": self.rollback_plan,
            "monitoring_requirements": self.monitoring_requirements,
            "resource_requirements": self.resource_requirements,
        }


@dataclass
class SuccessMetricCategory:
    """Category of success metrics"""

    category_name: str
    metrics: Dict[str, Dict[str, Any]]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {"category_name": self.category_name, "metrics": self.metrics}


@dataclass
class SuccessMetrics:
    """Success metrics for strategy evaluation"""

    implementation_success: Dict[str, Dict[str, Any]]
    performance_metrics: Dict[str, Dict[str, Any]]
    user_satisfaction: Dict[str, Dict[str, Any]]
    operational_metrics: Dict[str, Dict[str, Any]]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {
            "implementation_success": self.implementation_success,
            "performance_metrics": self.performance_metrics,
            "user_satisfaction": self.user_satisfaction,
            "operational_metrics": self.operational_metrics,
        }


@dataclass
class ValidationResult:
    """Strategy validation result"""

    is_valid: bool
    confidence_score: float
    validation_timestamp: float
    validation_criteria_results: Dict[str, Any] = field(default_factory=dict)
    validation_errors: List[str] = field(default_factory=list)
    validation_warnings: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {
            "is_valid": self.is_valid,
            "confidence_score": self.confidence_score,
            "validation_timestamp": self.validation_timestamp,
            "validation_criteria_results": self.validation_criteria_results,
            "validation_errors": self.validation_errors,
            "validation_warnings": self.validation_warnings,
            "recommendations": self.recommendations,
        }


@dataclass
class EvolutionResult:
    """Result of strategy evolution process"""

    evolution_id: str
    original_strategy_id: str
    evolved_strategy_id: str
    evolution_method: str
    performance_improvement: Dict[str, float]
    evolution_timestamp: float
    success: bool
    evolution_notes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {
            "evolution_id": self.evolution_id,
            "original_strategy_id": self.original_strategy_id,
            "evolved_strategy_id": self.evolved_strategy_id,
            "evolution_method": self.evolution_method,
            "performance_improvement": self.performance_improvement,
            "evolution_timestamp": self.evolution_timestamp,
            "success": self.success,
            "evolution_notes": self.evolution_notes,
        }


@dataclass
class PluginStrategy:
    """Complete plugin integration strategy"""

    strategy_id: str
    candidate: Any  # PluginCandidate - avoiding circular import
    integration_approach: IntegrationStrategy
    estimated_effort: EffortEstimate
    expected_benefits: CapabilityBenefits
    risk_assessment: RiskAssessment
    deployment_plan: DeploymentPlan
    success_metrics: SuccessMetrics
    synthesis_timestamp: float
    validation_result: Optional[ValidationResult] = None

    def __post_init__(self):
        """Post-initialization processing"""
        # Convert dict objects to proper dataclass objects if needed
        if isinstance(self.estimated_effort, dict):
            self.estimated_effort = EffortEstimate(**self.estimated_effort)

        if isinstance(self.expected_benefits, dict):
            self.expected_benefits = CapabilityBenefits(**self.expected_benefits)

        if isinstance(self.risk_assessment, dict):
            self.risk_assessment = RiskAssessment(**self.risk_assessment)

        if isinstance(self.deployment_plan, dict):
            self.deployment_plan = DeploymentPlan(**self.deployment_plan)

        if isinstance(self.success_metrics, dict):
            self.success_metrics = SuccessMetrics(**self.success_metrics)

        if isinstance(self.validation_result, dict) and self.validation_result:
            self.validation_result = ValidationResult(**self.validation_result)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation"""
        return {
            "strategy_id": self.strategy_id,
            "candidate_repo": (
                self.candidate.repository.full_name
                if hasattr(self.candidate, "repository")
                else "unknown"
            ),
            "integration_approach": self.integration_approach.to_dict(),
            "estimated_effort": self.estimated_effort.to_dict(),
            "expected_benefits": self.expected_benefits.to_dict(),
            "risk_assessment": self.risk_assessment.to_dict(),
            "deployment_plan": self.deployment_plan.to_dict(),
            "success_metrics": self.success_metrics.to_dict(),
            "synthesis_timestamp": self.synthesis_timestamp,
            "validation_result": (
                self.validation_result.to_dict() if self.validation_result else None
            ),
        }

    def get_summary(self) -> Dict[str, Any]:
        """Get strategy summary for quick overview"""
        return {
            "strategy_id": self.strategy_id,
            "repository": (
                self.candidate.repository.full_name
                if hasattr(self.candidate, "repository")
                else "unknown"
            ),
            "strategy_type": self.integration_approach.strategy_type.value,
            "components_count": len(self.integration_approach.components),
            "estimated_hours": self.estimated_effort.total_hours,
            "estimated_weeks": self.estimated_effort.estimated_timeline_weeks,
            "risk_level": self.risk_assessment.overall_assessment.get(
                "risk_level", "unknown"
            ),
            "confidence_score": self.integration_approach.confidence_score,
            "is_validated": self.validation_result is not None
            and self.validation_result.is_valid,
            "validation_confidence": (
                self.validation_result.confidence_score
                if self.validation_result
                else 0.0
            ),
            "synthesis_date": self.synthesis_timestamp,
        }
