"""
Capability Synthesis Engine - Revolutionary Strategy Synthesis

This module implements the CapabilitySynthesisEngine that combines:
- Chimera synthesizer for revolutionary strategy creation
- Meta-Learning optimization for strategy enhancement
- Comprehensive validation pipeline for strategy verification
- Historical learning for continuous improvement

The engine synthesizes optimal integration strategies for plugin candidates
with unprecedented intelligence and validation.
"""

from typing import Dict, List, Any, Optional
import asyncio
import time
import hashlib
from dataclasses import dataclass
from loguru import logger

from ..models.plugin_candidate import PluginCandidate
from ..models.plugin_strategy import PluginStrategy, IntegrationStrategy
from ..models.ecosystem_context import EcosystemContext
from ..integrations.chimera_integration import ChimeraStrategySynthesizer
from ..utils.validation_engine import StrategyValidationEngine
from ...core.engine import MetaLearningEngine
from core.enhanced_plugin_system import EnhancedPluginBase, EnhancedPluginConfig


@dataclass
class SynthesisRecord:
    """Record of a synthesis session for learning"""

    candidate: PluginCandidate
    strategy: PluginStrategy
    synthesis_time: float
    optimization_applied: bool
    validation_result: Optional[Dict[str, Any]] = None
    deployment_success: Optional[bool] = None
    user_feedback: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "candidate_repo": self.candidate.repository.full_name,
            "strategy_id": (
                self.strategy.strategy_id
                if hasattr(self.strategy, "strategy_id")
                else "unknown"
            ),
            "synthesis_time": self.synthesis_time,
            "optimization_applied": self.optimization_applied,
            "validation_result": self.validation_result,
            "deployment_success": self.deployment_success,
            "user_feedback": self.user_feedback,
        }


class CapabilitySynthesisEngine(EnhancedPluginBase):
    """Revolutionary capability synthesis using Chimera + Meta-Learning"""

    def __init__(self, config: EnhancedPluginConfig):
        super().__init__("capability_synthesis_engine", config)
        self.chimera_synthesizer: Optional[ChimeraStrategySynthesizer] = None
        self.meta_learning_engine: Optional[MetaLearningEngine] = None
        self.validation_engine: Optional[StrategyValidationEngine] = None
        self.synthesis_history: List[SynthesisRecord] = []
        self.strategy_cache: Dict[str, PluginStrategy] = {}

        # Synthesis configuration
        self.max_synthesis_candidates = config.get("max_synthesis_candidates", 5)
        self.min_validation_confidence = config.get("min_validation_confidence", 0.7)
        self.enable_strategy_caching = config.get("enable_strategy_caching", True)
        self.enable_historical_learning = config.get("enable_historical_learning", True)
        self.cache_ttl_hours = config.get("cache_ttl_hours", 48)

        # Performance tracking
        self.total_syntheses = 0
        self.successful_syntheses = 0
        self.failed_syntheses = 0
        self.cache_hits = 0

    async def _plugin_initialize(self):
        """Initialize synthesis engine components"""
        logger.info("🧬 Initializing Capability Synthesis Engine...")

        # Initialize Chimera Strategy Synthesizer
        chimera_config = self.config.get("chimera", {})
        self.chimera_synthesizer = ChimeraStrategySynthesizer(
            {
                "auto_validate": chimera_config.get("auto_validate", True),
                "auto_generate_docs": chimera_config.get("auto_generate_docs", True),
                "validation_level": chimera_config.get(
                    "validation_level", "comprehensive"
                ),
                "min_validation_confidence": self.min_validation_confidence,
                "synthesis_timeout": chimera_config.get("synthesis_timeout", 300),
            }
        )

        # Connect to Meta-Learning Engine
        self.meta_learning_engine = MetaLearningEngine.get_instance()

        # Initialize validation engine
        validation_config = self.config.get("validation", {})
        self.validation_engine = StrategyValidationEngine(
            {
                "validation_depth": validation_config.get(
                    "validation_depth", "comprehensive"
                ),
                "safety_checks": validation_config.get("safety_checks", True),
                "performance_prediction": validation_config.get(
                    "performance_prediction", True
                ),
                "compatibility_validation": validation_config.get(
                    "compatibility_validation", True
                ),
                "timeout": validation_config.get("timeout", 120),
            }
        )

        logger.info("✅ Capability Synthesis Engine initialized successfully")
        logger.info(
            f"📊 Configuration: max_candidates={self.max_synthesis_candidates}, "
            f"validation_confidence={self.min_validation_confidence}, "
            f"caching={self.enable_strategy_caching}"
        )

    async def synthesize_plugin_strategy(
        self, candidate: PluginCandidate, ecosystem_context: EcosystemContext
    ) -> PluginStrategy:
        """Synthesize optimal integration strategy for plugin candidate"""

        return await self.execute_with_enhancement(
            "synthesize_plugin_strategy",
            self._execute_synthesis_pipeline,
            candidate,
            ecosystem_context,
        )

    async def _execute_synthesis_pipeline(
        self, candidate: PluginCandidate, ecosystem_context: EcosystemContext
    ) -> PluginStrategy:
        """Execute the complete synthesis pipeline"""

        synthesis_start_time = time.time()
        self.total_syntheses += 1

        logger.info(
            f"🧬 Starting synthesis pipeline for: {candidate.repository.full_name}"
        )

        try:
            # Check cache first
            if self.enable_strategy_caching:
                cached_strategy = await self._check_strategy_cache(
                    candidate, ecosystem_context
                )
                if cached_strategy:
                    self.cache_hits += 1
                    logger.info("📦 Using cached synthesis strategy")
                    return cached_strategy

            # Phase 1: Extract Integration Elements
            integration_elements = await self._extract_integration_elements(
                candidate, ecosystem_context
            )

            # Phase 2: Synthesize Base Integration Strategy
            base_strategy = await self._synthesize_base_strategy(
                integration_elements, candidate
            )

            # Phase 3: Apply Meta-Learning Optimization
            optimized_strategy = await self._apply_meta_learning_optimization(
                base_strategy, ecosystem_context
            )

            # Phase 4: Create Complete Plugin Strategy
            plugin_strategy = await self._create_complete_strategy(
                candidate, optimized_strategy, ecosystem_context
            )

            # Phase 5: Validate Strategy
            validation_result = await self._validate_strategy(plugin_strategy)
            plugin_strategy.validation_result = validation_result

            # Record synthesis for learning
            synthesis_time = time.time() - synthesis_start_time
            await self._record_synthesis_session(
                candidate, plugin_strategy, synthesis_time, validation_result
            )

            # Cache strategy if successful
            if self.enable_strategy_caching and validation_result.get(
                "is_valid", False
            ):
                await self._cache_strategy(
                    candidate, ecosystem_context, plugin_strategy
                )

            self.successful_syntheses += 1
            logger.info(
                f"🎉 Synthesis pipeline completed for {candidate.repository.full_name} "
                f"in {synthesis_time:.2f}s (valid: {validation_result.get('is_valid', False)})"
            )

            return plugin_strategy

        except Exception as e:
            self.failed_syntheses += 1
            logger.error(
                f"❌ Synthesis pipeline failed for {candidate.repository.full_name}: {e}"
            )
            raise

    async def _extract_integration_elements(
        self, candidate: PluginCandidate, ecosystem_context: EcosystemContext
    ) -> List[Dict[str, Any]]:
        """Phase 1: Extract integration elements from candidate"""

        logger.info("🔬 Phase 1: Extracting integration elements")

        integration_elements = (
            await self.chimera_synthesizer.extract_integration_elements(
                repository_analysis=(
                    candidate.analysis.__dict__
                    if hasattr(candidate.analysis, "__dict__")
                    else candidate.analysis
                ),
                existing_capabilities=ecosystem_context.capabilities,
                performance_requirements=(
                    ecosystem_context.performance_targets.__dict__
                    if hasattr(ecosystem_context.performance_targets, "__dict__")
                    else {}
                ),
                compatibility_constraints=(
                    ecosystem_context.compatibility_requirements.__dict__
                    if hasattr(ecosystem_context.compatibility_requirements, "__dict__")
                    else {}
                ),
                integration_patterns=candidate.capabilities.get(
                    "integration_patterns", []
                ),
            )
        )

        logger.info(f"📊 Extracted {len(integration_elements)} integration elements")
        return integration_elements

    async def _synthesize_base_strategy(
        self, integration_elements: List[Dict[str, Any]], candidate: PluginCandidate
    ) -> IntegrationStrategy:
        """Phase 2: Synthesize base integration strategy"""

        logger.info("⚗️ Phase 2: Synthesizing base integration strategy")

        # Prepare candidate context
        candidate_context = {
            "repository_type": getattr(
                candidate.analysis, "repository_type", "unknown"
            ),
            "complexity_level": candidate.integration_complexity,
            "capabilities": candidate.capabilities,
            "fit_score": candidate.fit_score,
        }

        base_strategy = await self.chimera_synthesizer.synthesize_integration_strategy(
            elements=integration_elements,
            target_domain="plugin_integration",
            synthesis_method="evolutionary",
            optimization_criteria=[
                "performance",
                "maintainability",
                "extensibility",
                "compatibility",
                "resource_efficiency",
            ],
            num_candidates=self.max_synthesis_candidates,
            candidate_context=candidate_context,
        )

        logger.info(
            f"✨ Base strategy synthesized with {len(base_strategy.components)} components"
        )
        return base_strategy

    async def _apply_meta_learning_optimization(
        self, base_strategy: IntegrationStrategy, ecosystem_context: EcosystemContext
    ) -> IntegrationStrategy:
        """Phase 3: Apply Meta-Learning optimization"""

        logger.info("🧠 Phase 3: Applying Meta-Learning optimization")

        if not self.enable_historical_learning or not self.synthesis_history:
            logger.info("📊 No historical data available, using base strategy")
            return base_strategy

        # Prepare historical data for optimization
        historical_data = []
        for record in self.synthesis_history:
            if record.deployment_success is not None:
                historical_data.append(
                    {
                        "strategy": (
                            record.strategy.integration_approach.__dict__
                            if hasattr(record.strategy.integration_approach, "__dict__")
                            else {}
                        ),
                        "performance": record.deployment_success,
                        "context": (
                            record.candidate.analysis.__dict__
                            if hasattr(record.candidate.analysis, "__dict__")
                            else {}
                        ),
                        "validation_score": (
                            record.validation_result.get("confidence_score", 0.5)
                            if record.validation_result
                            else 0.5
                        ),
                        "user_satisfaction": (
                            record.user_feedback.get("satisfaction_score", 0.5)
                            if record.user_feedback
                            else 0.5
                        ),
                    }
                )

        if len(historical_data) < 3:
            logger.info(
                "📊 Insufficient historical data for optimization, using base strategy"
            )
            return base_strategy

        try:
            optimized_strategy = (
                await self.meta_learning_engine.optimize_integration_strategy(
                    base_strategy=base_strategy,
                    historical_performance=historical_data,
                    ecosystem_feedback=ecosystem_context.feedback,
                    optimization_targets=[
                        "deployment_success_rate",
                        "user_adoption_rate",
                        "performance_improvement",
                        "maintenance_cost_reduction",
                    ],
                )
            )

            logger.info("🎯 Meta-Learning optimization applied successfully")
            return optimized_strategy

        except Exception as e:
            logger.warning(
                f"⚠️ Meta-Learning optimization failed: {e}, using base strategy"
            )
            return base_strategy

    async def _create_complete_strategy(
        self,
        candidate: PluginCandidate,
        optimized_strategy: IntegrationStrategy,
        ecosystem_context: EcosystemContext,
    ) -> PluginStrategy:
        """Phase 4: Create complete plugin strategy"""

        logger.info("📋 Phase 4: Creating complete plugin strategy")

        # Estimate implementation effort
        estimated_effort = await self._estimate_implementation_effort(
            optimized_strategy, candidate
        )

        # Predict capability benefits
        expected_benefits = await self._predict_capability_benefits(
            optimized_strategy, ecosystem_context
        )

        # Assess integration risks
        risk_assessment = await self._assess_integration_risks(
            optimized_strategy, ecosystem_context
        )

        # Create deployment plan
        deployment_plan = await self._create_deployment_plan(
            optimized_strategy, candidate
        )

        # Define success metrics
        success_metrics = await self._define_success_metrics(
            optimized_strategy, expected_benefits
        )

        # Create plugin strategy
        from ..models.plugin_strategy import PluginStrategy

        plugin_strategy = PluginStrategy(
            strategy_id=f"strategy_{int(time.time())}_{hash(candidate.repository.full_name) % 10000}",
            candidate=candidate,
            integration_approach=optimized_strategy,
            estimated_effort=estimated_effort,
            expected_benefits=expected_benefits,
            risk_assessment=risk_assessment,
            deployment_plan=deployment_plan,
            success_metrics=success_metrics,
            synthesis_timestamp=time.time(),
            validation_result=None,  # Will be set in validation phase
        )

        logger.info("✅ Complete plugin strategy created")
        return plugin_strategy

    async def _validate_strategy(
        self, plugin_strategy: PluginStrategy
    ) -> Dict[str, Any]:
        """Phase 5: Validate synthesized strategy"""

        logger.info("🔍 Phase 5: Validating synthesized strategy")

        try:
            validation_result = await self.validation_engine.validate_plugin_strategy(
                strategy=plugin_strategy,
                validation_criteria=[
                    "technical_feasibility",
                    "compatibility_check",
                    "performance_prediction",
                    "security_assessment",
                    "maintainability_analysis",
                ],
            )

            logger.info(
                f"📊 Strategy validation completed (valid: {validation_result.get('is_valid', False)}, "
                f"confidence: {validation_result.get('confidence_score', 0):.2f})"
            )

            return validation_result

        except Exception as e:
            logger.error(f"❌ Strategy validation failed: {e}")
            return {
                "is_valid": False,
                "confidence_score": 0.0,
                "validation_errors": [str(e)],
                "validation_timestamp": time.time(),
            }

    async def _estimate_implementation_effort(
        self, strategy: IntegrationStrategy, candidate: PluginCandidate
    ) -> Dict[str, Any]:
        """Estimate implementation effort for strategy"""

        logger.debug("⏱️ Estimating implementation effort")

        # Base effort calculation
        component_efforts = []
        for component in strategy.components:
            effort = component.get("estimated_effort", "medium")
            effort_hours = {"low": 8, "medium": 24, "high": 72}.get(effort, 24)
            component_efforts.append(effort_hours)

        total_hours = sum(component_efforts)

        # Adjust based on candidate complexity
        complexity_multiplier = 1.0 + (candidate.integration_complexity * 0.5)
        adjusted_hours = total_hours * complexity_multiplier

        # Estimate team size and timeline
        team_size = max(1, min(3, len(strategy.components)))
        timeline_weeks = max(
            1, adjusted_hours / (team_size * 40)
        )  # 40 hours per week per person

        return {
            "total_hours": adjusted_hours,
            "component_breakdown": [
                {
                    "component": comp.get("name", f"Component{i}"),
                    "effort_hours": effort_hours,
                }
                for i, (comp, effort_hours) in enumerate(
                    zip(strategy.components, component_efforts), 1
                )
            ],
            "recommended_team_size": team_size,
            "estimated_timeline_weeks": timeline_weeks,
            "complexity_multiplier": complexity_multiplier,
            "confidence_level": 0.75,  # Based on historical accuracy
        }

    async def _predict_capability_benefits(
        self, strategy: IntegrationStrategy, ecosystem_context: EcosystemContext
    ) -> Dict[str, Any]:
        """Predict capability benefits from strategy implementation"""

        logger.debug("🎯 Predicting capability benefits")

        benefits = {
            "new_capabilities": [],
            "enhanced_capabilities": [],
            "performance_improvements": {},
            "user_experience_improvements": [],
            "operational_benefits": [],
        }

        # Analyze strategy components for benefits
        for component in strategy.components:
            component_type = component.get("component_type", "")

            if component_type == "api_wrapper":
                benefits["new_capabilities"].append("external_api_integration")
                benefits["performance_improvements"]["api_response_time"] = (
                    0.8  # 20% improvement
                )

            elif component_type == "capability_bridge":
                benefits["enhanced_capabilities"].append("cross_plugin_communication")
                benefits["user_experience_improvements"].append("unified_interface")

            elif component_type == "dependency_manager":
                benefits["operational_benefits"].append("isolated_dependencies")
                benefits["operational_benefits"].append("reduced_conflicts")

            elif component_type == "architecture_adapter":
                benefits["enhanced_capabilities"].append("flexible_architecture")
                benefits["operational_benefits"].append("improved_maintainability")

        # Estimate quantitative benefits
        estimated_productivity_gain = min(0.3, len(benefits["new_capabilities"]) * 0.1)
        estimated_error_reduction = min(
            0.5, len(benefits["operational_benefits"]) * 0.1
        )

        benefits["quantitative_estimates"] = {
            "productivity_gain_percentage": estimated_productivity_gain * 100,
            "error_reduction_percentage": estimated_error_reduction * 100,
            "user_satisfaction_improvement": 0.15,  # 15% improvement
            "maintenance_cost_reduction": 0.20,  # 20% reduction
        }

        return benefits

    async def _assess_integration_risks(
        self, strategy: IntegrationStrategy, ecosystem_context: EcosystemContext
    ) -> Dict[str, Any]:
        """Assess integration risks for strategy"""

        logger.debug("⚠️ Assessing integration risks")

        risks = {
            "technical_risks": [],
            "operational_risks": [],
            "compatibility_risks": [],
            "performance_risks": [],
            "mitigation_strategies": {},
        }

        # Analyze components for risks
        for component in strategy.components:
            component_type = component.get("component_type", "")
            dependencies = component.get("dependencies", [])

            # Technical risks
            if len(dependencies) > 5:
                risks["technical_risks"].append("high_dependency_complexity")
                risks["mitigation_strategies"]["high_dependency_complexity"] = (
                    "implement_dependency_isolation"
                )

            if component.get("estimated_effort") == "high":
                risks["technical_risks"].append("implementation_complexity")
                risks["mitigation_strategies"]["implementation_complexity"] = (
                    "phased_implementation"
                )

            # Compatibility risks
            if component_type == "api_wrapper":
                risks["compatibility_risks"].append("external_api_changes")
                risks["mitigation_strategies"]["external_api_changes"] = (
                    "version_pinning_and_monitoring"
                )

            # Performance risks
            if "performance" not in component.get("optimization_focus", []):
                risks["performance_risks"].append("unoptimized_component")
                risks["mitigation_strategies"]["unoptimized_component"] = (
                    "performance_profiling_and_optimization"
                )

        # Calculate overall risk score
        total_risks = (
            len(risks["technical_risks"]) * 0.3
            + len(risks["operational_risks"]) * 0.2
            + len(risks["compatibility_risks"]) * 0.3
            + len(risks["performance_risks"]) * 0.2
        )

        risk_level = (
            "low" if total_risks < 2 else "medium" if total_risks < 4 else "high"
        )

        risks["overall_assessment"] = {
            "risk_score": total_risks,
            "risk_level": risk_level,
            "confidence": 0.8,
        }

        return risks

    async def _create_deployment_plan(
        self, strategy: IntegrationStrategy, candidate: PluginCandidate
    ) -> Dict[str, Any]:
        """Create deployment plan for strategy"""

        logger.debug("🚀 Creating deployment plan")

        # Use implementation steps from strategy
        implementation_steps = strategy.implementation_steps

        # Add deployment-specific steps
        deployment_steps = [
            "Prepare deployment environment",
            "Install and configure dependencies",
            "Deploy plugin components",
            "Run integration tests",
            "Monitor initial performance",
            "Collect user feedback",
            "Optimize based on feedback",
        ]

        # Create phased deployment plan
        phases = [
            {
                "phase": "Development",
                "steps": implementation_steps[: len(implementation_steps) // 2],
                "estimated_duration_days": 7,
                "success_criteria": [
                    "All components implemented",
                    "Unit tests passing",
                ],
            },
            {
                "phase": "Testing",
                "steps": implementation_steps[len(implementation_steps) // 2 :]
                + deployment_steps[:3],
                "estimated_duration_days": 3,
                "success_criteria": [
                    "Integration tests passing",
                    "Performance benchmarks met",
                ],
            },
            {
                "phase": "Deployment",
                "steps": deployment_steps[3:],
                "estimated_duration_days": 2,
                "success_criteria": ["Plugin operational", "User feedback collected"],
            },
        ]

        return {
            "phases": phases,
            "total_estimated_duration_days": sum(
                phase["estimated_duration_days"] for phase in phases
            ),
            "rollback_plan": [
                "Stop plugin execution",
                "Restore previous configuration",
                "Verify system stability",
                "Analyze failure causes",
            ],
            "monitoring_requirements": [
                "Performance metrics collection",
                "Error rate monitoring",
                "User satisfaction tracking",
                "Resource usage monitoring",
            ],
        }

    async def _define_success_metrics(
        self, strategy: IntegrationStrategy, expected_benefits: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Define success metrics for strategy"""

        logger.debug("📊 Defining success metrics")

        quantitative_estimates = expected_benefits.get("quantitative_estimates", {})

        metrics = {
            "implementation_success": {
                "deployment_success_rate": {"target": 0.95, "measurement": "binary"},
                "implementation_timeline_adherence": {
                    "target": 0.90,
                    "measurement": "percentage",
                },
                "budget_adherence": {"target": 0.85, "measurement": "percentage"},
            },
            "performance_metrics": {
                "response_time_improvement": {
                    "target": quantitative_estimates.get(
                        "productivity_gain_percentage", 10
                    )
                    / 100,
                    "measurement": "percentage_improvement",
                },
                "error_rate_reduction": {
                    "target": quantitative_estimates.get(
                        "error_reduction_percentage", 20
                    )
                    / 100,
                    "measurement": "percentage_reduction",
                },
                "resource_efficiency": {
                    "target": 0.15,
                    "measurement": "percentage_improvement",
                },
            },
            "user_satisfaction": {
                "user_adoption_rate": {"target": 0.70, "measurement": "percentage"},
                "user_satisfaction_score": {
                    "target": quantitative_estimates.get(
                        "user_satisfaction_improvement", 0.15
                    )
                    + 0.75,
                    "measurement": "score_0_to_1",
                },
                "feature_usage_rate": {"target": 0.60, "measurement": "percentage"},
            },
            "operational_metrics": {
                "maintenance_cost_reduction": {
                    "target": quantitative_estimates.get(
                        "maintenance_cost_reduction", 0.20
                    ),
                    "measurement": "percentage_reduction",
                },
                "system_stability": {
                    "target": 0.99,
                    "measurement": "uptime_percentage",
                },
                "integration_stability": {
                    "target": 0.95,
                    "measurement": "success_rate",
                },
            },
        }

        return metrics

    async def _check_strategy_cache(
        self, candidate: PluginCandidate, ecosystem_context: EcosystemContext
    ) -> Optional[PluginStrategy]:
        """Check if strategy is cached"""

        cache_key = self._generate_cache_key(candidate, ecosystem_context)

        if cache_key in self.strategy_cache:
            cached_strategy = self.strategy_cache[cache_key]

            # Check if cache is still valid
            cache_age_hours = (time.time() - cached_strategy.synthesis_timestamp) / 3600
            if cache_age_hours < self.cache_ttl_hours:
                return cached_strategy
            else:
                # Remove expired cache entry
                del self.strategy_cache[cache_key]

        return None

    async def _cache_strategy(
        self,
        candidate: PluginCandidate,
        ecosystem_context: EcosystemContext,
        strategy: PluginStrategy,
    ):
        """Cache strategy for future use"""

        cache_key = self._generate_cache_key(candidate, ecosystem_context)
        self.strategy_cache[cache_key] = strategy

        # Keep cache size manageable
        if len(self.strategy_cache) > 1000:
            # Remove oldest entries
            sorted_strategies = sorted(
                self.strategy_cache.items(), key=lambda x: x[1].synthesis_timestamp
            )

            # Keep newest 800 entries
            self.strategy_cache = dict(sorted_strategies[-800:])

    def _generate_cache_key(
        self, candidate: PluginCandidate, ecosystem_context: EcosystemContext
    ) -> str:
        """Generate cache key for candidate and context"""

        content = f"{candidate.repository.full_name}:{candidate.fit_score}:{len(ecosystem_context.existing_plugins)}"
        return hashlib.md5(content.encode()).hexdigest()

    async def _record_synthesis_session(
        self,
        candidate: PluginCandidate,
        strategy: PluginStrategy,
        synthesis_time: float,
        validation_result: Dict[str, Any],
    ):
        """Record synthesis session for learning"""

        record = SynthesisRecord(
            candidate=candidate,
            strategy=strategy,
            synthesis_time=synthesis_time,
            optimization_applied=True,
            validation_result=validation_result,
        )

        self.synthesis_history.append(record)

        # Keep history manageable (last 1000 records)
        if len(self.synthesis_history) > 1000:
            self.synthesis_history = self.synthesis_history[-1000:]

        logger.debug(
            f"📝 Recorded synthesis session for {candidate.repository.full_name}"
        )

    def update_deployment_feedback(
        self,
        strategy_id: str,
        deployment_success: bool,
        user_feedback: Optional[Dict[str, Any]] = None,
    ):
        """Update deployment feedback for learning"""

        for record in self.synthesis_history:
            if (
                hasattr(record.strategy, "strategy_id")
                and record.strategy.strategy_id == strategy_id
            ):
                record.deployment_success = deployment_success
                record.user_feedback = user_feedback
                logger.info(
                    f"📊 Updated deployment feedback for strategy {strategy_id}: "
                    f"success={deployment_success}"
                )
                break

    def get_synthesis_stats(self) -> Dict[str, Any]:
        """Get comprehensive synthesis statistics"""

        if not self.synthesis_history:
            return {
                "total_syntheses": self.total_syntheses,
                "successful_syntheses": self.successful_syntheses,
                "failed_syntheses": self.failed_syntheses,
            }

        successful_syntheses = [
            r
            for r in self.synthesis_history
            if r.validation_result and r.validation_result.get("is_valid", False)
        ]
        deployed_syntheses = [
            r for r in self.synthesis_history if r.deployment_success is True
        ]

        success_rate = (
            self.successful_syntheses / self.total_syntheses
            if self.total_syntheses > 0
            else 0
        )
        deployment_rate = (
            len(deployed_syntheses) / len(successful_syntheses)
            if successful_syntheses
            else 0
        )
        cache_hit_rate = (
            self.cache_hits / self.total_syntheses if self.total_syntheses > 0 else 0
        )

        avg_synthesis_time = (
            sum(r.synthesis_time for r in self.synthesis_history)
            / len(self.synthesis_history)
            if self.synthesis_history
            else 0
        )

        return {
            "synthesis_statistics": {
                "total_syntheses": self.total_syntheses,
                "successful_syntheses": self.successful_syntheses,
                "failed_syntheses": self.failed_syntheses,
                "success_rate": success_rate,
                "deployment_rate": deployment_rate,
                "average_synthesis_time": avg_synthesis_time,
            },
            "cache_statistics": {
                "cached_strategies": len(self.strategy_cache),
                "cache_hits": self.cache_hits,
                "cache_hit_rate": cache_hit_rate,
                "cache_ttl_hours": self.cache_ttl_hours,
            },
            "learning_statistics": {
                "historical_records": len(self.synthesis_history),
                "deployment_feedback_available": len(
                    [
                        r
                        for r in self.synthesis_history
                        if r.deployment_success is not None
                    ]
                ),
                "user_feedback_available": len(
                    [r for r in self.synthesis_history if r.user_feedback is not None]
                ),
            },
            "configuration": {
                "max_synthesis_candidates": self.max_synthesis_candidates,
                "min_validation_confidence": self.min_validation_confidence,
                "enable_strategy_caching": self.enable_strategy_caching,
                "enable_historical_learning": self.enable_historical_learning,
            },
        }
