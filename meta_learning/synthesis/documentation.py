"""Automatic documentation generation for synthesized strategies."""

import logging
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
import json
import hashlib
from pathlib import Path

from .element_analyzer import StrategyElement
from .validation import ValidationReport
from ..strategy.strategy import LearningStrategy
from ..core.types import AlgorithmType, Domain


@dataclass
class StrategyDocumentation:
    """Comprehensive documentation for a synthesized strategy."""

    strategy_id: str
    strategy_name: str
    version: str

    # Core documentation
    description: str
    synthesis_summary: str
    implementation_guide: str
    usage_examples: List[str]

    # Technical details
    algorithm_details: Dict[str, Any]
    parameter_documentation: Dict[str, str]
    computational_requirements: Dict[str, Any]
    mathematical_foundation: Optional[str]

    # Element composition
    element_composition: List[Dict[str, Any]]
    element_interactions: List[Dict[str, Any]]
    synthesis_rationale: str

    # Validation and quality
    validation_summary: Dict[str, Any]
    performance_expectations: Dict[str, Any]
    known_limitations: List[str]

    # Lineage and versioning
    parent_strategies: List[str]
    synthesis_lineage: List[str]
    version_history: List[Dict[str, Any]]

    # Metadata
    created_timestamp: datetime
    last_updated: datetime
    author: str
    tags: List[str]

    def to_markdown(self) -> str:
        """Generate markdown documentation."""
        md_lines = []

        # Header
        md_lines.extend(
            [
                f"# {self.strategy_name}",
                "",
                f"**Version:** {self.version}  ",
                f"**Strategy ID:** `{self.strategy_id}`  ",
                f"**Created:** {self.created_timestamp.strftime('%Y-%m-%d %H:%M:%S')}  ",
                f"**Author:** {self.author}  ",
                f"**Tags:** {', '.join(self.tags)}",
                "",
                "---",
                "",
            ]
        )

        # Description
        md_lines.extend(
            [
                "## Description",
                "",
                self.description,
                "",
                "### Synthesis Summary",
                "",
                self.synthesis_summary,
                "",
            ]
        )

        # Algorithm Details
        md_lines.extend(
            [
                "## Algorithm Details",
                "",
                f"**Type:** {self.algorithm_details.get('type', 'Unknown')}  ",
                f"**Domain Applicability:** {', '.join(self.algorithm_details.get('domains', []))}  ",
                f"**Computational Complexity:** {self.algorithm_details.get('complexity', 'Not specified')}",
                "",
            ]
        )

        # Parameters
        if self.parameter_documentation:
            md_lines.extend(["## Parameters", ""])

            for param, doc in self.parameter_documentation.items():
                md_lines.extend([f"### `{param}`", "", doc, ""])

        # Element Composition
        if self.element_composition:
            md_lines.extend(
                [
                    "## Element Composition",
                    "",
                    "This strategy is synthesized from the following elements:",
                    "",
                ]
            )

            for i, element in enumerate(self.element_composition, 1):
                md_lines.extend(
                    [
                        f"### {i}. {element.get('name', 'Unknown Element')}",
                        "",
                        f"**Type:** {element.get('type', 'Unknown')}  ",
                        f"**Confidence:** {element.get('confidence', 0.0):.2f}  ",
                        f"**Performance Impact:** {element.get('performance_impact', 0.0):+.2f}",
                        "",
                        element.get("description", "No description available"),
                        "",
                    ]
                )

        # Element Interactions
        if self.element_interactions:
            md_lines.extend(
                [
                    "## Element Interactions",
                    "",
                    "The following interactions between elements have been identified:",
                    "",
                ]
            )

            for interaction in self.element_interactions:
                md_lines.extend(
                    [
                        f"- **{interaction.get('element1', 'Unknown')}** ↔ **{interaction.get('element2', 'Unknown')}**: {interaction.get('description', 'No description')}",
                        "",
                    ]
                )

        # Implementation Guide
        md_lines.extend(["## Implementation Guide", "", self.implementation_guide, ""])

        # Usage Examples
        if self.usage_examples:
            md_lines.extend(["## Usage Examples", ""])

            for i, example in enumerate(self.usage_examples, 1):
                md_lines.extend(
                    [f"### Example {i}", "", "```python", example, "```", ""]
                )

        # Performance Expectations
        if self.performance_expectations:
            md_lines.extend(["## Performance Expectations", ""])

            for metric, expectation in self.performance_expectations.items():
                md_lines.append(f"- **{metric}**: {expectation}")

            md_lines.append("")

        # Validation Summary
        if self.validation_summary:
            md_lines.extend(
                [
                    "## Validation Summary",
                    "",
                    f"**Overall Result:** {self.validation_summary.get('result', 'Unknown')}  ",
                    f"**Confidence:** {self.validation_summary.get('confidence', 0.0):.2f}  ",
                    f"**Pass Rate:** {self.validation_summary.get('pass_rate', 0.0):.1%}",
                    "",
                ]
            )

            if self.validation_summary.get("recommendations"):
                md_lines.extend(["### Recommendations", ""])
                for rec in self.validation_summary["recommendations"]:
                    md_lines.append(f"- {rec}")
                md_lines.append("")

        # Known Limitations
        if self.known_limitations:
            md_lines.extend(["## Known Limitations", ""])

            for limitation in self.known_limitations:
                md_lines.append(f"- {limitation}")

            md_lines.append("")

        # Computational Requirements
        if self.computational_requirements:
            md_lines.extend(["## Computational Requirements", ""])

            for req, value in self.computational_requirements.items():
                md_lines.append(f"- **{req}**: {value}")

            md_lines.append("")

        # Mathematical Foundation
        if self.mathematical_foundation:
            md_lines.extend(
                [
                    "## Mathematical Foundation",
                    "",
                    "```",
                    self.mathematical_foundation,
                    "```",
                    "",
                ]
            )

        # Lineage
        if self.parent_strategies or self.synthesis_lineage:
            md_lines.extend(["## Lineage", ""])

            if self.parent_strategies:
                md_lines.extend(["### Parent Strategies", ""])
                for parent in self.parent_strategies:
                    md_lines.append(f"- `{parent}`")
                md_lines.append("")

            if self.synthesis_lineage:
                md_lines.extend(["### Element Lineage", ""])
                for element_id in self.synthesis_lineage:
                    md_lines.append(f"- `{element_id}`")
                md_lines.append("")

        # Version History
        if self.version_history:
            md_lines.extend(["## Version History", ""])

            for version_info in self.version_history:
                md_lines.extend(
                    [
                        f"### Version {version_info.get('version', 'Unknown')}",
                        "",
                        f"**Date:** {version_info.get('date', 'Unknown')}  ",
                        f"**Changes:** {version_info.get('changes', 'No changes documented')}",
                        "",
                    ]
                )

        # Footer
        md_lines.extend(
            [
                "---",
                "",
                f"*Documentation generated automatically on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*",
            ]
        )

        return "\n".join(md_lines)

    def to_dict(self) -> Dict[str, Any]:
        """Convert documentation to dictionary format."""
        return {
            "strategy_id": self.strategy_id,
            "strategy_name": self.strategy_name,
            "version": self.version,
            "description": self.description,
            "synthesis_summary": self.synthesis_summary,
            "implementation_guide": self.implementation_guide,
            "usage_examples": self.usage_examples,
            "algorithm_details": self.algorithm_details,
            "parameter_documentation": self.parameter_documentation,
            "computational_requirements": self.computational_requirements,
            "mathematical_foundation": self.mathematical_foundation,
            "element_composition": self.element_composition,
            "element_interactions": self.element_interactions,
            "synthesis_rationale": self.synthesis_rationale,
            "validation_summary": self.validation_summary,
            "performance_expectations": self.performance_expectations,
            "known_limitations": self.known_limitations,
            "parent_strategies": self.parent_strategies,
            "synthesis_lineage": self.synthesis_lineage,
            "version_history": self.version_history,
            "created_timestamp": self.created_timestamp.isoformat(),
            "last_updated": self.last_updated.isoformat(),
            "author": self.author,
            "tags": self.tags,
        }


class StrategyDocumentationGenerator:
    """Generates comprehensive documentation for synthesized strategies."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.logger = logging.getLogger("meta_learning.documentation_generator")

        # Documentation parameters
        self.output_directory = Path(
            self.config.get("output_directory", "docs/strategies")
        )
        self.include_code_examples = self.config.get("include_code_examples", True)
        self.include_mathematical_details = self.config.get(
            "include_mathematical_details", True
        )
        self.include_validation_details = self.config.get(
            "include_validation_details", True
        )

        # Ensure output directory exists
        self.output_directory.mkdir(parents=True, exist_ok=True)

        # Documentation templates
        self._initialize_templates()

        # Documentation statistics
        self.doc_stats = {
            "total_documented": 0,
            "successful_generations": 0,
            "failed_generations": 0,
            "average_generation_time": 0.0,
        }

    def generate_documentation(
        self,
        strategy: LearningStrategy,
        elements: List[StrategyElement],
        validation_report: Optional[ValidationReport] = None,
        save_to_file: bool = True,
    ) -> StrategyDocumentation:
        """Generate comprehensive documentation for a synthesized strategy."""

        start_time = datetime.now()

        self.logger.info(f"Generating documentation for strategy {strategy.id}")

        try:
            # Create documentation object
            documentation = StrategyDocumentation(
                strategy_id=strategy.id,
                strategy_name=strategy.name,
                version=strategy.version,
                description=self._generate_description(strategy, elements),
                synthesis_summary=self._generate_synthesis_summary(strategy, elements),
                implementation_guide=self._generate_implementation_guide(
                    strategy, elements
                ),
                usage_examples=self._generate_usage_examples(strategy, elements),
                algorithm_details=self._extract_algorithm_details(strategy, elements),
                parameter_documentation=self._document_parameters(strategy, elements),
                computational_requirements=self._extract_computational_requirements(
                    strategy, elements
                ),
                mathematical_foundation=self._extract_mathematical_foundation(
                    strategy, elements
                ),
                element_composition=self._document_element_composition(elements),
                element_interactions=self._analyze_element_interactions(elements),
                synthesis_rationale=self._generate_synthesis_rationale(
                    strategy, elements
                ),
                validation_summary=self._summarize_validation(validation_report),
                performance_expectations=self._estimate_performance_expectations(
                    strategy, elements
                ),
                known_limitations=self._identify_limitations(
                    strategy, elements, validation_report
                ),
                parent_strategies=self._extract_parent_strategies(strategy),
                synthesis_lineage=strategy.synthesis_lineage or [],
                version_history=self._create_version_history(strategy),
                created_timestamp=strategy.created_timestamp,
                last_updated=strategy.last_modified,
                author=strategy.author,
                tags=strategy.tags.copy(),
            )

            # Save to file if requested
            if save_to_file:
                self._save_documentation(documentation)

            # Update statistics
            self.doc_stats["total_documented"] += 1
            self.doc_stats["successful_generations"] += 1

            duration = (datetime.now() - start_time).total_seconds()
            total_docs = self.doc_stats["total_documented"]
            self.doc_stats["average_generation_time"] = (
                self.doc_stats["average_generation_time"] * (total_docs - 1) + duration
            ) / total_docs

            self.logger.info(
                f"Documentation generated successfully for {strategy.id} in {duration:.2f}s"
            )
            return documentation

        except Exception as e:
            self.doc_stats["failed_generations"] += 1
            self.logger.error(f"Error generating documentation for {strategy.id}: {e}")
            raise

    def _generate_description(
        self, strategy: LearningStrategy, elements: List[StrategyElement]
    ) -> str:
        """Generate a comprehensive description of the strategy."""

        description_parts = [
            f"{strategy.description}",
            "",
            f"This is a {strategy.algorithm_type.value} learning strategy that combines "
            f"{len(elements)} distinct elements to create a novel approach to learning.",
        ]

        # Add domain information
        if strategy.domain_applicability:
            domains = [d.value for d in strategy.domain_applicability]
            description_parts.append(
                f"The strategy is designed for {', '.join(domains)} domains."
            )

        # Add synthesis information
        if strategy.synthesis_lineage:
            description_parts.extend(
                [
                    "",
                    f"This strategy was synthesized using {len(strategy.synthesis_lineage)} "
                    f"elements extracted from existing learning approaches, combining their "
                    f"strengths to create a potentially superior learning method.",
                ]
            )

        return "\n".join(description_parts)

    def _generate_synthesis_summary(
        self, strategy: LearningStrategy, elements: List[StrategyElement]
    ) -> str:
        """Generate a summary of the synthesis process."""

        if not elements:
            return "No synthesis information available."

        # Analyze element types
        element_types = {}
        for element in elements:
            element_type = element.element_type.value
            element_types[element_type] = element_types.get(element_type, 0) + 1

        summary_parts = [
            f"This strategy was synthesized by combining {len(elements)} elements:",
        ]

        for element_type, count in element_types.items():
            summary_parts.append(
                f"- {count} {element_type.replace('_', ' ').title()} element(s)"
            )

        # Add synthesis method if available
        if "synthesis_method" in strategy.parameters:
            method = strategy.parameters["synthesis_method"]
            summary_parts.extend(
                [
                    "",
                    f"The synthesis was performed using the {method} method, which "
                    f"{'combines elements systematically' if method == 'combinatorial' else 'evolves element combinations' if method == 'evolutionary' else 'uses predefined templates' if method == 'template_based' else 'uses multiple synthesis approaches'}.",
                ]
            )

        # Add fitness information if available
        if "fitness_score" in strategy.parameters:
            fitness = strategy.parameters["fitness_score"]
            summary_parts.append(
                f"The resulting strategy achieved a synthesis fitness score of {fitness:.3f}."
            )

        return "\n".join(summary_parts)

    def _generate_implementation_guide(
        self, strategy: LearningStrategy, elements: List[StrategyElement]
    ) -> str:
        """Generate an implementation guide for the strategy."""

        guide_parts = [
            "## Implementation Steps",
            "",
            "To implement this synthesized strategy, follow these steps:",
            "",
        ]

        # Step 1: Setup
        guide_parts.extend(
            [
                "### 1. Environment Setup",
                "",
                "Ensure you have the following dependencies installed:",
                "- Python 3.8+",
                "- NumPy",
                "- Scikit-learn",
                "- Any domain-specific libraries based on your application",
                "",
            ]
        )

        # Step 2: Parameter Configuration
        guide_parts.extend(
            [
                "### 2. Parameter Configuration",
                "",
                "Configure the following parameters based on your specific use case:",
                "",
            ]
        )

        for param_name, param_value in strategy.parameters.items():
            if not param_name.startswith("synthesis_") and not param_name.startswith(
                "validation_"
            ):
                guide_parts.append(
                    f"- `{param_name}`: {param_value} (adjust based on your data)"
                )

        guide_parts.append("")

        # Step 3: Element Implementation
        if elements:
            guide_parts.extend(
                [
                    "### 3. Element Implementation",
                    "",
                    "Implement the following elements in order:",
                    "",
                ]
            )

            for i, element in enumerate(elements, 1):
                guide_parts.extend(
                    [
                        f"#### {i}. {element.name}",
                        "",
                        element.description,
                        "",
                        f"**Type**: {element.element_type.value}",
                        f"**Parameters**: {element.parameters}",
                        "",
                    ]
                )

        # Step 4: Integration
        guide_parts.extend(
            [
                "### 4. Integration and Testing",
                "",
                "1. Integrate all elements according to their compatibility requirements",
                "2. Test the implementation with a small dataset",
                "3. Monitor performance and adjust parameters as needed",
                "4. Scale to your full dataset",
                "",
            ]
        )

        return "\n".join(guide_parts)

    def _generate_usage_examples(
        self, strategy: LearningStrategy, elements: List[StrategyElement]
    ) -> List[str]:
        """Generate usage examples for the strategy."""

        if not self.include_code_examples:
            return []

        examples = []

        # Basic usage example
        basic_example = f"""
# Basic usage of {strategy.name}
from meta_learning.strategies import {strategy.id}

# Initialize the strategy
strategy = {strategy.id}(
"""

        # Add parameters
        for param_name, param_value in strategy.parameters.items():
            if not param_name.startswith("synthesis_") and not param_name.startswith(
                "validation_"
            ):
                if isinstance(param_value, str):
                    basic_example += f'    {param_name}="{param_value}",\n'
                else:
                    basic_example += f"    {param_name}={param_value},\n"

        basic_example += """)

# Fit the strategy to your data
strategy.fit(X_train, y_train)

# Make predictions
predictions = strategy.predict(X_test)

# Evaluate performance
accuracy = strategy.score(X_test, y_test)
print(f"Accuracy: {accuracy:.3f}")
"""

        examples.append(basic_example.strip())

        # Advanced usage example if applicable
        if len(elements) > 3:
            advanced_example = f"""
# Advanced usage with custom configuration
from meta_learning.strategies import {strategy.id}
from meta_learning.utils import PerformanceMonitor

# Initialize with monitoring
monitor = PerformanceMonitor()
strategy = {strategy.id}(
    performance_monitor=monitor,
    # Custom parameters based on your needs
"""

            # Add a few key parameters
            key_params = list(strategy.parameters.items())[:3]
            for param_name, param_value in key_params:
                if not param_name.startswith("synthesis_"):
                    if isinstance(param_value, str):
                        advanced_example += f'    {param_name}="{param_value}",\n'
                    else:
                        advanced_example += f"    {param_name}={param_value},\n"

            advanced_example += """)

# Fit with validation monitoring
strategy.fit(X_train, y_train, validation_data=(X_val, y_val))

# Get detailed performance metrics
metrics = monitor.get_metrics()
print(f"Training metrics: {metrics}")
"""

            examples.append(advanced_example.strip())

        return examples

    def _extract_algorithm_details(
        self, strategy: LearningStrategy, elements: List[StrategyElement]
    ) -> Dict[str, Any]:
        """Extract algorithm details for documentation."""

        details = {
            "type": strategy.algorithm_type.value,
            "domains": [d.value for d in strategy.domain_applicability],
            "complexity": "Variable (depends on element combination)",
            "element_count": len(elements),
            "synthesis_method": strategy.parameters.get("synthesis_method", "Unknown"),
        }

        # Estimate complexity based on elements
        if elements:
            complexity_indicators = []
            for element in elements:
                if element.computational_complexity:
                    complexity_indicators.append(element.computational_complexity)

            if complexity_indicators:
                details["complexity"] = (
                    f"Estimated: {', '.join(set(complexity_indicators))}"
                )

        return details

    def _document_parameters(
        self, strategy: LearningStrategy, elements: List[StrategyElement]
    ) -> Dict[str, str]:
        """Generate documentation for strategy parameters."""

        param_docs = {}

        for param_name, param_value in strategy.parameters.items():
            if param_name.startswith("synthesis_") or param_name.startswith(
                "validation_"
            ):
                continue

            # Generate documentation based on parameter name and value
            doc = self._generate_parameter_documentation(
                param_name, param_value, elements
            )
            param_docs[param_name] = doc

        return param_docs

    def _generate_parameter_documentation(
        self, param_name: str, param_value: Any, elements: List[StrategyElement]
    ) -> str:
        """Generate documentation for a specific parameter."""

        # Common parameter documentation
        param_docs = {
            "learning_rate": f"Controls the step size during optimization. Current value: {param_value}. "
            f"Typical range: 0.001 to 0.1. Lower values provide more stable but slower learning.",
            "max_iterations": f"Maximum number of training iterations. Current value: {param_value}. "
            f"Increase for more complex problems, decrease for faster training.",
            "regularization": f"Regularization strength to prevent overfitting. Current value: {param_value}. "
            f"Higher values increase regularization. Set to 0 to disable.",
            "batch_size": f"Number of samples processed in each training batch. Current value: {param_value}. "
            f"Larger batches provide more stable gradients but require more memory.",
            "dropout": f"Dropout probability for regularization. Current value: {param_value}. "
            f"Probability that each neuron will be temporarily removed during training.",
        }

        # Check for exact matches
        if param_name in param_docs:
            return param_docs[param_name]

        # Check for partial matches
        for key, doc in param_docs.items():
            if key in param_name.lower():
                return doc.replace(
                    f"Current value: {param_value}", f"Current value: {param_value}"
                )

        # Generate generic documentation
        param_type = type(param_value).__name__
        return (
            f"Parameter of type {param_type} with value {param_value}. "
            f"Adjust based on your specific use case and data characteristics."
        )

    def _extract_computational_requirements(
        self, strategy: LearningStrategy, elements: List[StrategyElement]
    ) -> Dict[str, Any]:
        """Extract computational requirements."""

        requirements = {
            "memory_overhead": "Variable",
            "cpu_intensity": "Medium",
            "gpu_required": False,
            "parallel_capable": True,
        }

        if elements:
            # Calculate total overhead
            total_memory_overhead = sum(e.memory_overhead or 1.0 for e in elements)
            total_cpu_overhead = sum(e.computational_overhead or 1.0 for e in elements)

            requirements["memory_overhead"] = f"{total_memory_overhead:.1f}x baseline"

            if total_cpu_overhead > 5:
                requirements["cpu_intensity"] = "High"
            elif total_cpu_overhead > 2:
                requirements["cpu_intensity"] = "Medium"
            else:
                requirements["cpu_intensity"] = "Low"

            # Check for GPU requirements
            gpu_elements = [e for e in elements if "gpu" in str(e.parameters).lower()]
            requirements["gpu_required"] = len(gpu_elements) > 0

        return requirements

    def _extract_mathematical_foundation(
        self, strategy: LearningStrategy, elements: List[StrategyElement]
    ) -> Optional[str]:
        """Extract mathematical foundation if available."""

        if not self.include_mathematical_details:
            return None

        math_foundations = []

        # Check strategy mathematical foundation
        if (
            hasattr(strategy, "mathematical_foundation")
            and strategy.mathematical_foundation
        ):
            math_foundations.append(strategy.mathematical_foundation)

        # Check element mathematical formulations
        for element in elements:
            if element.mathematical_formulation:
                math_foundations.append(
                    f"{element.name}: {element.mathematical_formulation}"
                )

        if math_foundations:
            return "\n\n".join(math_foundations)

        return None

    def _document_element_composition(
        self, elements: List[StrategyElement]
    ) -> List[Dict[str, Any]]:
        """Document the composition of elements."""

        composition = []

        for element in elements:
            element_doc = {
                "name": element.name,
                "type": element.element_type.value,
                "description": element.description,
                "confidence": element.extraction_confidence,
                "performance_impact": element.typical_performance_impact or 0.0,
                "parameters": element.parameters,
                "source": element.source_strategy_id,
            }
            composition.append(element_doc)

        return composition

    def _analyze_element_interactions(
        self, elements: List[StrategyElement]
    ) -> List[Dict[str, Any]]:
        """Analyze interactions between elements."""

        interactions = []

        for i, elem1 in enumerate(elements):
            for elem2 in elements[i + 1 :]:
                # Check for known interactions
                interaction = self._identify_element_interaction(elem1, elem2)
                if interaction:
                    interactions.append(interaction)

        return interactions

    def _identify_element_interaction(
        self, elem1: StrategyElement, elem2: StrategyElement
    ) -> Optional[Dict[str, Any]]:
        """Identify interaction between two elements."""

        # Define known beneficial interactions
        beneficial_interactions = {
            (
                "optimization_method",
                "learning_rate_schedule",
            ): "Optimization method benefits from adaptive learning rate scheduling",
            (
                "regularization",
                "loss_function",
            ): "Regularization works synergistically with loss function to prevent overfitting",
            (
                "architecture_pattern",
                "initialization_strategy",
            ): "Architecture design is enhanced by proper initialization",
            (
                "ensemble_method",
                "convergence_criterion",
            ): "Ensemble methods benefit from well-defined convergence criteria",
        }

        # Check for interactions
        type1, type2 = elem1.element_type.value, elem2.element_type.value

        # Check both orders
        for (t1, t2), description in beneficial_interactions.items():
            if (type1 == t1 and type2 == t2) or (type1 == t2 and type2 == t1):
                return {
                    "element1": elem1.name,
                    "element2": elem2.name,
                    "type": "beneficial",
                    "description": description,
                }

        # Check for potential conflicts
        if (
            elem1.element_id in elem2.incompatible_elements
            or elem2.element_id in elem1.incompatible_elements
        ):
            return {
                "element1": elem1.name,
                "element2": elem2.name,
                "type": "conflict",
                "description": "These elements have been marked as incompatible",
            }

        return None

    def _generate_synthesis_rationale(
        self, strategy: LearningStrategy, elements: List[StrategyElement]
    ) -> str:
        """Generate rationale for why elements were combined."""

        if not elements:
            return "No synthesis rationale available."

        rationale_parts = [
            "The synthesis of this strategy was guided by the following principles:"
        ]

        # Analyze element diversity
        element_types = set(e.element_type for e in elements)
        if len(element_types) > 1:
            rationale_parts.append(
                f"- **Diversity**: Combines {len(element_types)} different types of elements "
                f"to create a comprehensive learning approach"
            )

        # Analyze performance potential
        positive_impact_elements = [
            e for e in elements if (e.typical_performance_impact or 0) > 0
        ]
        if positive_impact_elements:
            rationale_parts.append(
                f"- **Performance**: {len(positive_impact_elements)} elements with positive "
                f"performance impact were selected to maximize learning effectiveness"
            )

        # Analyze domain alignment
        if strategy.domain_applicability:
            rationale_parts.append(
                f"- **Domain Alignment**: Elements were chosen for compatibility with "
                f"{', '.join(d.value for d in strategy.domain_applicability)} domains"
            )

        # Analyze computational efficiency
        efficient_elements = [
            e for e in elements if (e.computational_overhead or 1.0) <= 2.0
        ]
        if len(efficient_elements) == len(elements):
            rationale_parts.append(
                "- **Efficiency**: All selected elements have reasonable computational overhead"
            )

        return "\n".join(rationale_parts)

    def _summarize_validation(
        self, validation_report: Optional[ValidationReport]
    ) -> Dict[str, Any]:
        """Summarize validation results."""

        if not validation_report or not self.include_validation_details:
            return {}

        return {
            "result": validation_report.overall_result.value,
            "confidence": validation_report.overall_confidence,
            "pass_rate": validation_report.get_pass_rate(),
            "total_checks": validation_report.total_checks,
            "passed_checks": validation_report.passed_checks,
            "failed_checks": validation_report.failed_checks,
            "recommendations": validation_report.recommendations[:5],  # Limit to top 5
            "critical_failures": validation_report.has_critical_failures(),
        }

    def _estimate_performance_expectations(
        self, strategy: LearningStrategy, elements: List[StrategyElement]
    ) -> Dict[str, Any]:
        """Estimate performance expectations."""

        expectations = {}

        if elements:
            # Calculate expected performance based on element impacts
            performance_impacts = [
                e.typical_performance_impact or 0.0 for e in elements
            ]
            avg_impact = sum(performance_impacts) / len(performance_impacts)

            base_performance = 0.7  # Baseline expectation
            expected_performance = base_performance + avg_impact

            expectations["accuracy"] = f"{expected_performance:.1%} (estimated)"
            expectations["convergence_speed"] = (
                "Medium to Fast (depends on data complexity)"
            )
            expectations["stability"] = "Good (validated synthesis)"

            # Add domain-specific expectations
            if Domain.CLASSIFICATION in strategy.domain_applicability:
                expectations["precision"] = (
                    f"{expected_performance * 0.95:.1%} (estimated)"
                )
                expectations["recall"] = (
                    f"{expected_performance * 0.98:.1%} (estimated)"
                )
            elif Domain.REGRESSION in strategy.domain_applicability:
                expectations["mse"] = "Low to Medium (depends on data noise)"
                expectations["r2_score"] = f"{expected_performance:.1%} (estimated)"

        return expectations

    def _identify_limitations(
        self,
        strategy: LearningStrategy,
        elements: List[StrategyElement],
        validation_report: Optional[ValidationReport],
    ) -> List[str]:
        """Identify known limitations of the strategy."""

        limitations = []

        # Limitations from validation
        if validation_report and validation_report.recommendations:
            for rec in validation_report.recommendations[:3]:  # Top 3 recommendations
                if "limitation" in rec.lower() or "consider" in rec.lower():
                    limitations.append(rec)

        # Computational limitations
        if elements:
            total_overhead = sum(e.computational_overhead or 1.0 for e in elements)
            if total_overhead > 5:
                limitations.append(
                    f"High computational overhead ({total_overhead:.1f}x) may limit scalability"
                )

            memory_overhead = sum(e.memory_overhead or 1.0 for e in elements)
            if memory_overhead > 3:
                limitations.append(
                    f"Increased memory requirements ({memory_overhead:.1f}x baseline)"
                )

        # Domain limitations
        if (
            len(strategy.domain_applicability) == 1
            and Domain.GENERAL not in strategy.domain_applicability
        ):
            domain = strategy.domain_applicability[0]
            limitations.append(
                f"Specifically designed for {domain.value} - may not generalize to other domains"
            )

        # Synthesis limitations
        if strategy.synthesis_lineage and len(strategy.synthesis_lineage) > 6:
            limitations.append(
                "Complex element combination may be difficult to interpret and debug"
            )

        # Add generic limitations if none found
        if not limitations:
            limitations.extend(
                [
                    "Performance may vary significantly based on data characteristics",
                    "Requires careful hyperparameter tuning for optimal results",
                    "Limited validation on diverse datasets - thorough testing recommended",
                ]
            )

        return limitations

    def _extract_parent_strategies(self, strategy: LearningStrategy) -> List[str]:
        """Extract parent strategy information."""

        # This would typically come from synthesis lineage or metadata
        # For now, return empty list as parent strategies are not directly tracked
        return []

    def _create_version_history(
        self, strategy: LearningStrategy
    ) -> List[Dict[str, Any]]:
        """Create version history for the strategy."""

        return [
            {
                "version": strategy.version,
                "date": strategy.created_timestamp.strftime("%Y-%m-%d"),
                "changes": "Initial synthesis and validation",
            }
        ]

    def _save_documentation(self, documentation: StrategyDocumentation) -> None:
        """Save documentation to files."""

        # Create strategy-specific directory
        strategy_dir = self.output_directory / documentation.strategy_id
        strategy_dir.mkdir(exist_ok=True)

        # Save markdown documentation
        md_path = (
            strategy_dir / f"{documentation.strategy_id}_v{documentation.version}.md"
        )
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(documentation.to_markdown())

        # Save JSON documentation
        json_path = (
            strategy_dir / f"{documentation.strategy_id}_v{documentation.version}.json"
        )
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(documentation.to_dict(), f, indent=2, default=str)

        self.logger.info(f"Documentation saved to {strategy_dir}")

    def _initialize_templates(self) -> None:
        """Initialize documentation templates."""

        # This could be expanded to include customizable templates
        self.templates = {
            "description": "A synthesized learning strategy that combines multiple elements.",
            "implementation_guide": "Follow the implementation steps to deploy this strategy.",
            "usage_example": "# Example usage\nstrategy = Strategy()\nstrategy.fit(X, y)",
        }

    def get_documentation_stats(self) -> Dict[str, Any]:
        """Get documentation generation statistics."""

        return self.doc_stats.copy()

    def clear_documentation_stats(self) -> None:
        """Clear documentation statistics."""

        self.doc_stats = {
            "total_documented": 0,
            "successful_generations": 0,
            "failed_generations": 0,
            "average_generation_time": 0.0,
        }
