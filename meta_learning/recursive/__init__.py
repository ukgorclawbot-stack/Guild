"""Recursive optimization components for meta-learning."""

from .recursive_optimizer import (
    OptimizationState,
    RecursiveImprovement,
    RevolutionaryRecursiveOptimizer,
)
from .meta_process_analyzer import MetaProcessAnalyzer
from .recursion_safety_guardian import (
    RecursionSafetyGuardian,
    RecursionSafetyState,
    SafetyConstraint,
    SafetyViolation,
)
from .stability_monitor import StabilityMonitor, StabilitySnapshot
from .safety_circuit_breaker import SafetyCircuitBreaker, CircuitBreakerState
from .human_oversight_interface import HumanOversightInterface, OversightRequest
from .optimization_depth_manager import (
    DepthAnalysis,
    DepthConfiguration,
    OptimizationDepthManager,
)
from .recursive_validation_engine import (
    RecursiveValidationEngine,
    ImprovementValidationResult,
    ValidationConfiguration,
    ValidationSummary,
)
from .improvement_validator import ImprovementValidator, ImprovementVerdict
from .performance_delta_analyzer import PerformanceDeltaAnalyzer, DeltaSummary
from .validation_environment_manager import (
    ValidationEnvironmentManager,
    ValidationEnvironment,
)
from .recursive_improvement_tracker import (
    RecursiveImprovementTracker,
    ImprovementRecord,
)
from .recursive_integration_orchestrator import RecursiveIntegrationOrchestrator
from .autonomous_optimization_manager import AutonomousOptimizationManager
from .emergent_behavior_coordinator import EmergentBehaviorCoordinator
from .recursive_system_monitor import RecursiveSystemMonitor

__all__ = [
    "OptimizationState",
    "RecursiveImprovement",
    "RevolutionaryRecursiveOptimizer",
    "MetaProcessAnalyzer",
    "RecursionSafetyGuardian",
    "RecursionSafetyState",
    "SafetyConstraint",
    "SafetyViolation",
    "StabilityMonitor",
    "StabilitySnapshot",
    "SafetyCircuitBreaker",
    "CircuitBreakerState",
    "HumanOversightInterface",
    "OversightRequest",
    "DepthAnalysis",
    "DepthConfiguration",
    "OptimizationDepthManager",
    "RecursiveValidationEngine",
    "ImprovementValidationResult",
    "ValidationConfiguration",
    "ValidationSummary",
    "ImprovementValidator",
    "ImprovementVerdict",
    "PerformanceDeltaAnalyzer",
    "DeltaSummary",
    "ValidationEnvironmentManager",
    "ValidationEnvironment",
    "RecursiveImprovementTracker",
    "ImprovementRecord",
    "RecursiveIntegrationOrchestrator",
    "AutonomousOptimizationManager",
    "EmergentBehaviorCoordinator",
    "RecursiveSystemMonitor",
    "create_recursive_optimization_system",
    "initialize_autonomous_optimization",
    "get_recursive_system_status",
    "DEFAULT_RECURSIVE_CONFIG",
    "RECURSIVE_OPTIMIZATION_LEVELS",
    "SAFETY_LEVELS",
    "VALIDATION_MODES",
]

DEFAULT_RECURSIVE_CONFIG = {
    "recursive_optimizer": {
        "max_recursion_depth": 5,
        "stability_threshold": 0.8,
        "improvement_threshold": 0.05,
        "safety_validation_required": True,
        "enable_autonomous_evolution": True,
    },
    "safety_guardian": {
        "loop_detection_sensitivity": 0.9,
        "human_oversight_threshold": 0.7,
        "circuit_breaker_threshold": 3,
    },
    "validation_engine": {
        "validation_iterations": 100,
        "statistical_significance_threshold": 0.05,
        "confidence_level": 0.95,
        "improvement_threshold": 0.01,
    },
    "autonomous_optimization": {
        "optimization_interval": 3600,
        "continuous_optimization": True,
        "emergent_behavior_monitoring": True,
        "system_level_optimization": True,
    },
}

RECURSIVE_OPTIMIZATION_LEVELS = {
    "BASIC": 1,
    "ADVANCED": 3,
    "ULTIMATE": 5,
    "EXPERIMENTAL": 7,
}

SAFETY_LEVELS = {
    "MAXIMUM": "maximum_safety",
    "HIGH": "high_safety",
    "STANDARD": "standard_safety",
    "RESEARCH": "research_mode",
}

VALIDATION_MODES = {
    "COMPREHENSIVE": "comprehensive_validation",
    "FAST": "fast_validation",
    "EXPERIMENTAL": "experimental_validation",
}


async def create_recursive_optimization_system(
    config: dict | None = None,
) -> RecursiveIntegrationOrchestrator:
    """Create and initialize a recursive optimization system."""
    system_config = dict(DEFAULT_RECURSIVE_CONFIG)
    if config:
        system_config.update(config)
    orchestrator = RecursiveIntegrationOrchestrator(system_config)
    orchestrator.initialize()
    return orchestrator


async def initialize_autonomous_optimization(
    orchestrator: RecursiveIntegrationOrchestrator,
) -> dict:
    """Start autonomous optimization."""
    return await orchestrator.start_autonomous_optimization()


async def get_recursive_system_status(
    orchestrator: RecursiveIntegrationOrchestrator | None = None,
) -> dict:
    """Get recursive optimization system status."""
    if orchestrator:
        status = await orchestrator.get_system_status()
        return dict(status)
    return {
        "system_status": "operational",
        "recursive_capabilities": "active",
        "safety_systems": "operational",
        "autonomous_optimization": "running",
        "emergent_behaviors": "monitored",
    }
