"""Strategy element analysis and extraction for synthesis."""

import logging
import numpy as np
from typing import Dict, List, Any, Optional, Set, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import json
import hashlib

from ..strategy import LearningStrategy
from ..core.types import AlgorithmType, Domain


class ElementType(Enum):
    """Types of strategy elements that can be extracted and combined."""

    OPTIMIZATION_METHOD = "optimization_method"
    LOSS_FUNCTION = "loss_function"
    REGULARIZATION = "regularization"
    ACTIVATION_FUNCTION = "activation_function"
    ARCHITECTURE_PATTERN = "architecture_pattern"
    LEARNING_RATE_SCHEDULE = "learning_rate_schedule"
    DATA_PREPROCESSING = "data_preprocessing"
    ENSEMBLE_METHOD = "ensemble_method"
    CONVERGENCE_CRITERION = "convergence_criterion"
    INITIALIZATION_STRATEGY = "initialization_strategy"
    HYPERPARAMETER_ADAPTATION = "hyperparameter_adaptation"
    TRANSFER_MECHANISM = "transfer_mechanism"


@dataclass
class StrategyElement:
    """Represents a decomposed element of a learning strategy."""

    element_id: str
    element_type: ElementType
    name: str
    description: str

    # Core properties
    parameters: Dict[str, Any]
    mathematical_formulation: Optional[str] = None
    computational_complexity: Optional[str] = None

    # Compatibility and constraints
    compatible_domains: List[Domain] = field(default_factory=list)
    compatible_algorithms: List[AlgorithmType] = field(default_factory=list)
    incompatible_elements: List[str] = field(default_factory=list)  # Element IDs
    required_elements: List[str] = field(default_factory=list)  # Element IDs

    # Performance characteristics
    typical_performance_impact: Optional[float] = None  # -1 to 1 scale
    computational_overhead: Optional[float] = None  # Relative overhead
    memory_overhead: Optional[float] = None  # Relative overhead

    # Synthesis metadata
    source_strategy_id: Optional[str] = None
    extraction_confidence: float = 1.0  # 0-1 confidence in extraction
    synthesis_count: int = 0  # How many times used in synthesis
    success_rate: float = 0.0  # Success rate when used in synthesis

    # Temporal tracking
    created_timestamp: datetime = field(default_factory=datetime.now)
    last_used_timestamp: Optional[datetime] = None

    def __post_init__(self):
        """Generate element ID if not provided."""
        if not self.element_id:
            # Generate deterministic ID based on content
            content = f"{self.element_type.value}_{self.name}_{str(self.parameters)}"
            self.element_id = hashlib.md5(content.encode()).hexdigest()[:12]

    def to_dict(self) -> Dict[str, Any]:
        """Convert element to dictionary format."""
        return {
            "element_id": self.element_id,
            "element_type": self.element_type.value,
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
            "mathematical_formulation": self.mathematical_formulation,
            "computational_complexity": self.computational_complexity,
            "compatible_domains": [d.value for d in self.compatible_domains],
            "compatible_algorithms": [a.value for a in self.compatible_algorithms],
            "incompatible_elements": self.incompatible_elements,
            "required_elements": self.required_elements,
            "typical_performance_impact": self.typical_performance_impact,
            "computational_overhead": self.computational_overhead,
            "memory_overhead": self.memory_overhead,
            "source_strategy_id": self.source_strategy_id,
            "extraction_confidence": self.extraction_confidence,
            "synthesis_count": self.synthesis_count,
            "success_rate": self.success_rate,
            "created_timestamp": self.created_timestamp.isoformat(),
            "last_used_timestamp": (
                self.last_used_timestamp.isoformat()
                if self.last_used_timestamp
                else None
            ),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StrategyElement":
        """Create element from dictionary format."""
        element_type = ElementType(data["element_type"])
        compatible_domains = [Domain(d) for d in data.get("compatible_domains", [])]
        compatible_algorithms = [
            AlgorithmType(a) for a in data.get("compatible_algorithms", [])
        ]
        created_timestamp = datetime.fromisoformat(data["created_timestamp"])
        last_used_timestamp = None
        if data.get("last_used_timestamp"):
            last_used_timestamp = datetime.fromisoformat(data["last_used_timestamp"])

        return cls(
            element_id=data["element_id"],
            element_type=element_type,
            name=data["name"],
            description=data["description"],
            parameters=data["parameters"],
            mathematical_formulation=data.get("mathematical_formulation"),
            computational_complexity=data.get("computational_complexity"),
            compatible_domains=compatible_domains,
            compatible_algorithms=compatible_algorithms,
            incompatible_elements=data.get("incompatible_elements", []),
            required_elements=data.get("required_elements", []),
            typical_performance_impact=data.get("typical_performance_impact"),
            computational_overhead=data.get("computational_overhead"),
            memory_overhead=data.get("memory_overhead"),
            source_strategy_id=data.get("source_strategy_id"),
            extraction_confidence=data.get("extraction_confidence", 1.0),
            synthesis_count=data.get("synthesis_count", 0),
            success_rate=data.get("success_rate", 0.0),
            created_timestamp=created_timestamp,
            last_used_timestamp=last_used_timestamp,
        )

    def is_compatible_with(self, other: "StrategyElement") -> bool:
        """Check if this element is compatible with another element."""
        # Check explicit incompatibilities
        if other.element_id in self.incompatible_elements:
            return False
        if self.element_id in other.incompatible_elements:
            return False

        # Check domain compatibility
        if self.compatible_domains and other.compatible_domains:
            common_domains = set(self.compatible_domains) & set(
                other.compatible_domains
            )
            if not common_domains:
                return False

        # Check algorithm compatibility
        if self.compatible_algorithms and other.compatible_algorithms:
            common_algorithms = set(self.compatible_algorithms) & set(
                other.compatible_algorithms
            )
            if not common_algorithms:
                return False

        return True

    def update_synthesis_stats(self, success: bool) -> None:
        """Update synthesis statistics after use."""
        self.synthesis_count += 1
        self.last_used_timestamp = datetime.now()

        # Update success rate using exponential moving average
        alpha = 0.1  # Learning rate for success rate update
        if self.synthesis_count == 1:
            self.success_rate = 1.0 if success else 0.0
        else:
            new_success = 1.0 if success else 0.0
            self.success_rate = (1 - alpha) * self.success_rate + alpha * new_success


class ElementAnalyzer:
    """Analyzes learning strategies to extract reusable elements."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.logger = logging.getLogger("meta_learning.element_analyzer")

        # Element extraction rules
        self._extraction_rules = self._initialize_extraction_rules()

        # Element library
        self._element_library: Dict[str, StrategyElement] = {}

        # Analysis statistics
        self._extraction_stats = {
            "strategies_analyzed": 0,
            "elements_extracted": 0,
            "unique_elements": 0,
            "extraction_errors": 0,
        }

    def analyze_strategy(self, strategy: LearningStrategy) -> List[StrategyElement]:
        """Analyze a strategy and extract its constituent elements."""
        self.logger.info(f"Analyzing strategy {strategy.name} for element extraction")

        try:
            extracted_elements = []

            # Extract elements based on algorithm type
            type_elements = self._extract_by_algorithm_type(strategy)
            extracted_elements.extend(type_elements)

            # Extract elements from parameters
            param_elements = self._extract_from_parameters(strategy)
            extracted_elements.extend(param_elements)

            # Extract domain-specific elements
            domain_elements = self._extract_domain_specific(strategy)
            extracted_elements.extend(domain_elements)

            # Extract mathematical foundation elements
            if strategy.mathematical_foundation:
                math_elements = self._extract_mathematical_elements(strategy)
                extracted_elements.extend(math_elements)

            # Set source strategy for all elements
            for element in extracted_elements:
                element.source_strategy_id = strategy.id

            # Add to element library
            for element in extracted_elements:
                self._element_library[element.element_id] = element

            # Update statistics
            self._extraction_stats["strategies_analyzed"] += 1
            self._extraction_stats["elements_extracted"] += len(extracted_elements)
            self._extraction_stats["unique_elements"] = len(self._element_library)

            self.logger.info(
                f"Extracted {len(extracted_elements)} elements from strategy {strategy.name}"
            )
            return extracted_elements

        except Exception as e:
            self._extraction_stats["extraction_errors"] += 1
            self.logger.error(f"Error analyzing strategy {strategy.name}: {e}")
            return []

    def _extract_by_algorithm_type(
        self, strategy: LearningStrategy
    ) -> List[StrategyElement]:
        """Extract elements based on the algorithm type."""
        elements = []

        if strategy.algorithm_type == AlgorithmType.SUPERVISED:
            # Extract supervised learning elements
            elements.append(
                StrategyElement(
                    element_id="",  # Will be auto-generated
                    element_type=ElementType.OPTIMIZATION_METHOD,
                    name="Supervised Gradient Descent",
                    description="Standard supervised learning optimization",
                    parameters={"learning_paradigm": "supervised"},
                    compatible_domains=[Domain.CLASSIFICATION, Domain.REGRESSION],
                    compatible_algorithms=[AlgorithmType.SUPERVISED],
                    typical_performance_impact=0.0,
                    computational_overhead=1.0,
                    extraction_confidence=0.9,
                )
            )

        elif strategy.algorithm_type == AlgorithmType.REINFORCEMENT:
            # Extract reinforcement learning elements
            elements.append(
                StrategyElement(
                    element_id="",
                    element_type=ElementType.OPTIMIZATION_METHOD,
                    name="Policy Gradient Optimization",
                    description="Reinforcement learning policy optimization",
                    parameters={"learning_paradigm": "reinforcement"},
                    compatible_domains=[Domain.OPTIMIZATION, Domain.GENERAL],
                    compatible_algorithms=[AlgorithmType.REINFORCEMENT],
                    typical_performance_impact=0.2,
                    computational_overhead=1.5,
                    extraction_confidence=0.8,
                )
            )

        elif strategy.algorithm_type == AlgorithmType.HYBRID:
            # Extract hybrid elements
            elements.append(
                StrategyElement(
                    element_id="",
                    element_type=ElementType.ENSEMBLE_METHOD,
                    name="Hybrid Ensemble",
                    description="Combination of multiple learning paradigms",
                    parameters={"ensemble_type": "hybrid"},
                    compatible_domains=list(Domain),
                    compatible_algorithms=list(AlgorithmType),
                    typical_performance_impact=0.3,
                    computational_overhead=2.0,
                    extraction_confidence=0.7,
                )
            )

        return elements

    def _extract_from_parameters(
        self, strategy: LearningStrategy
    ) -> List[StrategyElement]:
        """Extract elements from strategy parameters."""
        elements = []

        for param_name, param_value in strategy.parameters.items():
            # Learning rate related parameters
            if "learning_rate" in param_name.lower() or "lr" in param_name.lower():
                elements.append(
                    StrategyElement(
                        element_id="",
                        element_type=ElementType.LEARNING_RATE_SCHEDULE,
                        name=f"Learning Rate: {param_name}",
                        description=f"Learning rate configuration: {param_name}={param_value}",
                        parameters={param_name: param_value},
                        compatible_domains=strategy.domain_applicability,
                        compatible_algorithms=[strategy.algorithm_type],
                        typical_performance_impact=0.1,
                        computational_overhead=0.0,
                        extraction_confidence=0.8,
                    )
                )

            # Regularization parameters
            elif any(
                reg_term in param_name.lower()
                for reg_term in [
                    "regularization",
                    "l1",
                    "l2",
                    "dropout",
                    "weight_decay",
                ]
            ):
                elements.append(
                    StrategyElement(
                        element_id="",
                        element_type=ElementType.REGULARIZATION,
                        name=f"Regularization: {param_name}",
                        description=f"Regularization technique: {param_name}={param_value}",
                        parameters={param_name: param_value},
                        compatible_domains=strategy.domain_applicability,
                        compatible_algorithms=[strategy.algorithm_type],
                        typical_performance_impact=0.05,
                        computational_overhead=0.1,
                        extraction_confidence=0.9,
                    )
                )

            # Architecture parameters
            elif any(
                arch_term in param_name.lower()
                for arch_term in ["layers", "units", "neurons", "hidden", "depth"]
            ):
                elements.append(
                    StrategyElement(
                        element_id="",
                        element_type=ElementType.ARCHITECTURE_PATTERN,
                        name=f"Architecture: {param_name}",
                        description=f"Architecture configuration: {param_name}={param_value}",
                        parameters={param_name: param_value},
                        compatible_domains=strategy.domain_applicability,
                        compatible_algorithms=[strategy.algorithm_type],
                        typical_performance_impact=0.2,
                        computational_overhead=0.5,
                        extraction_confidence=0.7,
                    )
                )

        return elements

    def _extract_domain_specific(
        self, strategy: LearningStrategy
    ) -> List[StrategyElement]:
        """Extract domain-specific elements."""
        elements = []

        for domain in strategy.domain_applicability:
            if domain == Domain.CLASSIFICATION:
                elements.append(
                    StrategyElement(
                        element_id="",
                        element_type=ElementType.LOSS_FUNCTION,
                        name="Classification Loss",
                        description="Loss function optimized for classification tasks",
                        parameters={"loss_type": "classification"},
                        compatible_domains=[Domain.CLASSIFICATION],
                        compatible_algorithms=[
                            AlgorithmType.SUPERVISED,
                            AlgorithmType.HYBRID,
                        ],
                        typical_performance_impact=0.15,
                        computational_overhead=0.1,
                        extraction_confidence=0.85,
                    )
                )

            elif domain == Domain.REGRESSION:
                elements.append(
                    StrategyElement(
                        element_id="",
                        element_type=ElementType.LOSS_FUNCTION,
                        name="Regression Loss",
                        description="Loss function optimized for regression tasks",
                        parameters={"loss_type": "regression"},
                        compatible_domains=[Domain.REGRESSION],
                        compatible_algorithms=[
                            AlgorithmType.SUPERVISED,
                            AlgorithmType.HYBRID,
                        ],
                        typical_performance_impact=0.15,
                        computational_overhead=0.1,
                        extraction_confidence=0.85,
                    )
                )

            elif domain == Domain.OPTIMIZATION:
                elements.append(
                    StrategyElement(
                        element_id="",
                        element_type=ElementType.CONVERGENCE_CRITERION,
                        name="Optimization Convergence",
                        description="Convergence criteria for optimization problems",
                        parameters={"convergence_type": "optimization"},
                        compatible_domains=[Domain.OPTIMIZATION],
                        compatible_algorithms=[
                            AlgorithmType.REINFORCEMENT,
                            AlgorithmType.META_LEARNING,
                        ],
                        typical_performance_impact=0.1,
                        computational_overhead=0.05,
                        extraction_confidence=0.8,
                    )
                )

        return elements

    def _extract_mathematical_elements(
        self, strategy: LearningStrategy
    ) -> List[StrategyElement]:
        """Extract elements from mathematical foundations."""
        elements = []

        if strategy.mathematical_foundation:
            # This is a simplified extraction - in a real system, this would parse
            # mathematical expressions and extract specific techniques
            elements.append(
                StrategyElement(
                    element_id="",
                    element_type=ElementType.OPTIMIZATION_METHOD,
                    name="Mathematical Foundation",
                    description=f"Mathematical approach: {strategy.mathematical_foundation[:100]}...",
                    parameters={"mathematical_basis": strategy.mathematical_foundation},
                    compatible_domains=strategy.domain_applicability,
                    compatible_algorithms=[strategy.algorithm_type],
                    typical_performance_impact=0.25,
                    computational_overhead=0.3,
                    extraction_confidence=0.6,
                )
            )

        return elements

    def _initialize_extraction_rules(self) -> Dict[str, Any]:
        """Initialize rules for element extraction."""
        return {
            "min_confidence_threshold": 0.5,
            "max_elements_per_strategy": 20,
            "parameter_extraction_patterns": {
                "learning_rate": ["lr", "learning_rate", "alpha"],
                "regularization": [
                    "l1",
                    "l2",
                    "dropout",
                    "weight_decay",
                    "regularization",
                ],
                "architecture": [
                    "layers",
                    "units",
                    "neurons",
                    "hidden",
                    "depth",
                    "width",
                ],
            },
            "domain_specific_elements": {
                Domain.CLASSIFICATION: ["softmax", "cross_entropy", "accuracy"],
                Domain.REGRESSION: ["mse", "mae", "rmse"],
                Domain.OPTIMIZATION: ["gradient", "momentum", "convergence"],
            },
        }

    def get_element_library(self) -> Dict[str, StrategyElement]:
        """Get the current element library."""
        return self._element_library.copy()

    def get_elements_by_type(self, element_type: ElementType) -> List[StrategyElement]:
        """Get all elements of a specific type."""
        return [
            element
            for element in self._element_library.values()
            if element.element_type == element_type
        ]

    def get_compatible_elements(
        self, target_element: StrategyElement
    ) -> List[StrategyElement]:
        """Get all elements compatible with a target element."""
        compatible = []

        for element in self._element_library.values():
            if (
                element.element_id != target_element.element_id
                and target_element.is_compatible_with(element)
            ):
                compatible.append(element)

        return compatible

    def get_analysis_stats(self) -> Dict[str, Any]:
        """Get element analysis statistics."""
        stats = self._extraction_stats.copy()

        # Add element type distribution
        type_distribution = {}
        for element in self._element_library.values():
            element_type = element.element_type.value
            type_distribution[element_type] = type_distribution.get(element_type, 0) + 1

        stats["element_type_distribution"] = type_distribution

        # Add success rate statistics
        if self._element_library:
            success_rates = [
                e.success_rate
                for e in self._element_library.values()
                if e.synthesis_count > 0
            ]
            if success_rates:
                stats["average_success_rate"] = sum(success_rates) / len(success_rates)
                stats["elements_with_usage"] = len(success_rates)
            else:
                stats["average_success_rate"] = 0.0
                stats["elements_with_usage"] = 0

        return stats
