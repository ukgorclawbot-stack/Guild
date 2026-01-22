"""Meta Learning Engine - the central orchestrator for meta-learning processes."""

import asyncio
import logging
from typing import List, Dict, Any, Optional, Callable
from datetime import datetime

from .base import BaseComponent, LearningTask, TaskAnalysis
from .types import AlgorithmType, Domain, TaskContext, ComputationalRequirements
from ..strategy import LearningStrategy, StrategyRepository
from ..config import get_config
from ..utils.monitoring import PerformanceTracker
from ..discovery import CapabilityDiscoveryEngine
from ..safety import UltimateSafetyGuardian
from ..integration import AASIntegrationOrchestrator
from ..synthesis import StrategySynthesizer
from ..recursive import (
    RevolutionaryRecursiveOptimizer,
    RecursiveIntegrationOrchestrator,
)
from ..system import UltimateSystemOrchestrator


class MetaLearningEngine(BaseComponent):
    """Central orchestrator that manages the entire meta-learning process."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__("MetaLearningEngine", config)

        self.global_config = get_config()
        self.strategy_repository = StrategyRepository()
        self.performance_tracker = PerformanceTracker()
        self.capability_discovery_engine = CapabilityDiscoveryEngine()
        self.strategy_synthesizer = StrategySynthesizer(
            self.config.get("strategy_synthesizer", {})
        )
        self.safety_guardian = UltimateSafetyGuardian(
            self.config.get("safety_guardian", {})
        )
        self.aas_integration = AASIntegrationOrchestrator(
            self.config.get("aas_integration", {})
        )
        self.recursive_integration = RecursiveIntegrationOrchestrator(
            self.config.get("recursive_integration", {})
        )
        self.system_orchestrator = UltimateSystemOrchestrator(
            self.config.get("system_orchestrator", {})
        )
        recursive_config = dict(self.config.get("recursive_optimizer", {}))
        recursive_config.setdefault(
            "max_recursion_depth", self.global_config.max_recursive_depth
        )
        recursive_config.setdefault(
            "improvement_threshold",
            self.global_config.performance_improvement_threshold,
        )
        self.recursive_optimizer = RevolutionaryRecursiveOptimizer(recursive_config)
        self.recursive_optimizer.strategy_synthesizer = self.strategy_synthesizer

        # Task analysis components
        self._task_analyzers: Dict[str, Callable] = {}
        self._strategy_selectors: Dict[str, Callable] = {}

        # Learning cycle state
        self._active_learning_cycles = {}
        self._cycle_counter = 0

        # Initialize default analyzers and selectors
        self._initialize_default_components()

    def initialize(self) -> None:
        """Initialize the Meta Learning Engine."""
        if self._initialized:
            return

        self.logger.info("Initializing Meta Learning Engine")

        # Validate configuration
        if not self.validate_config():
            raise ValueError("Invalid configuration for Meta Learning Engine")

        # Initialize capability discovery engine
        try:
            self.capability_discovery_engine.initialize()
        except Exception as e:
            self.logger.warning(
                f"Capability discovery engine initialization failed: {e}"
            )

        # Initialize safety guardian
        try:
            self.safety_guardian.initialize()
        except Exception as e:
            self.logger.warning(f"Safety guardian initialization failed: {e}")

        # Initialize AAS integration orchestrator
        try:
            self.aas_integration.meta_learning_engine = self
            self.aas_integration.strategy_synthesizer = self.strategy_synthesizer
            self.aas_integration.capability_discovery_engine = (
                self.capability_discovery_engine
            )
            self.aas_integration.initialize()
        except Exception as e:
            self.logger.warning(f"AAS integration initialization failed: {e}")

        # Initialize recursive integration orchestrator
        try:
            self.recursive_integration.connect_components(
                meta_learning_engine=self,
                strategy_synthesizer=self.strategy_synthesizer,
                capability_discovery_engine=self.capability_discovery_engine,
            )
            self.recursive_integration.initialize()
        except Exception as e:
            self.logger.warning(f"Recursive integration initialization failed: {e}")

        # Initialize system orchestrator
        try:
            self.system_orchestrator.meta_learning_engine = self
            self.system_orchestrator.strategy_synthesizer = self.strategy_synthesizer
            self.system_orchestrator.capability_discovery_engine = (
                self.capability_discovery_engine
            )
            self.system_orchestrator.recursive_orchestrator = self.recursive_integration
            self.system_orchestrator.safety_guardian = self.safety_guardian
            self.system_orchestrator.aas_integration = self.aas_integration
            self.system_orchestrator.initialize()
        except Exception as e:
            self.logger.warning(f"System orchestrator initialization failed: {e}")

        # Initialize recursive optimizer
        try:
            self.recursive_optimizer.meta_learning_engine = self
            self.recursive_optimizer.strategy_synthesizer = self.strategy_synthesizer
            self.recursive_optimizer.capability_discovery_engine = (
                self.capability_discovery_engine
            )
            self.recursive_optimizer.initialize()
        except Exception as e:
            self.logger.warning(f"Recursive optimizer initialization failed: {e}")

        # Initialize strategy repository
        self.logger.info("Loading strategy repository")
        repo_stats = self.strategy_repository.get_repository_stats()
        self.logger.info(f"Loaded {repo_stats['total_strategies']} strategies")

        # Register default strategies if repository is empty
        if repo_stats["total_strategies"] == 0:
            self._register_default_strategies()

        self._initialized = True
        self.logger.info("Meta Learning Engine initialized successfully")

    def validate_config(self) -> bool:
        """Validate component configuration."""
        required_keys = []  # Add any required config keys here

        for key in required_keys:
            if key not in self.config:
                self.logger.error(f"Missing required config key: {key}")
                return False

        return True

    def _initialize_default_components(self) -> None:
        """Initialize default task analyzers and strategy selectors."""
        # Register default task analyzer
        self._task_analyzers["default"] = self._default_task_analyzer

        # Register default strategy selector
        self._strategy_selectors["default"] = self._default_strategy_selector
        self._strategy_selectors["performance_based"] = self._performance_based_selector
        self._strategy_selectors["domain_specific"] = self._domain_specific_selector

    def analyze_task(self, task: LearningTask) -> TaskAnalysis:
        """Analyze incoming learning tasks and determine characteristics."""
        operation_id = self.performance_tracker.start_operation(
            "task_analysis", {"task_id": task.id, "task_name": task.name}
        )

        try:
            self.logger.info(f"Analyzing task: {task.name} (ID: {task.id})")

            # Use appropriate task analyzer
            analyzer = self._task_analyzers.get("default", self._default_task_analyzer)
            analysis = analyzer(task)

            # Add capability recommendations if available
            try:
                recommendations = (
                    self.capability_discovery_engine.recommend_capabilities_for_task(
                        analysis
                    )
                )
                analysis.capability_recommendations = recommendations
            except Exception as e:
                self.logger.warning(f"Capability recommendations unavailable: {e}")

            self.performance_tracker.end_operation(
                operation_id,
                success=True,
                final_metrics={"complexity_score": analysis.complexity_score},
            )

            self.logger.info(
                f"Task analysis completed for {task.id}: complexity={analysis.complexity_score:.2f}"
            )
            return analysis

        except Exception as e:
            self.performance_tracker.end_operation(
                operation_id, success=False, error_message=str(e)
            )
            self.logger.error(f"Error analyzing task {task.id}: {e}")
            raise

    def select_strategies(
        self, analysis: TaskAnalysis, selector_type: str = "performance_based"
    ) -> List[LearningStrategy]:
        """Select optimal learning strategies based on task analysis."""
        operation_id = self.performance_tracker.start_operation(
            "strategy_selection",
            {"task_id": analysis.task_id, "selector_type": selector_type},
        )

        try:
            self.logger.info(
                f"Selecting strategies for task {analysis.task_id} using {selector_type}"
            )

            # Use appropriate strategy selector
            selector = self._strategy_selectors.get(
                selector_type, self._default_strategy_selector
            )
            strategies = selector(analysis)

            self.performance_tracker.end_operation(
                operation_id,
                success=True,
                final_metrics={"strategies_selected": len(strategies)},
            )

            strategy_names = [s.name for s in strategies]
            self.logger.info(f"Selected {len(strategies)} strategies: {strategy_names}")
            return strategies

        except Exception as e:
            self.performance_tracker.end_operation(
                operation_id, success=False, error_message=str(e)
            )
            self.logger.error(
                f"Error selecting strategies for task {analysis.task_id}: {e}"
            )
            raise

    def execute_learning_cycle(
        self, task: LearningTask, strategies: List[LearningStrategy]
    ) -> Dict[str, Any]:
        """Execute a complete learning cycle with the given strategies."""
        cycle_id = f"cycle_{self._cycle_counter}"
        self._cycle_counter += 1

        operation_id = self.performance_tracker.start_operation(
            "learning_cycle",
            {
                "cycle_id": cycle_id,
                "task_id": task.id,
                "strategies_count": len(strategies),
            },
        )

        try:
            self.logger.info(f"Starting learning cycle {cycle_id} for task {task.id}")

            cycle_state = {
                "cycle_id": cycle_id,
                "task": task,
                "strategies": strategies,
                "start_time": datetime.now(),
                "results": {},
                "best_strategy": None,
                "best_performance": 0.0,
            }

            self._active_learning_cycles[cycle_id] = cycle_state

            # Execute each strategy and collect results
            for strategy in strategies:
                try:
                    result = self._execute_strategy(task, strategy)
                    cycle_state["results"][strategy.id] = result

                    # Track best performing strategy
                    performance = result.get("performance", 0.0)
                    if performance > cycle_state["best_performance"]:
                        cycle_state["best_performance"] = performance
                        cycle_state["best_strategy"] = strategy

                except Exception as e:
                    self.logger.error(f"Error executing strategy {strategy.id}: {e}")
                    cycle_state["results"][strategy.id] = {
                        "error": str(e),
                        "performance": 0.0,
                    }

            # Update strategy performance in repository
            self._update_strategy_performances(cycle_state)

            cycle_state["end_time"] = datetime.now()
            cycle_state["duration"] = (
                cycle_state["end_time"] - cycle_state["start_time"]
            )

            # Clean up active cycle
            del self._active_learning_cycles[cycle_id]

            self.performance_tracker.end_operation(
                operation_id,
                success=True,
                final_metrics={
                    "best_performance": cycle_state["best_performance"],
                    "strategies_executed": len(cycle_state["results"]),
                },
            )

            self.logger.info(
                f"Learning cycle {cycle_id} completed. Best performance: {cycle_state['best_performance']:.3f}"
            )
            return cycle_state

        except Exception as e:
            if cycle_id in self._active_learning_cycles:
                del self._active_learning_cycles[cycle_id]

            self.performance_tracker.end_operation(
                operation_id, success=False, error_message=str(e)
            )
            self.logger.error(f"Error in learning cycle {cycle_id}: {e}")
            raise

    def trigger_recursive_improvement(self) -> Dict[str, Any]:
        """Trigger recursive improvement of the meta-learning process itself."""
        self.logger.info("Triggering recursive improvement process")

        operation_id = self.performance_tracker.start_operation("recursive_improvement")

        try:
            if not self.recursive_optimizer._initialized:
                self.recursive_optimizer.initialize()

            meta_state = self._build_recursive_meta_state()
            meta_analysis = asyncio.run(
                self.recursive_optimizer.analyze_meta_process(meta_state)
            )

            optimizer_state = self._build_recursive_optimizer_state(meta_state)
            optimization_result = asyncio.run(
                self.recursive_optimizer.optimize_optimizer(optimizer_state)
            )

            summary = {
                "meta_analysis": meta_analysis,
                "optimization_result": optimization_result,
                "timestamp": datetime.now().isoformat(),
            }

            self.performance_tracker.end_operation(
                operation_id,
                success=True,
                final_metrics={
                    "improvements": optimization_result.get(
                        "improvements_implemented", 0
                    ),
                    "recursion_depth": optimization_result.get("recursion_depth", 0),
                },
            )

            return summary

        except Exception as e:
            self.performance_tracker.end_operation(
                operation_id, success=False, error_message=str(e)
            )
            self.logger.error(f"Error in recursive improvement: {e}")
            raise

    def _default_task_analyzer(self, task: LearningTask) -> TaskAnalysis:
        """Default task analysis implementation."""
        context = task.context

        # Calculate complexity score based on various factors
        complexity_factors = [
            context.complexity_level / 10.0,  # Normalize to 0-1
            min(context.data_size / 1000000, 1.0),  # Normalize large datasets
            min(context.feature_dimensions / 1000, 1.0),  # Normalize high dimensions
            context.noise_level,  # Already 0-1
            1.0
            - context.accuracy_requirements,  # Higher accuracy req = higher complexity
        ]

        complexity_score = sum(complexity_factors) / len(complexity_factors)

        # Recommend algorithms based on domain and complexity
        recommended_algorithms = []

        if context.domain in [Domain.CLASSIFICATION, Domain.REGRESSION]:
            if complexity_score < 0.3:
                recommended_algorithms = [AlgorithmType.SUPERVISED]
            elif complexity_score < 0.7:
                recommended_algorithms = [
                    AlgorithmType.SUPERVISED,
                    AlgorithmType.HYBRID,
                ]
            else:
                recommended_algorithms = [
                    AlgorithmType.META_LEARNING,
                    AlgorithmType.HYBRID,
                ]
        elif context.domain == Domain.OPTIMIZATION:
            recommended_algorithms = [
                AlgorithmType.REINFORCEMENT,
                AlgorithmType.META_LEARNING,
            ]
        else:
            recommended_algorithms = [AlgorithmType.HYBRID, AlgorithmType.META_LEARNING]

        # Estimate resource requirements
        estimated_resources = {
            "cpu_cores": max(1, int(complexity_score * 8)),
            "memory_mb": max(512, int(complexity_score * 4096)),
            "estimated_time_minutes": max(1, int(complexity_score * 60)),
        }

        # Estimate success probability
        success_probability = max(0.1, 1.0 - (complexity_score * 0.5))

        return TaskAnalysis(
            task_id=task.id,
            complexity_score=complexity_score,
            recommended_algorithms=recommended_algorithms,
            estimated_resources=estimated_resources,
            success_probability=success_probability,
            task_domain=context.domain,
        )

    def _default_strategy_selector(
        self, analysis: TaskAnalysis
    ) -> List[LearningStrategy]:
        """Default strategy selection implementation."""
        # Get all strategies and filter by recommended algorithms
        all_strategies = self.strategy_repository.get_all_strategies()

        candidate_strategies = [
            s
            for s in all_strategies
            if s.algorithm_type in analysis.recommended_algorithms
        ]

        # If no candidates found, fall back to all strategies
        if not candidate_strategies:
            candidate_strategies = all_strategies

        # Sort by ranking and return top strategies
        ranked_strategies = sorted(
            candidate_strategies,
            key=lambda s: self.strategy_repository.get_strategy_ranking(s.id),
            reverse=True,
        )

        # Return top 3 strategies
        return ranked_strategies[:3]

    def _performance_based_selector(
        self, analysis: TaskAnalysis
    ) -> List[LearningStrategy]:
        """Select strategies based on historical performance."""
        # Get strategies ranked by performance
        ranked_strategies = self.strategy_repository.get_ranked_strategies(limit=5)

        # Filter by recommended algorithms if available
        if analysis.recommended_algorithms:
            filtered_strategies = [
                s
                for s in ranked_strategies
                if s.algorithm_type in analysis.recommended_algorithms
            ]
            if filtered_strategies:
                return filtered_strategies[:3]

        return ranked_strategies[:3]

    def _domain_specific_selector(
        self, analysis: TaskAnalysis
    ) -> List[LearningStrategy]:
        """Select strategies specific to the task domain."""
        # This would need access to task domain information
        # For now, use default selector
        return self._default_strategy_selector(analysis)

    def _execute_strategy(
        self, task: LearningTask, strategy: LearningStrategy
    ) -> Dict[str, Any]:
        """Execute a single strategy on a task."""
        self.logger.debug(f"Executing strategy {strategy.name} on task {task.id}")

        # This is a placeholder implementation
        # In a real system, this would execute the actual learning algorithm

        # Simulate strategy execution with some randomness
        import random

        base_performance = 0.5 + (random.random() * 0.4)  # 0.5 to 0.9

        # Adjust based on strategy ranking
        ranking = self.strategy_repository.get_strategy_ranking(strategy.id)
        performance = min(0.95, base_performance + (ranking * 0.1))

        return {
            "performance": performance,
            "execution_time": random.uniform(1.0, 10.0),
            "resource_usage": {
                "cpu_percent": random.uniform(10, 80),
                "memory_mb": random.uniform(100, 1000),
            },
            "metrics": {
                "accuracy": performance,
                "convergence_speed": random.uniform(0.1, 1.0),
                "stability": random.uniform(0.7, 1.0),
            },
        }

    def _update_strategy_performances(self, cycle_state: Dict[str, Any]) -> None:
        """Update strategy performance metrics in the repository."""
        for strategy_id, result in cycle_state["results"].items():
            if "error" not in result:
                performance = result.get("performance", 0.0)
                self.strategy_repository.update_strategy_performance(
                    strategy_id,
                    "accuracy",
                    performance,
                    f"cycle_{cycle_state['cycle_id']}",
                )

    def _analyze_meta_performance(self) -> Dict[str, Any]:
        """Analyze the performance of the meta-learning system itself."""
        # Get performance tracker statistics
        stats = self.performance_tracker.get_operation_stats()

        # Get repository statistics
        repo_stats = self.strategy_repository.get_repository_stats()

        return {
            "operation_stats": stats,
            "repository_stats": repo_stats,
            "active_cycles": len(self._active_learning_cycles),
        }

    def _identify_improvement_opportunities(
        self, performance_data: Dict[str, Any]
    ) -> List[str]:
        """Identify opportunities for improving the meta-learning system."""
        opportunities = []

        # Check success rate
        success_rate = performance_data["operation_stats"].get("success_rate", 1.0)
        if success_rate < 0.9:
            opportunities.append(
                f"Low success rate ({success_rate:.2f}) - improve error handling"
            )

        # Check average performance
        avg_duration = performance_data["operation_stats"].get(
            "average_duration_seconds", 0
        )
        if avg_duration > 60:  # More than 1 minute average
            opportunities.append(
                f"High average duration ({avg_duration:.1f}s) - optimize algorithms"
            )

        # Check strategy diversity
        total_strategies = performance_data["repository_stats"]["total_strategies"]
        if total_strategies < 10:
            opportunities.append(
                f"Low strategy diversity ({total_strategies}) - synthesize new strategies"
            )

        return opportunities

    def _register_default_strategies(self) -> None:
        """Register default learning strategies if repository is empty."""
        self.logger.info("Registering default learning strategies")

        # Create some basic default strategies
        default_strategies = [
            LearningStrategy(
                id="gradient_descent_basic",
                name="Basic Gradient Descent",
                description="Simple gradient descent optimization",
                algorithm_type=AlgorithmType.SUPERVISED,
                parameters={"learning_rate": 0.01, "max_iterations": 1000},
                domain_applicability=[
                    Domain.CLASSIFICATION,
                    Domain.REGRESSION,
                    Domain.GENERAL,
                ],
            ),
            LearningStrategy(
                id="random_search",
                name="Random Search",
                description="Random search optimization",
                algorithm_type=AlgorithmType.OPTIMIZATION,
                parameters={"max_evaluations": 100},
                domain_applicability=[Domain.OPTIMIZATION, Domain.GENERAL],
            ),
            LearningStrategy(
                id="ensemble_basic",
                name="Basic Ensemble",
                description="Simple ensemble of multiple models",
                algorithm_type=AlgorithmType.HYBRID,
                parameters={"n_models": 3, "voting": "majority"},
                domain_applicability=[
                    Domain.CLASSIFICATION,
                    Domain.REGRESSION,
                    Domain.GENERAL,
                ],
            ),
        ]

        for strategy in default_strategies:
            self.strategy_repository.add_strategy(strategy)

        self.logger.info(f"Registered {len(default_strategies)} default strategies")

    def get_engine_status(self) -> Dict[str, Any]:
        """Get comprehensive status of the Meta Learning Engine."""
        base_status = self.get_status()

        # Add engine-specific status
        base_status.update(
            {
                "strategy_repository_stats": self.strategy_repository.get_repository_stats(),
                "performance_stats": self.performance_tracker.get_operation_stats(),
                "active_learning_cycles": len(self._active_learning_cycles),
                "total_cycles_executed": self._cycle_counter,
                "recursive_optimizer": {
                    "initialized": self.recursive_optimizer._initialized,
                    "recursion_depth": self.recursive_optimizer.optimization_state.recursion_depth,
                    "optimization_active": self.recursive_optimizer.optimization_active,
                    "metrics": self.recursive_optimizer.recursive_metrics,
                },
                "safety_guardian": {
                    "initialized": self.safety_guardian._initialized,
                    "current_safety_level": self.safety_guardian.safety_state.current_safety_level.value,
                    "active_threats": len(
                        self.safety_guardian.safety_state.active_threats
                    ),
                    "monitoring_active": self.safety_guardian.monitoring_active,
                },
                "aas_integration": {
                    "initialized": self.aas_integration._initialized,
                    "connected_components": len(
                        self.aas_integration.connected_components
                    ),
                    "auto_discovery_enabled": self.aas_integration.auto_discovery_enabled,
                },
                "system_orchestrator": {
                    "initialized": self.system_orchestrator._initialized,
                    "system_state": self.system_orchestrator.system_state.system_state.value,
                    "intelligence_level": self.system_orchestrator.system_state.intelligence_level.value,
                },
            }
        )

        return base_status

    def _build_recursive_meta_state(self) -> Dict[str, Any]:
        operation_stats = self.performance_tracker.get_operation_stats()
        repo_stats = self.strategy_repository.get_repository_stats()

        success_rate = float(operation_stats.get("success_rate", 0.0))
        avg_duration = operation_stats.get("average_duration_seconds")
        speed_score = self._normalize_duration_score(avg_duration)
        strategy_quality = float(repo_stats.get("average_ranking", 0.0))

        synthesis_stats = self.strategy_synthesizer.get_synthesis_stats()
        synthesis_success_rate = float(synthesis_stats.get("success_rate", 0.0))
        avg_synthesis_time = synthesis_stats.get("average_synthesis_time", 0.0)
        synthesis_speed_score = self._normalize_duration_score(avg_synthesis_time)

        performance_history = [
            {
                "success_rate": success_rate,
                "speed_score": speed_score,
                "strategy_quality": strategy_quality,
                "synthesis_success_rate": synthesis_success_rate,
                "synthesis_speed_score": synthesis_speed_score,
            }
        ]

        learning_trajectory = self._collect_learning_trajectory()
        system_health = max(
            0.0,
            min(
                1.0,
                (success_rate + speed_score + strategy_quality + synthesis_success_rate)
                / 4.0,
            ),
        )

        improvement_opportunities = self._identify_improvement_opportunities(
            self._analyze_meta_performance()
        )

        current_strategies = [
            {
                "id": strategy.id,
                "algorithm_type": strategy.algorithm_type.value,
                "ranking": self.strategy_repository.get_strategy_ranking(strategy.id),
            }
            for strategy in self.strategy_repository.get_ranked_strategies(limit=10)
        ]
        if not current_strategies:
            current_strategies = [
                {
                    "id": strategy.id,
                    "algorithm_type": strategy.algorithm_type.value,
                    "ranking": 0.0,
                }
                for strategy in self.strategy_repository.get_all_strategies()[:10]
            ]

        return {
            "current_strategies": current_strategies,
            "performance_history": performance_history,
            "learning_trajectory": learning_trajectory,
            "system_health": system_health,
            "recursive_depth": self.recursive_optimizer.optimization_state.recursion_depth,
            "optimization_opportunities": len(improvement_opportunities),
            "synthesis_stats": {
                "success_rate": synthesis_success_rate,
                "average_synthesis_time": avg_synthesis_time,
                "average_synthesis_speed_score": synthesis_speed_score,
                "total_requests": synthesis_stats.get("total_synthesis_requests", 0),
            },
        }

    def _build_recursive_optimizer_state(
        self, meta_state: Dict[str, Any]
    ) -> Dict[str, Any]:
        performance_history = meta_state.get("performance_history", [{}])
        latest_metrics = performance_history[-1] if performance_history else {}

        synthesis_stats = meta_state.get("synthesis_stats", {})
        synthesis_success_rate = float(synthesis_stats.get("success_rate", 0.0))
        synthesis_speed_score = float(
            synthesis_stats.get("average_synthesis_speed_score", 0.0)
        )
        current_effectiveness = (
            latest_metrics.get("success_rate", 0.0) + synthesis_success_rate
        ) / 2.0

        return {
            "optimization_algorithms": {
                "meta_optimizer": {
                    "learning_rate": 0.01,
                    "momentum": 0.9,
                }
            },
            "performance_metrics": {
                "stability": meta_state.get("system_health", 1.0),
                "accuracy": latest_metrics.get("strategy_quality", 0.0),
                "convergence_speed": latest_metrics.get("speed_score", 0.0),
                "synthesis_success_rate": synthesis_success_rate,
                "synthesis_speed_score": synthesis_speed_score,
            },
            "optimization_history": list(
                self.recursive_optimizer.optimization_state.optimization_history
            ),
            "current_effectiveness": current_effectiveness,
            "stability_score": meta_state.get("system_health", 1.0),
        }

    def _normalize_duration_score(self, avg_duration: Optional[float]) -> float:
        if avg_duration is None:
            return 0.5
        normalized = 1.0 - min(avg_duration / 60.0, 1.0)
        return max(0.0, min(1.0, normalized))

    def _collect_learning_trajectory(self) -> List[float]:
        ranked = self.strategy_repository.get_ranked_strategies(limit=10)
        trajectory = [
            self.strategy_repository.get_strategy_ranking(s.id) for s in ranked
        ]
        return trajectory or [0.0]
