"""Main orchestrator for strategy synthesis and novel approach creation."""

import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
import json

from .element_analyzer import ElementAnalyzer, StrategyElement
from .synthesis_engine import SynthesisEngine, SynthesisMethod
from .validation import SynthesisValidator, ValidationLevel, ValidationResult
from .documentation import StrategyDocumentationGenerator
from ..strategy.strategy import LearningStrategy
from ..strategy.repository import StrategyRepository
from ..core.types import AlgorithmType, Domain
from ..discovery import EmergentBehaviorMonitor


class StrategySynthesizer:
    """Main orchestrator for synthesizing novel learning strategies."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.logger = logging.getLogger("meta_learning.strategy_synthesizer")

        # Initialize components
        self.element_analyzer = ElementAnalyzer(self.config.get("element_analyzer", {}))
        self.synthesis_engine = SynthesisEngine(self.config.get("synthesis_engine", {}))
        self.validator = SynthesisValidator(self.config.get("validator", {}))
        self.documentation_generator = StrategyDocumentationGenerator(
            self.config.get("documentation_generator", {})
        )

        # Strategy repository for storing results
        self.strategy_repository = StrategyRepository()

        # Emergent behavior monitoring
        self.behavior_monitor = EmergentBehaviorMonitor(
            self.config.get("behavior_monitor", {})
        )
        self.enable_capability_monitoring = self.config.get(
            "enable_capability_monitoring", True
        )
        self.last_emergent_behaviors = []

        # Synthesis parameters
        self.auto_validate = self.config.get("auto_validate", True)
        self.validation_level = ValidationLevel(
            self.config.get("validation_level", "comprehensive")
        )
        self.min_validation_confidence = self.config.get(
            "min_validation_confidence", 0.7
        )
        self.auto_store_valid = self.config.get("auto_store_valid", True)
        self.auto_generate_docs = self.config.get("auto_generate_docs", True)

        # Synthesis tracking
        self.synthesis_history: List[Dict[str, Any]] = []
        self.synthesis_stats = {
            "total_synthesis_requests": 0,
            "successful_syntheses": 0,
            "failed_syntheses": 0,
            "validated_strategies": 0,
            "stored_strategies": 0,
            "documented_strategies": 0,
            "average_synthesis_time": 0.0,
        }

        # Initialize with existing strategies if available
        self._initialize_element_library()

    def synthesize_novel_strategies(
        self,
        target_domain: Optional[Domain] = None,
        target_algorithm: Optional[AlgorithmType] = None,
        synthesis_method: SynthesisMethod = SynthesisMethod.HYBRID,
        num_strategies: int = 3,
        require_validation: Optional[bool] = None,
    ) -> List[LearningStrategy]:
        """Synthesize novel learning strategies with comprehensive validation."""

        start_time = datetime.now()
        require_validation = (
            require_validation if require_validation is not None else self.auto_validate
        )

        self.logger.info(
            f"Starting novel strategy synthesis: domain={target_domain}, "
            f"algorithm={target_algorithm}, method={synthesis_method.value}, "
            f"count={num_strategies}"
        )

        try:
            self.synthesis_stats["total_synthesis_requests"] += 1

            # Get current element library
            element_library = self.element_analyzer.get_element_library()

            if len(element_library) < 2:
                self.logger.warning("Insufficient elements in library for synthesis")
                return []

            # Synthesize candidate strategies
            self.logger.info(
                f"Synthesizing strategies from {len(element_library)} elements"
            )
            candidate_strategies = self.synthesis_engine.synthesize_strategies(
                element_library=element_library,
                target_domain=target_domain,
                target_algorithm=target_algorithm,
                synthesis_method=synthesis_method,
                num_strategies=num_strategies,
            )

            if not candidate_strategies:
                self.logger.warning("No candidate strategies generated")
                self.synthesis_stats["failed_syntheses"] += 1
                return []

            self.logger.info(
                f"Generated {len(candidate_strategies)} candidate strategies"
            )

            # Validate strategies if required
            validated_strategies = []
            if require_validation:
                validated_strategies = self._validate_strategies(
                    candidate_strategies, element_library
                )
            else:
                validated_strategies = candidate_strategies

            # Store valid strategies if configured
            if self.auto_store_valid and validated_strategies:
                stored_count = self._store_strategies(validated_strategies)
                self.synthesis_stats["stored_strategies"] += stored_count

            # Monitor for emergent behaviors during synthesis
            if self.enable_capability_monitoring:
                try:
                    monitoring_targets = validated_strategies or candidate_strategies
                    self.last_emergent_behaviors = (
                        self.behavior_monitor.monitor_synthesis_process(
                            {"strategies": monitoring_targets}
                        )
                    )
                except Exception as e:
                    self.logger.warning(f"Behavior monitoring failed: {e}")

            # Record synthesis session
            synthesis_record = self._create_synthesis_record(
                target_domain,
                target_algorithm,
                synthesis_method,
                candidate_strategies,
                validated_strategies,
                start_time,
            )
            if self.last_emergent_behaviors:
                synthesis_record["emergent_behaviors_detected"] = len(
                    self.last_emergent_behaviors
                )
            self.synthesis_history.append(synthesis_record)

            # Update statistics
            if validated_strategies:
                self.synthesis_stats["successful_syntheses"] += 1
            else:
                self.synthesis_stats["failed_syntheses"] += 1

            duration = (datetime.now() - start_time).total_seconds()
            total_requests = self.synthesis_stats["total_synthesis_requests"]
            self.synthesis_stats["average_synthesis_time"] = (
                self.synthesis_stats["average_synthesis_time"] * (total_requests - 1)
                + duration
            ) / total_requests

            self.logger.info(
                f"Synthesis completed: {len(validated_strategies)} valid strategies in {duration:.2f}s"
            )
            return validated_strategies

        except Exception as e:
            self.synthesis_stats["failed_syntheses"] += 1
            self.logger.error(f"Error in strategy synthesis: {e}")
            return []

    def analyze_and_synthesize_from_strategies(
        self,
        source_strategies: List[LearningStrategy],
        target_domain: Optional[Domain] = None,
        synthesis_method: SynthesisMethod = SynthesisMethod.HYBRID,
        num_strategies: int = 3,
    ) -> List[LearningStrategy]:
        """Analyze source strategies and synthesize new ones from their elements."""

        self.logger.info(
            f"Analyzing {len(source_strategies)} source strategies for synthesis"
        )

        try:
            # Analyze source strategies to extract elements
            new_elements = []
            for strategy in source_strategies:
                elements = self.element_analyzer.analyze_strategy(strategy)
                new_elements.extend(elements)
                self.logger.debug(
                    f"Extracted {len(elements)} elements from {strategy.name}"
                )

            self.logger.info(
                f"Extracted {len(new_elements)} total elements from source strategies"
            )

            # Synthesize new strategies using the expanded element library
            return self.synthesize_novel_strategies(
                target_domain=target_domain,
                target_algorithm=None,  # Let synthesis engine decide
                synthesis_method=synthesis_method,
                num_strategies=num_strategies,
            )

        except Exception as e:
            self.logger.error(f"Error in analyze-and-synthesize process: {e}")
            return []

    def trigger_synthesis_from_performance_data(
        self, performance_threshold: float = 0.8, synthesis_trigger_count: int = 5
    ) -> List[LearningStrategy]:
        """Trigger synthesis based on performance data analysis."""

        self.logger.info("Analyzing performance data to trigger synthesis")

        try:
            # Get performance data from repository
            all_strategies = self.strategy_repository.get_all_strategies()

            # Identify high-performing strategies
            high_performers = []
            for strategy in all_strategies:
                avg_performance = strategy.get_average_performance("accuracy")
                if avg_performance and avg_performance >= performance_threshold:
                    high_performers.append(strategy)

            self.logger.info(f"Found {len(high_performers)} high-performing strategies")

            if len(high_performers) >= synthesis_trigger_count:
                # Synthesize new strategies from high performers
                return self.analyze_and_synthesize_from_strategies(
                    source_strategies=high_performers,
                    synthesis_method=SynthesisMethod.EVOLUTIONARY,
                    num_strategies=3,
                )
            else:
                self.logger.info(
                    "Insufficient high-performing strategies for synthesis trigger"
                )
                return []

        except Exception as e:
            self.logger.error(f"Error in performance-triggered synthesis: {e}")
            return []

    def synthesize_for_specific_task(
        self, task_characteristics: Dict[str, Any], num_strategies: int = 3
    ) -> List[LearningStrategy]:
        """Synthesize strategies optimized for specific task characteristics."""

        self.logger.info(
            f"Synthesizing strategies for specific task: {task_characteristics}"
        )

        try:
            # Extract domain and algorithm preferences from task characteristics
            target_domain = None
            target_algorithm = None

            if "domain" in task_characteristics:
                domain_str = task_characteristics["domain"]
                if isinstance(domain_str, str):
                    try:
                        target_domain = Domain(domain_str.lower())
                    except ValueError:
                        self.logger.warning(f"Unknown domain: {domain_str}")

            if "algorithm_preference" in task_characteristics:
                algo_str = task_characteristics["algorithm_preference"]
                if isinstance(algo_str, str):
                    try:
                        target_algorithm = AlgorithmType(algo_str.lower())
                    except ValueError:
                        self.logger.warning(f"Unknown algorithm type: {algo_str}")

            # Determine synthesis method based on task complexity
            complexity = task_characteristics.get("complexity", 0.5)
            if complexity > 0.8:
                synthesis_method = SynthesisMethod.EVOLUTIONARY
            elif complexity > 0.5:
                synthesis_method = SynthesisMethod.HYBRID
            else:
                synthesis_method = SynthesisMethod.COMBINATORIAL

            # Synthesize strategies
            strategies = self.synthesize_novel_strategies(
                target_domain=target_domain,
                target_algorithm=target_algorithm,
                synthesis_method=synthesis_method,
                num_strategies=num_strategies,
            )

            # Add task-specific metadata to strategies
            for strategy in strategies:
                strategy.parameters["task_characteristics"] = task_characteristics
                strategy.tags.append("task_specific")

            return strategies

        except Exception as e:
            self.logger.error(f"Error in task-specific synthesis: {e}")
            return []

    def _validate_strategies(
        self,
        strategies: List[LearningStrategy],
        element_library: Dict[str, StrategyElement],
    ) -> List[LearningStrategy]:
        """Validate synthesized strategies."""

        self.logger.info(f"Validating {len(strategies)} synthesized strategies")

        validated_strategies = []

        for strategy in strategies:
            try:
                # Get elements for this strategy
                strategy_elements = []
                if strategy.synthesis_lineage:
                    strategy_elements = [
                        element_library[element_id]
                        for element_id in strategy.synthesis_lineage
                        if element_id in element_library
                    ]

                # Validate strategy
                validation_report = self.validator.validate_strategy(
                    strategy=strategy,
                    elements=strategy_elements,
                    validation_level=self.validation_level,
                )

                # Generate documentation if auto-generation is enabled
                doc_generated = False
                if self.auto_generate_docs:
                    try:
                        documentation = (
                            self.documentation_generator.generate_documentation(
                                strategy=strategy,
                                elements=strategy_elements,
                                validation_report=validation_report,
                                save_to_file=True,
                            )
                        )
                        strategy.parameters["documentation_generated"] = True
                        strategy.parameters["documentation_path"] = (
                            f"docs/strategies/{strategy.id}"
                        )
                        doc_generated = True

                        self.logger.debug(
                            f"Documentation generated for strategy {strategy.id}"
                        )

                    except Exception as e:
                        self.logger.warning(
                            f"Failed to generate documentation for {strategy.id}: {e}"
                        )
                        strategy.parameters["documentation_generated"] = False

                # Check validation results
                if validation_report.overall_result == ValidationResult.VALID:
                    if (
                        validation_report.overall_confidence
                        >= self.min_validation_confidence
                    ):
                        strategy.validation_status = "validated"
                        strategy.parameters["validation_confidence"] = (
                            validation_report.overall_confidence
                        )
                        strategy.parameters["validation_pass_rate"] = (
                            validation_report.get_pass_rate()
                        )
                        validated_strategies.append(strategy)
                        self.synthesis_stats["validated_strategies"] += 1
                        if doc_generated:
                            self.synthesis_stats["documented_strategies"] += 1

                        self.logger.debug(
                            f"Strategy {strategy.id} validated successfully "
                            f"(confidence: {validation_report.overall_confidence:.2f})"
                        )
                    else:
                        self.logger.debug(
                            f"Strategy {strategy.id} validation confidence too low: "
                            f"{validation_report.overall_confidence:.2f}"
                        )
                        strategy.validation_status = "low_confidence"
                elif validation_report.overall_result == ValidationResult.UNCERTAIN:
                    strategy.validation_status = "uncertain"
                    strategy.parameters["validation_confidence"] = (
                        validation_report.overall_confidence
                    )
                    strategy.parameters["validation_issues"] = (
                        validation_report.recommendations
                    )

                    # Include uncertain strategies if confidence is reasonable
                    if validation_report.overall_confidence >= 0.5:
                        validated_strategies.append(strategy)
                        if doc_generated:
                            self.synthesis_stats["documented_strategies"] += 1
                        self.logger.debug(
                            f"Strategy {strategy.id} included despite uncertainty"
                        )
                else:
                    strategy.validation_status = "failed"
                    strategy.parameters["validation_failures"] = (
                        validation_report.required_modifications
                    )
                    self.logger.debug(f"Strategy {strategy.id} failed validation")

            except Exception as e:
                self.logger.error(f"Error validating strategy {strategy.id}: {e}")
                strategy.validation_status = "error"

        self.logger.info(
            f"Validation completed: {len(validated_strategies)} strategies validated"
        )
        return validated_strategies

    def _store_strategies(self, strategies: List[LearningStrategy]) -> int:
        """Store validated strategies in the repository."""

        stored_count = 0

        for strategy in strategies:
            try:
                # Only store strategies that passed validation
                if strategy.validation_status in ["validated", "uncertain"]:
                    self.strategy_repository.add_strategy(strategy)
                    stored_count += 1
                    self.logger.debug(f"Stored strategy {strategy.id} in repository")

            except Exception as e:
                self.logger.error(f"Error storing strategy {strategy.id}: {e}")

        self.logger.info(f"Stored {stored_count} strategies in repository")
        return stored_count

    def _create_synthesis_record(
        self,
        target_domain: Optional[Domain],
        target_algorithm: Optional[AlgorithmType],
        synthesis_method: SynthesisMethod,
        candidate_strategies: List[LearningStrategy],
        validated_strategies: List[LearningStrategy],
        start_time: datetime,
    ) -> Dict[str, Any]:
        """Create a record of the synthesis session."""

        end_time = datetime.now()

        return {
            "session_id": f"synthesis_{start_time.strftime('%Y%m%d_%H%M%S')}",
            "start_time": start_time.isoformat(),
            "end_time": end_time.isoformat(),
            "duration_seconds": (end_time - start_time).total_seconds(),
            "target_domain": target_domain.value if target_domain else None,
            "target_algorithm": target_algorithm.value if target_algorithm else None,
            "synthesis_method": synthesis_method.value,
            "candidates_generated": len(candidate_strategies),
            "strategies_validated": len(validated_strategies),
            "candidate_ids": [s.id for s in candidate_strategies],
            "validated_ids": [s.id for s in validated_strategies],
            "element_library_size": len(self.element_analyzer.get_element_library()),
            "synthesis_engine_stats": self.synthesis_engine.get_synthesis_stats(),
            "validation_stats": self.validator.get_validation_stats(),
        }

    def _initialize_element_library(self) -> None:
        """Initialize element library from existing strategies."""

        try:
            # Get existing strategies from repository
            existing_strategies = self.strategy_repository.get_all_strategies()

            if existing_strategies:
                self.logger.info(
                    f"Analyzing {len(existing_strategies)} existing strategies for elements"
                )

                total_elements = 0
                for strategy in existing_strategies:
                    elements = self.element_analyzer.analyze_strategy(strategy)
                    total_elements += len(elements)

                self.logger.info(
                    f"Initialized element library with {total_elements} elements"
                )
            else:
                self.logger.info(
                    "No existing strategies found - element library will be built incrementally"
                )

        except Exception as e:
            self.logger.error(f"Error initializing element library: {e}")

    def get_element_library_stats(self) -> Dict[str, Any]:
        """Get statistics about the element library."""

        library = self.element_analyzer.get_element_library()
        analysis_stats = self.element_analyzer.get_analysis_stats()

        # Calculate element type distribution
        type_distribution = {}
        success_rate_by_type = {}

        for element in library.values():
            element_type = element.element_type.value
            type_distribution[element_type] = type_distribution.get(element_type, 0) + 1

            if element.synthesis_count > 0:
                if element_type not in success_rate_by_type:
                    success_rate_by_type[element_type] = []
                success_rate_by_type[element_type].append(element.success_rate)

        # Calculate average success rates by type
        avg_success_by_type = {}
        for element_type, rates in success_rate_by_type.items():
            avg_success_by_type[element_type] = sum(rates) / len(rates)

        return {
            "total_elements": len(library),
            "element_type_distribution": type_distribution,
            "average_success_rate_by_type": avg_success_by_type,
            "analysis_stats": analysis_stats,
        }

    def get_synthesis_history(
        self, limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Get synthesis history."""

        if limit:
            return self.synthesis_history[-limit:]
        return self.synthesis_history.copy()

    def get_synthesis_stats(self) -> Dict[str, Any]:
        """Get comprehensive synthesis statistics."""

        stats = self.synthesis_stats.copy()

        # Add component statistics
        stats["element_library_stats"] = self.get_element_library_stats()
        stats["synthesis_engine_stats"] = self.synthesis_engine.get_synthesis_stats()
        stats["validation_stats"] = self.validator.get_validation_stats()

        # Add derived statistics
        if stats["total_synthesis_requests"] > 0:
            stats["success_rate"] = (
                stats["successful_syntheses"] / stats["total_synthesis_requests"]
            )
            stats["validation_rate"] = (
                stats["validated_strategies"] / stats["total_synthesis_requests"]
            )
        else:
            stats["success_rate"] = 0.0
            stats["validation_rate"] = 0.0

        return stats

    def export_synthesis_report(self, filepath: str) -> None:
        """Export comprehensive synthesis report to file."""

        try:
            report = {
                "report_timestamp": datetime.now().isoformat(),
                "synthesis_stats": self.get_synthesis_stats(),
                "synthesis_history": self.get_synthesis_history(),
                "element_library_stats": self.get_element_library_stats(),
                "configuration": self.config,
            }

            with open(filepath, "w") as f:
                json.dump(report, f, indent=2, default=str)

            self.logger.info(f"Synthesis report exported to {filepath}")

        except Exception as e:
            self.logger.error(f"Error exporting synthesis report: {e}")

    def generate_strategy_documentation(
        self, strategy: LearningStrategy, save_to_file: bool = True
    ) -> Optional[Any]:
        """Generate documentation for a specific strategy."""

        try:
            # Get elements for this strategy
            element_library = self.element_analyzer.get_element_library()
            strategy_elements = []

            if strategy.synthesis_lineage:
                strategy_elements = [
                    element_library[element_id]
                    for element_id in strategy.synthesis_lineage
                    if element_id in element_library
                ]

            # Generate validation report if needed
            validation_report = None
            if strategy.validation_status in ["validated", "uncertain"]:
                validation_report = self.validator.validate_strategy(
                    strategy=strategy,
                    elements=strategy_elements,
                    validation_level=ValidationLevel.BASIC,
                )

            # Generate documentation
            documentation = self.documentation_generator.generate_documentation(
                strategy=strategy,
                elements=strategy_elements,
                validation_report=validation_report,
                save_to_file=save_to_file,
            )

            self.logger.info(f"Documentation generated for strategy {strategy.id}")
            return documentation

        except Exception as e:
            self.logger.error(f"Error generating documentation for {strategy.id}: {e}")
            return None

    def clear_synthesis_history(self) -> None:
        """Clear synthesis history (keep statistics)."""

        self.synthesis_history.clear()
        self.logger.info("Synthesis history cleared")

    def get_documentation_stats(self) -> Dict[str, Any]:
        """Get documentation generation statistics."""

        return self.documentation_generator.get_documentation_stats()

    def reset_synthesis_stats(self) -> None:
        """Reset synthesis statistics."""

        self.synthesis_stats = {
            "total_synthesis_requests": 0,
            "successful_syntheses": 0,
            "failed_syntheses": 0,
            "validated_strategies": 0,
            "stored_strategies": 0,
            "documented_strategies": 0,
            "average_synthesis_time": 0.0,
        }

        self.logger.info("Synthesis statistics reset")
