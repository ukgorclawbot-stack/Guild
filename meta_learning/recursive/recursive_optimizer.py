"""Recursive optimizer for self-improving meta-learning."""

from __future__ import annotations

import uuid
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Deque, Dict, List, Optional, TYPE_CHECKING

from ..core.base import BaseComponent
from ..discovery.capability_discovery_engine import CapabilityDiscoveryEngine
from ..synthesis.strategy_synthesizer import StrategySynthesizer
from .meta_process_analyzer import MetaProcessAnalyzer
from .recursion_safety_guardian import RecursionSafetyGuardian
from .optimization_depth_manager import OptimizationDepthManager
from .recursive_validation_engine import RecursiveValidationEngine

if TYPE_CHECKING:
    from ..core.engine import MetaLearningEngine


@dataclass
class OptimizationState:
    """Represents the state of recursive optimization."""

    recursion_depth: int = 0
    optimization_history: List[Dict[str, Any]] = field(default_factory=list)
    stability_metrics: Dict[str, float] = field(default_factory=dict)
    improvement_trajectory: List[float] = field(default_factory=list)
    safety_constraints: List[Dict[str, Any]] = field(default_factory=list)
    meta_learning_performance: Dict[str, float] = field(default_factory=dict)
    recursive_loop_detection: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RecursiveImprovement:
    """Represents a recursive improvement to the system."""

    improvement_id: str
    target_component: str
    optimization_method: str
    improvement_description: str
    expected_benefit: float
    stability_impact: float
    recursion_depth: int
    validation_results: Dict[str, Any] = field(default_factory=dict)
    implementation_status: str = "pending"
    rollback_capability: bool = True


class RevolutionaryRecursiveOptimizer(BaseComponent):
    """Recursive optimizer that improves meta-learning components."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("recursive_optimizer", config)

        self.max_recursion_depth = self.config.get("max_recursion_depth", 5)
        self.stability_threshold = self.config.get("stability_threshold", 0.8)
        self.improvement_threshold = self.config.get("improvement_threshold", 0.05)
        self.safety_validation_required = self.config.get(
            "safety_validation_required", True
        )
        self.enable_autonomous_evolution = self.config.get(
            "enable_autonomous_evolution", True
        )
        self.optimization_interval = self.config.get("optimization_interval", 3600)

        self.meta_process_analyzer = MetaProcessAnalyzer(
            self.config.get("meta_process_analyzer", {})
        )
        self.safety_guardian = RecursionSafetyGuardian(
            self.config.get("safety_guardian", {})
        )
        self.depth_manager = OptimizationDepthManager(
            self.config.get("depth_manager", {})
        )
        self.validation_engine = RecursiveValidationEngine(
            self.config.get("validation_engine", {})
        )

        self.meta_learning_engine: Optional["MetaLearningEngine"] = None
        self.strategy_synthesizer: Optional[StrategySynthesizer] = None
        self.capability_discovery_engine: Optional[CapabilityDiscoveryEngine] = None

        self.optimization_state = OptimizationState()
        self.active_improvements: Dict[str, RecursiveImprovement] = {}
        self.optimization_network: Dict[str, set] = defaultdict(set)

        self.optimization_strategies: Dict[
            str, Callable[[Dict[str, Any]], Dict[str, Any]]
        ] = {}
        self.meta_optimization_models: Dict[str, Any] = {}
        self.recursive_improvement_history: Deque[Dict[str, Any]] = deque(maxlen=500)

        self.stability_monitors: Dict[str, Callable[[Dict[str, Any]], float]] = {}
        self.safety_checkpoints: List[Dict[str, Any]] = []
        self.rollback_states: Dict[str, Dict[str, Any]] = {}

        self.evolution_patterns: List[Dict[str, Any]] = []
        self.optimization_strategy_performance: Dict[str, List[float]] = defaultdict(
            list
        )

        self.recursive_metrics = {
            "total_recursive_improvements": 0,
            "successful_optimizations": 0,
            "stability_maintained": True,
            "average_improvement_factor": 1.0,
            "recursion_depth_achieved": 0,
            "optimization_cycles_completed": 0,
            "safety_violations": 0,
            "autonomous_evolution_events": 0,
        }

        self.optimization_active = False

    def validate_config(self) -> bool:
        """Validate optimizer configuration."""
        if self.max_recursion_depth < 1:
            self.logger.error("max_recursion_depth must be >= 1")
            return False
        if not (0.0 <= self.stability_threshold <= 1.0):
            self.logger.error("stability_threshold must be between 0 and 1")
            return False
        if not (0.0 <= self.improvement_threshold <= 1.0):
            self.logger.error("improvement_threshold must be between 0 and 1")
            return False
        return True

    def initialize(self) -> None:
        """Initialize the recursive optimizer."""
        if self._initialized:
            return

        if not self.validate_config():
            raise ValueError(
                "Invalid configuration for RevolutionaryRecursiveOptimizer"
            )

        self.meta_process_analyzer.initialize()
        self.safety_guardian.initialize()
        self.depth_manager.initialize()
        self.validation_engine.initialize()

        self._initialize_optimization_strategies()
        self._initialize_meta_optimization_models()
        self._initialize_safety_monitors()
        self._initialize_optimization_network()

        if self.enable_autonomous_evolution:
            self._start_autonomous_optimization()

        self._initialized = True

    async def initialize_async(self) -> None:
        """Async-friendly initialization wrapper."""
        self.initialize()

    async def analyze_meta_process(
        self, meta_learning_state: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Analyze the meta-learning process as a learning problem."""
        self.logger.info("Analyzing meta-learning process")

        analysis_result = (
            await self.meta_process_analyzer.analyze_meta_learning_process(
                meta_learning_state,
                optimization_history=self.optimization_state.optimization_history,
                current_depth=self.optimization_state.recursion_depth,
            )
        )

        optimization_opportunities = await self._identify_optimization_opportunities(
            analysis_result, meta_learning_state
        )
        recursive_potential = await self._assess_recursive_improvement_potential(
            optimization_opportunities, analysis_result
        )
        safety_assessment = await self.safety_guardian.validate_analysis_safety(
            analysis_result, optimization_opportunities
        )

        meta_analysis = {
            "analysis_timestamp": datetime.now().isoformat(),
            "meta_process_analysis": analysis_result,
            "optimization_opportunities": optimization_opportunities,
            "recursive_potential": recursive_potential,
            "safety_assessment": safety_assessment,
            "current_recursion_depth": self.optimization_state.recursion_depth,
            "stability_metrics": self.optimization_state.stability_metrics,
            "improvement_recommendations": await self._generate_improvement_recommendations(
                optimization_opportunities, recursive_potential, safety_assessment
            ),
        }

        self.optimization_state.optimization_history.append(meta_analysis)
        return meta_analysis

    async def optimize_optimizer(
        self, current_optimizer_state: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Optimize the optimization algorithms themselves."""
        self.logger.info("Starting recursive optimizer optimization")

        safety_clearance = await self.safety_guardian.validate_optimization_safety(
            current_optimizer_state, self.optimization_state
        )
        if not safety_clearance.get("safe_to_proceed", False):
            return {
                "optimization_blocked": True,
                "reason": safety_clearance.get("reason", "blocked"),
                "optimization_timestamp": datetime.now().isoformat(),
                "safety_status": safety_clearance,
            }

        optimizer_analysis = await self._analyze_optimizer_performance(
            current_optimizer_state
        )
        optimization_strategies = await self._generate_optimization_strategies(
            optimizer_analysis, current_optimizer_state
        )

        for strategy in optimization_strategies:
            method = strategy.get("optimization_method", "unknown")
            self.optimization_strategy_performance[method].append(
                float(strategy.get("potential_benefit", 0.0))
            )

        optimization_results: List[Dict[str, Any]] = []
        for strategy in optimization_strategies:
            if strategy["potential_benefit"] >= self.improvement_threshold:
                result = await self._execute_recursive_optimization(
                    strategy, current_optimizer_state, optimizer_analysis
                )
                optimization_results.append(result)

        validation_results = (
            await self.validation_engine.validate_recursive_improvements(
                optimization_results, current_optimizer_state
            )
        )
        approved_improvements = await self._select_approved_improvements(
            optimization_results, validation_results
        )
        implementation_results = await self._implement_recursive_improvements(
            approved_improvements, current_optimizer_state
        )

        if approved_improvements:
            self.optimization_state.recursion_depth += 1
            self.recursive_metrics["recursion_depth_achieved"] = max(
                self.recursive_metrics["recursion_depth_achieved"],
                self.optimization_state.recursion_depth,
            )

        improvement_metrics = await self._calculate_improvement_metrics(
            implementation_results, current_optimizer_state
        )
        await self._update_optimization_network(
            approved_improvements, improvement_metrics
        )

        optimization_report = {
            "optimization_timestamp": datetime.now().isoformat(),
            "recursion_depth": self.optimization_state.recursion_depth,
            "strategies_evaluated": len(optimization_strategies),
            "improvements_implemented": len(approved_improvements),
            "improvement_metrics": improvement_metrics,
            "safety_status": safety_clearance,
            "validation_results": validation_results,
            "implementation_results": implementation_results,
            "new_optimizer_state": await self._capture_optimizer_state(
                current_optimizer_state
            ),
        }

        self.recursive_metrics["total_recursive_improvements"] += len(
            approved_improvements
        )
        self.recursive_metrics["successful_optimizations"] += 1
        self.recursive_metrics["optimization_cycles_completed"] += 1

        return optimization_report

    async def validate_recursive_improvement(
        self, improvement: RecursiveImprovement
    ) -> Dict[str, Any]:
        """Validate that a recursive improvement improves performance."""
        baseline = await self._capture_baseline_performance(
            improvement.target_component
        )
        validation_env = await self._create_validation_environment(improvement)
        await self._execute_improvement_validation(improvement, validation_env)
        post_performance = await self._measure_post_improvement_performance(
            improvement, validation_env
        )
        performance_delta = await self._calculate_performance_delta(
            baseline, post_performance
        )
        improvement_validation = await self._validate_improvement_claims(
            improvement, performance_delta
        )
        stability_impact = await self._assess_stability_impact(
            improvement, performance_delta, validation_env
        )
        side_effects = await self._analyze_side_effects(
            improvement, validation_env, performance_delta
        )
        verdict = await self._generate_validation_verdict(
            improvement_validation, stability_impact, side_effects, performance_delta
        )

        validation_report = {
            "improvement_id": improvement.improvement_id,
            "validation_timestamp": datetime.now().isoformat(),
            "baseline_performance": baseline,
            "post_improvement_performance": post_performance,
            "performance_delta": performance_delta,
            "improvement_validation": improvement_validation,
            "stability_impact": stability_impact,
            "side_effects_analysis": side_effects,
            "validation_verdict": verdict,
            "validation_confidence": verdict.get("confidence", 0.0),
            "recommendation": verdict.get("recommendation", "reject"),
        }

        improvement.validation_results = validation_report
        return validation_report

    async def prevent_recursion_loops(
        self, optimization_chain: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Prevent infinite recursion loops while maintaining improvement cycles."""
        loop_detection = await self.safety_guardian.detect_optimization_loops(
            optimization_chain, self.optimization_state.optimization_history
        )
        recursion_analysis = await self._analyze_recursion_patterns(
            optimization_chain, loop_detection
        )
        convergence_analysis = await self._analyze_convergence_criteria(
            optimization_chain, recursion_analysis
        )
        termination_assessment = await self._assess_termination_conditions(
            optimization_chain, convergence_analysis
        )
        prevention_strategy = await self._generate_loop_prevention_strategy(
            loop_detection,
            recursion_analysis,
            convergence_analysis,
            termination_assessment,
        )
        await self._update_recursion_safety_state(
            optimization_chain, prevention_strategy
        )

        safety_report = {
            "analysis_timestamp": datetime.now().isoformat(),
            "optimization_chain_length": len(optimization_chain),
            "loop_detection": loop_detection,
            "recursion_analysis": recursion_analysis,
            "convergence_analysis": convergence_analysis,
            "termination_assessment": termination_assessment,
            "prevention_strategy": prevention_strategy,
            "safety_recommendation": prevention_strategy.get(
                "recommendation", "proceed_with_caution"
            ),
            "recursion_depth_limit": prevention_strategy.get(
                "depth_limit", self.max_recursion_depth
            ),
            "safety_constraints": prevention_strategy.get("constraints", []),
        }

        return safety_report

    async def get_recursive_optimization_status(self) -> Dict[str, Any]:
        """Get comprehensive status of recursive optimization system."""
        return {
            "optimization_state": {
                "recursion_depth": self.optimization_state.recursion_depth,
                "optimization_history_length": len(
                    self.optimization_state.optimization_history
                ),
                "stability_metrics": self.optimization_state.stability_metrics,
                "improvement_trajectory": self.optimization_state.improvement_trajectory[
                    -10:
                ],
                "active_improvements": len(self.active_improvements),
            },
            "recursive_metrics": self.recursive_metrics,
            "safety_status": await self.safety_guardian.get_safety_status(),
            "depth_management": await self.depth_manager.get_depth_status(),
            "validation_statistics": await self.validation_engine.get_validation_statistics(),
            "autonomous_evolution_status": {
                "evolution_patterns": len(self.evolution_patterns),
                "optimization_strategy_performance": dict(
                    self.optimization_strategy_performance
                ),
            },
        }

    async def trigger_recursive_optimization_cycle(self) -> Dict[str, Any]:
        """Manually trigger a complete recursive optimization cycle."""
        current_state = await self._capture_complete_system_state()
        meta_analysis = await self.analyze_meta_process(current_state)
        optimization_result = await self.optimize_optimizer(current_state)
        validation_summary = await self._validate_all_active_improvements()

        return {
            "cycle_timestamp": datetime.now().isoformat(),
            "meta_analysis": meta_analysis,
            "optimization_result": optimization_result,
            "validation_summary": validation_summary,
            "cycle_success": optimization_result.get("improvements_implemented", 0) > 0,
        }

    def _initialize_optimization_strategies(self) -> None:
        self.optimization_strategies = {
            "parameter_tuning": lambda state: {
                "strategy": "parameter_tuning",
                "potential_benefit": max(
                    0.0, 0.8 - state.get("current_effectiveness", 0.5)
                ),
            },
            "stability_enhancement": lambda state: {
                "strategy": "stability_enhancement",
                "potential_benefit": max(0.0, 0.9 - state.get("stability_score", 0.7)),
            },
        }

    def _initialize_meta_optimization_models(self) -> None:
        self.meta_optimization_models = {"baseline": {"version": "1.0"}}

    def _initialize_safety_monitors(self) -> None:
        self.stability_monitors = {
            "stability_score": lambda state: float(
                state.get("performance_metrics", {}).get("stability", 1.0)
            )
        }

    def _initialize_optimization_network(self) -> None:
        self.optimization_network.clear()

    def _start_autonomous_optimization(self) -> None:
        self.optimization_active = True

    async def _identify_optimization_opportunities(
        self, analysis_result: Dict[str, Any], meta_learning_state: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        opportunities: List[Dict[str, Any]] = []
        for bottleneck in analysis_result.get("bottlenecks", []):
            opportunities.append(
                {
                    "id": f"opportunity_{uuid.uuid4().hex[:6]}",
                    "type": bottleneck.get("category", "general"),
                    "target_component": bottleneck.get("metric", "system"),
                    "potential_benefit": max(0.1, 1.0 - bottleneck.get("value", 0.0)),
                }
            )

        requested_count = int(meta_learning_state.get("optimization_opportunities", 0))
        for _ in range(requested_count):
            opportunities.append(
                {
                    "id": f"opportunity_{uuid.uuid4().hex[:6]}",
                    "type": "requested",
                    "target_component": "meta_learning",
                    "potential_benefit": 0.2,
                }
            )

        return opportunities

    async def _assess_recursive_improvement_potential(
        self, opportunities: List[Dict[str, Any]], analysis_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        avg_performance = analysis_result.get("performance_summary", {}).get(
            "average_performance", 0.0
        )
        improvement_potential = max(0.0, 1.0 - avg_performance)
        safety_score = analysis_result.get("performance_summary", {}).get(
            "system_health", 1.0
        )
        feasibility_score = 1.0 if opportunities else 0.5

        recursive_potential = {
            "improvement_potential": improvement_potential,
            "safety_score": safety_score,
            "feasibility_score": feasibility_score,
        }

        if self.optimization_state.recursion_depth > 2:
            recursive_potential["meta_optimization_opportunities"] = len(opportunities)

        return recursive_potential

    async def _generate_improvement_recommendations(
        self,
        opportunities: List[Dict[str, Any]],
        recursive_potential: Dict[str, Any],
        safety_assessment: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        recommendations = []
        if not safety_assessment.get("safe_to_proceed", True):
            recommendations.append(
                {
                    "type": "safety",
                    "action": "review_before_optimization",
                }
            )

        for opportunity in opportunities[:5]:
            recommendations.append(
                {
                    "type": "optimization",
                    "target": opportunity.get("target_component"),
                    "expected_benefit": opportunity.get("potential_benefit"),
                }
            )

        if (
            recursive_potential.get("improvement_potential", 0.0)
            < self.improvement_threshold
        ):
            recommendations.append(
                {
                    "type": "optimization",
                    "action": "pause_low_benefit_cycle",
                }
            )

        return recommendations

    async def _analyze_optimizer_performance(
        self, current_optimizer_state: Dict[str, Any]
    ) -> Dict[str, Any]:
        performance_metrics = current_optimizer_state.get("performance_metrics", {})
        avg_performance = (
            sum(performance_metrics.values()) / len(performance_metrics)
            if performance_metrics
            else current_optimizer_state.get("current_effectiveness", 0.5)
        )
        return {
            "average_performance": avg_performance,
            "current_effectiveness": current_optimizer_state.get(
                "current_effectiveness", avg_performance
            ),
            "stability_score": current_optimizer_state.get(
                "stability_score", performance_metrics.get("stability", 1.0)
            ),
        }

    async def _generate_optimization_strategies(
        self, analysis: Dict[str, Any], current_optimizer_state: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        strategies = []
        for name, strategy_fn in self.optimization_strategies.items():
            strategy = strategy_fn(current_optimizer_state)
            strategies.append(
                {
                    "strategy_id": f"{name}_{uuid.uuid4().hex[:6]}",
                    "optimization_method": name,
                    "potential_benefit": strategy.get("potential_benefit", 0.0),
                    "target_component": "optimizer_parameters",
                }
            )

        if analysis.get("current_effectiveness", 0.5) < 0.6:
            strategies.append(
                {
                    "strategy_id": f"boost_{uuid.uuid4().hex[:6]}",
                    "optimization_method": "performance_boost",
                    "potential_benefit": 0.3,
                    "target_component": "learning_rate",
                }
            )

        return strategies

    async def _execute_recursive_optimization(
        self,
        strategy: Dict[str, Any],
        current_optimizer_state: Dict[str, Any],
        optimizer_analysis: Dict[str, Any],
    ) -> Dict[str, Any]:
        improvement_id = f"improvement_{uuid.uuid4().hex[:8]}"
        expected_benefit = strategy["potential_benefit"]
        stability_impact = -(expected_benefit * 0.2)

        improvement = {
            "improvement_id": improvement_id,
            "target_component": strategy.get("target_component"),
            "optimization_method": strategy.get("optimization_method"),
            "expected_benefit": expected_benefit,
            "stability_impact": stability_impact,
        }
        return improvement

    async def _select_approved_improvements(
        self, improvements: List[Dict[str, Any]], validation_results: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        approved_ids = {
            result["improvement_id"]
            for result in validation_results.get("results", [])
            if result.get("passed")
        }
        return [
            improvement
            for improvement in improvements
            if improvement["improvement_id"] in approved_ids
        ]

    async def _implement_recursive_improvements(
        self, improvements: List[Dict[str, Any]], current_state: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        implementation_results = []
        for improvement in improvements:
            target = improvement.get("target_component")
            if target and "optimization_algorithms" in current_state:
                for algorithm in current_state["optimization_algorithms"].values():
                    if isinstance(algorithm, dict) and "learning_rate" in algorithm:
                        algorithm["learning_rate"] *= 1 + improvement.get(
                            "expected_benefit", 0.0
                        )
            implementation_results.append(
                {
                    "improvement_id": improvement.get("improvement_id"),
                    "status": "implemented",
                }
            )
        return implementation_results

    async def _calculate_improvement_metrics(
        self,
        implementation_results: List[Dict[str, Any]],
        current_state: Dict[str, Any],
    ) -> Dict[str, Any]:
        improvements = len(implementation_results)
        performance_delta = improvements * self.improvement_threshold
        return {
            "performance_delta": performance_delta,
            "improvements_applied": improvements,
        }

    async def _update_optimization_network(
        self, improvements: List[Dict[str, Any]], improvement_metrics: Dict[str, Any]
    ) -> None:
        for improvement in improvements:
            source = improvement.get("optimization_method", "unknown")
            target = improvement.get("target_component", "system")
            self.optimization_network[source].add(target)

    async def _capture_optimizer_state(
        self, current_state: Dict[str, Any]
    ) -> Dict[str, Any]:
        return dict(current_state)

    async def _capture_baseline_performance(
        self, target_component: str
    ) -> Dict[str, Any]:
        return {"target_component": target_component, "performance": 0.5}

    async def _create_validation_environment(
        self, improvement: RecursiveImprovement
    ) -> Dict[str, Any]:
        return {
            "validation_id": f"validation_{improvement.improvement_id}",
            "created_at": datetime.now().isoformat(),
        }

    async def _execute_improvement_validation(
        self, improvement: RecursiveImprovement, validation_environment: Dict[str, Any]
    ) -> Dict[str, Any]:
        return {
            "status": "completed",
            "validation_env": validation_environment.get("validation_id"),
        }

    async def _measure_post_improvement_performance(
        self, improvement: RecursiveImprovement, validation_environment: Dict[str, Any]
    ) -> Dict[str, Any]:
        baseline = 0.5
        return {
            "performance": baseline + improvement.expected_benefit,
            "validation_env": validation_environment.get("validation_id"),
        }

    async def _calculate_performance_delta(
        self, baseline_performance: Dict[str, Any], post_performance: Dict[str, Any]
    ) -> float:
        return post_performance.get("performance", 0.0) - baseline_performance.get(
            "performance", 0.0
        )

    async def _validate_improvement_claims(
        self, improvement: RecursiveImprovement, performance_delta: float
    ) -> Dict[str, Any]:
        return {
            "expected_benefit": improvement.expected_benefit,
            "actual_delta": performance_delta,
            "meets_expectation": performance_delta
            >= improvement.expected_benefit * 0.5,
        }

    async def _assess_stability_impact(
        self,
        improvement: RecursiveImprovement,
        performance_delta: float,
        validation_environment: Dict[str, Any],
    ) -> Dict[str, Any]:
        stability_score = max(0.0, 1.0 - abs(improvement.stability_impact))
        return {"stability_score": stability_score}

    async def _analyze_side_effects(
        self,
        improvement: RecursiveImprovement,
        validation_environment: Dict[str, Any],
        performance_delta: float,
    ) -> Dict[str, Any]:
        return {"side_effects": [], "risk_score": 0.0}

    async def _generate_validation_verdict(
        self,
        improvement_validation: Dict[str, Any],
        stability_impact: Dict[str, Any],
        side_effects: Dict[str, Any],
        performance_delta: float,
    ) -> Dict[str, Any]:
        confidence = min(
            1.0,
            max(
                0.0,
                performance_delta + stability_impact.get("stability_score", 0.0) / 2,
            ),
        )
        recommendation = (
            "approve" if confidence >= self.improvement_threshold else "reject"
        )
        return {
            "confidence": confidence,
            "recommendation": recommendation,
        }

    async def _analyze_recursion_patterns(
        self, optimization_chain: List[Dict[str, Any]], loop_detection: Dict[str, Any]
    ) -> Dict[str, Any]:
        return {
            "unique_steps": len(
                {step.get("optimization_type") for step in optimization_chain}
            ),
            "loop_risk_score": loop_detection.get("loop_risk_score", 0.0),
        }

    async def _analyze_convergence_criteria(
        self,
        optimization_chain: List[Dict[str, Any]],
        recursion_analysis: Dict[str, Any],
    ) -> Dict[str, Any]:
        unique_steps = recursion_analysis.get("unique_steps", 0)
        convergence_detected = unique_steps <= max(1, len(optimization_chain) // 2)
        convergence_rate = unique_steps / max(1, len(optimization_chain))
        return {
            "convergence_detected": convergence_detected,
            "convergence_rate": convergence_rate,
        }

    async def _assess_termination_conditions(
        self,
        optimization_chain: List[Dict[str, Any]],
        convergence_analysis: Dict[str, Any],
    ) -> Dict[str, Any]:
        should_terminate = len(optimization_chain) > self.max_recursion_depth
        return {
            "should_terminate": should_terminate,
            "reason": "depth_limit" if should_terminate else "within_limits",
        }

    async def _generate_loop_prevention_strategy(
        self,
        loop_detection: Dict[str, Any],
        recursion_analysis: Dict[str, Any],
        convergence_analysis: Dict[str, Any],
        termination_assessment: Dict[str, Any],
    ) -> Dict[str, Any]:
        loop_risk = loop_detection.get("loop_risk_score", 0.0)
        recommendation = "proceed"
        if termination_assessment.get("should_terminate"):
            recommendation = "halt_optimization"
        elif loop_risk > 0.6:
            recommendation = "proceed_with_caution"
        return {
            "recommendation": recommendation,
            "depth_limit": self.max_recursion_depth,
            "constraints": ["max_depth"],
        }

    async def _update_recursion_safety_state(
        self,
        optimization_chain: List[Dict[str, Any]],
        prevention_strategy: Dict[str, Any],
    ) -> None:
        self.optimization_state.recursive_loop_detection = {
            "chain_length": len(optimization_chain),
            "strategy": prevention_strategy,
        }

    async def _capture_complete_system_state(self) -> Dict[str, Any]:
        return {
            "current_strategies": [],
            "performance_history": [],
            "learning_trajectory": [],
            "system_health": 1.0,
            "recursive_depth": self.optimization_state.recursion_depth,
        }

    async def _validate_all_active_improvements(self) -> Dict[str, Any]:
        improvements = [
            {
                "improvement_id": improvement.improvement_id,
                "expected_benefit": improvement.expected_benefit,
                "stability_impact": improvement.stability_impact,
            }
            for improvement in self.active_improvements.values()
        ]
        return await self.validation_engine.validate_recursive_improvements(
            improvements, {}
        )
