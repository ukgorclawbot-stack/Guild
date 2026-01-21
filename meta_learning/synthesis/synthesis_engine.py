"""Core synthesis engine for creating novel learning strategies."""

import logging
import numpy as np
from typing import Dict, List, Any, Optional, Set, Tuple
from dataclasses import dataclass
from datetime import datetime
import itertools
import random
from enum import Enum

from .element_analyzer import StrategyElement, ElementType
from ..strategy.strategy import LearningStrategy
from ..core.types import AlgorithmType, Domain


class SynthesisMethod(Enum):
    """Methods for synthesizing new strategies."""
    COMBINATORIAL = "combinatorial"
    EVOLUTIONARY = "evolutionary"
    GRADIENT_BASED = "gradient_based"
    TEMPLATE_BASED = "template_based"
    HYBRID = "hybrid"


@dataclass
class SynthesisConstraint:
    """Constraint for strategy synthesis."""
    constraint_type: str
    parameters: Dict[str, Any]
    priority: float = 1.0  # 0-1 priority level
    
    def evaluate(self, elements: List[StrategyElement]) -> bool:
        """Evaluate if elements satisfy this constraint."""
        if self.constraint_type == "max_elements":
            return len(elements) <= self.parameters.get("max_count", 10)
        elif self.constraint_type == "required_types":
            required_types = set(self.parameters.get("types", []))
            element_types = set(e.element_type for e in elements)
            return required_types.issubset(element_types)
        elif self.constraint_type == "compatibility":
            # Check all elements are mutually compatible
            for i, elem1 in enumerate(elements):
                for elem2 in elements[i+1:]:
                    if not elem1.is_compatible_with(elem2):
                        return False
            return True
        elif self.constraint_type == "computational_budget":
            total_overhead = sum(e.computational_overhead or 1.0 for e in elements)
            return total_overhead <= self.parameters.get("max_overhead", 5.0)
        
        return True


@dataclass
class SynthesisCandidate:
    """Candidate strategy generated during synthesis."""
    elements: List[StrategyElement]
    synthesis_method: SynthesisMethod
    fitness_score: float = 0.0
    constraint_violations: List[str] = None
    estimated_performance: float = 0.0
    novelty_score: float = 0.0
    
    def __post_init__(self):
        if self.constraint_violations is None:
            self.constraint_violations = []


class SynthesisEngine:
    """Core engine for synthesizing novel learning strategies."""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.logger = logging.getLogger("meta_learning.synthesis_engine")
        
        # Synthesis parameters
        self.max_candidates = self.config.get("max_candidates", 100)
        self.max_elements_per_strategy = self.config.get("max_elements_per_strategy", 8)
        self.novelty_threshold = self.config.get("novelty_threshold", 0.3)
        self.fitness_threshold = self.config.get("fitness_threshold", 0.6)
        
        # Synthesis constraints
        self.constraints: List[SynthesisConstraint] = []
        self._initialize_default_constraints()
        
        # Synthesis statistics
        self.synthesis_stats = {
            "total_syntheses": 0,
            "successful_syntheses": 0,
            "failed_syntheses": 0,
            "average_fitness": 0.0,
            "best_fitness": 0.0
        }
    
    def synthesize_strategies(self, 
                            element_library: Dict[str, StrategyElement],
                            target_domain: Optional[Domain] = None,
                            target_algorithm: Optional[AlgorithmType] = None,
                            synthesis_method: SynthesisMethod = SynthesisMethod.HYBRID,
                            num_strategies: int = 5) -> List[LearningStrategy]:
        """Synthesize novel learning strategies from element library."""
        
        self.logger.info(f"Starting strategy synthesis: method={synthesis_method.value}, "
                        f"target_domain={target_domain}, num_strategies={num_strategies}")
        
        try:
            # Filter elements based on target criteria
            filtered_elements = self._filter_elements(
                element_library, target_domain, target_algorithm
            )
            
            if len(filtered_elements) < 2:
                self.logger.warning("Insufficient elements for synthesis")
                return []
            
            # Generate synthesis candidates
            candidates = self._generate_candidates(
                filtered_elements, synthesis_method, num_strategies * 3  # Generate more candidates
            )
            
            # Evaluate and rank candidates
            evaluated_candidates = self._evaluate_candidates(candidates, target_domain)
            
            # Select best candidates and convert to strategies
            best_candidates = sorted(
                evaluated_candidates, 
                key=lambda c: c.fitness_score, 
                reverse=True
            )[:num_strategies]
            
            # Convert candidates to learning strategies
            synthesized_strategies = []
            for candidate in best_candidates:
                strategy = self._candidate_to_strategy(candidate, target_domain, target_algorithm)
                if strategy:
                    synthesized_strategies.append(strategy)
            
            # Update statistics
            self.synthesis_stats["total_syntheses"] += 1
            if synthesized_strategies:
                self.synthesis_stats["successful_syntheses"] += 1
                avg_fitness = sum(c.fitness_score for c in best_candidates) / len(best_candidates)
                self.synthesis_stats["average_fitness"] = avg_fitness
                self.synthesis_stats["best_fitness"] = max(
                    self.synthesis_stats["best_fitness"], 
                    best_candidates[0].fitness_score
                )
            else:
                self.synthesis_stats["failed_syntheses"] += 1
            
            self.logger.info(f"Synthesis completed: {len(synthesized_strategies)} strategies created")
            return synthesized_strategies
            
        except Exception as e:
            self.synthesis_stats["failed_syntheses"] += 1
            self.logger.error(f"Error in strategy synthesis: {e}")
            return []
    
    def _filter_elements(self, 
                        element_library: Dict[str, StrategyElement],
                        target_domain: Optional[Domain],
                        target_algorithm: Optional[AlgorithmType]) -> List[StrategyElement]:
        """Filter elements based on target criteria."""
        
        filtered = []
        
        for element in element_library.values():
            # Filter by domain compatibility
            if target_domain and element.compatible_domains:
                if target_domain not in element.compatible_domains:
                    continue
            
            # Filter by algorithm compatibility
            if target_algorithm and element.compatible_algorithms:
                if target_algorithm not in element.compatible_algorithms:
                    continue
            
            # Filter by extraction confidence
            if element.extraction_confidence < 0.5:
                continue
            
            # Filter by success rate (if element has been used before)
            if element.synthesis_count > 0 and element.success_rate < 0.3:
                continue
            
            filtered.append(element)
        
        self.logger.debug(f"Filtered {len(filtered)} elements from {len(element_library)}")
        return filtered
    
    def _generate_candidates(self, 
                           elements: List[StrategyElement],
                           method: SynthesisMethod,
                           num_candidates: int) -> List[SynthesisCandidate]:
        """Generate synthesis candidates using specified method."""
        
        candidates = []
        
        if method == SynthesisMethod.COMBINATORIAL:
            candidates = self._combinatorial_synthesis(elements, num_candidates)
        elif method == SynthesisMethod.EVOLUTIONARY:
            candidates = self._evolutionary_synthesis(elements, num_candidates)
        elif method == SynthesisMethod.TEMPLATE_BASED:
            candidates = self._template_based_synthesis(elements, num_candidates)
        elif method == SynthesisMethod.HYBRID:
            # Use multiple methods and combine results
            combo_candidates = self._combinatorial_synthesis(elements, num_candidates // 3)
            evo_candidates = self._evolutionary_synthesis(elements, num_candidates // 3)
            template_candidates = self._template_based_synthesis(elements, num_candidates // 3)
            candidates = combo_candidates + evo_candidates + template_candidates
        
        self.logger.debug(f"Generated {len(candidates)} synthesis candidates")
        return candidates
    
    def _combinatorial_synthesis(self, 
                               elements: List[StrategyElement],
                               num_candidates: int) -> List[SynthesisCandidate]:
        """Generate candidates through combinatorial element selection."""
        
        candidates = []
        
        # Generate combinations of different sizes
        for combo_size in range(2, min(self.max_elements_per_strategy + 1, len(elements) + 1)):
            # Generate random combinations
            for _ in range(min(num_candidates // 3, 50)):  # Limit iterations
                combo_elements = random.sample(elements, combo_size)
                
                # Check basic compatibility
                if self._check_element_compatibility(combo_elements):
                    candidate = SynthesisCandidate(
                        elements=combo_elements,
                        synthesis_method=SynthesisMethod.COMBINATORIAL
                    )
                    candidates.append(candidate)
                
                if len(candidates) >= num_candidates:
                    break
            
            if len(candidates) >= num_candidates:
                break
        
        return candidates[:num_candidates]
    
    def _evolutionary_synthesis(self, 
                              elements: List[StrategyElement],
                              num_candidates: int) -> List[SynthesisCandidate]:
        """Generate candidates using evolutionary approach."""
        
        # Start with random population
        population_size = min(50, num_candidates * 2)
        population = []
        
        # Initialize population
        for _ in range(population_size):
            combo_size = random.randint(2, min(self.max_elements_per_strategy, len(elements)))
            combo_elements = random.sample(elements, combo_size)
            
            if self._check_element_compatibility(combo_elements):
                candidate = SynthesisCandidate(
                    elements=combo_elements,
                    synthesis_method=SynthesisMethod.EVOLUTIONARY
                )
                population.append(candidate)
        
        # Evolve population for a few generations
        generations = 5
        for generation in range(generations):
            # Evaluate fitness (simplified)
            for candidate in population:
                candidate.fitness_score = self._calculate_basic_fitness(candidate.elements)
            
            # Select top performers
            population.sort(key=lambda c: c.fitness_score, reverse=True)
            survivors = population[:population_size // 2]
            
            # Generate offspring through crossover and mutation
            offspring = []
            for _ in range(population_size - len(survivors)):
                if len(survivors) >= 2:
                    parent1, parent2 = random.sample(survivors, 2)
                    child = self._crossover(parent1, parent2, elements)
                    if child:
                        offspring.append(child)
            
            population = survivors + offspring
        
        # Return best candidates
        population.sort(key=lambda c: c.fitness_score, reverse=True)
        return population[:num_candidates]
    
    def _template_based_synthesis(self, 
                                elements: List[StrategyElement],
                                num_candidates: int) -> List[SynthesisCandidate]:
        """Generate candidates using predefined templates."""
        
        candidates = []
        
        # Define synthesis templates
        templates = [
            # Optimization-focused template
            {
                "required_types": [ElementType.OPTIMIZATION_METHOD, ElementType.LOSS_FUNCTION],
                "optional_types": [ElementType.REGULARIZATION, ElementType.LEARNING_RATE_SCHEDULE],
                "max_elements": 4
            },
            # Architecture-focused template
            {
                "required_types": [ElementType.ARCHITECTURE_PATTERN, ElementType.ACTIVATION_FUNCTION],
                "optional_types": [ElementType.INITIALIZATION_STRATEGY, ElementType.REGULARIZATION],
                "max_elements": 5
            },
            # Ensemble template
            {
                "required_types": [ElementType.ENSEMBLE_METHOD],
                "optional_types": [ElementType.OPTIMIZATION_METHOD, ElementType.CONVERGENCE_CRITERION],
                "max_elements": 3
            }
        ]
        
        for template in templates:
            # Find elements matching template
            required_elements = []
            optional_elements = []
            
            for element in elements:
                if element.element_type in template["required_types"]:
                    required_elements.append(element)
                elif element.element_type in template["optional_types"]:
                    optional_elements.append(element)
            
            # Generate candidates from template
            if len(required_elements) >= len(template["required_types"]):
                # Select one element of each required type
                for req_combo in itertools.product(*[
                    [e for e in required_elements if e.element_type == req_type]
                    for req_type in template["required_types"]
                ]):
                    # Add optional elements
                    remaining_slots = template["max_elements"] - len(req_combo)
                    if remaining_slots > 0 and optional_elements:
                        num_optional = min(remaining_slots, len(optional_elements))
                        for opt_combo in itertools.combinations(optional_elements, num_optional):
                            combo_elements = list(req_combo) + list(opt_combo)
                            
                            if self._check_element_compatibility(combo_elements):
                                candidate = SynthesisCandidate(
                                    elements=combo_elements,
                                    synthesis_method=SynthesisMethod.TEMPLATE_BASED
                                )
                                candidates.append(candidate)
                                
                                if len(candidates) >= num_candidates:
                                    return candidates[:num_candidates]
                    else:
                        # Just use required elements
                        if self._check_element_compatibility(list(req_combo)):
                            candidate = SynthesisCandidate(
                                elements=list(req_combo),
                                synthesis_method=SynthesisMethod.TEMPLATE_BASED
                            )
                            candidates.append(candidate)
        
        return candidates[:num_candidates]
    
    def _check_element_compatibility(self, elements: List[StrategyElement]) -> bool:
        """Check if elements are mutually compatible."""
        for i, elem1 in enumerate(elements):
            for elem2 in elements[i+1:]:
                if not elem1.is_compatible_with(elem2):
                    return False
        return True
    
    def _calculate_basic_fitness(self, elements: List[StrategyElement]) -> float:
        """Calculate basic fitness score for element combination."""
        if not elements:
            return 0.0
        
        # Base fitness from individual element performance impacts
        performance_impacts = [e.typical_performance_impact or 0.0 for e in elements]
        base_fitness = np.mean(performance_impacts)
        
        # Bonus for diversity of element types
        unique_types = len(set(e.element_type for e in elements))
        diversity_bonus = unique_types / len(ElementType) * 0.2
        
        # Penalty for computational overhead
        total_overhead = sum(e.computational_overhead or 1.0 for e in elements)
        overhead_penalty = min(total_overhead / 10.0, 0.3)
        
        # Bonus for high success rates
        success_rates = [e.success_rate for e in elements if e.synthesis_count > 0]
        success_bonus = (np.mean(success_rates) if success_rates else 0.5) * 0.1
        
        fitness = base_fitness + diversity_bonus - overhead_penalty + success_bonus
        return max(0.0, min(1.0, fitness))  # Clamp to [0, 1]
    
    def _evaluate_candidates(self, 
                           candidates: List[SynthesisCandidate],
                           target_domain: Optional[Domain]) -> List[SynthesisCandidate]:
        """Evaluate synthesis candidates with comprehensive scoring."""
        
        for candidate in candidates:
            # Calculate fitness score
            candidate.fitness_score = self._calculate_comprehensive_fitness(
                candidate.elements, target_domain
            )
            
            # Calculate novelty score
            candidate.novelty_score = self._calculate_novelty_score(candidate.elements)
            
            # Check constraint violations
            candidate.constraint_violations = self._check_constraints(candidate.elements)
            
            # Estimate performance
            candidate.estimated_performance = self._estimate_performance(candidate.elements)
        
        return candidates
    
    def _calculate_comprehensive_fitness(self, 
                                       elements: List[StrategyElement],
                                       target_domain: Optional[Domain]) -> float:
        """Calculate comprehensive fitness score."""
        
        # Start with basic fitness
        fitness = self._calculate_basic_fitness(elements)
        
        # Domain alignment bonus
        if target_domain:
            domain_alignment = sum(
                1.0 for e in elements 
                if not e.compatible_domains or target_domain in e.compatible_domains
            ) / len(elements)
            fitness += domain_alignment * 0.15
        
        # Element quality bonus (based on extraction confidence)
        avg_confidence = np.mean([e.extraction_confidence for e in elements])
        fitness += (avg_confidence - 0.5) * 0.1
        
        # Constraint satisfaction bonus
        constraint_violations = self._check_constraints(elements)
        if not constraint_violations:
            fitness += 0.1
        else:
            fitness -= len(constraint_violations) * 0.05
        
        return max(0.0, min(1.0, fitness))
    
    def _calculate_novelty_score(self, elements: List[StrategyElement]) -> float:
        """Calculate novelty score based on element combination uniqueness."""
        
        # Simple novelty calculation based on element type combinations
        element_types = sorted([e.element_type.value for e in elements])
        type_signature = "_".join(element_types)
        
        # In a real system, this would check against a database of known combinations
        # For now, use a simple heuristic based on combination rarity
        
        # Rare combinations get higher novelty scores
        type_counts = {}
        for element_type in element_types:
            type_counts[element_type] = type_counts.get(element_type, 0) + 1
        
        # Penalize repeated types, reward diverse combinations
        diversity = len(set(element_types)) / len(element_types)
        
        # Bonus for unusual element type combinations
        unusual_bonus = 0.0
        unusual_combinations = [
            (ElementType.TRANSFER_MECHANISM.value, ElementType.ENSEMBLE_METHOD.value),
            (ElementType.HYPERPARAMETER_ADAPTATION.value, ElementType.CONVERGENCE_CRITERION.value)
        ]
        
        for type1, type2 in unusual_combinations:
            if type1 in element_types and type2 in element_types:
                unusual_bonus += 0.2
        
        novelty = diversity * 0.7 + unusual_bonus
        return max(0.0, min(1.0, novelty))
    
    def _check_constraints(self, elements: List[StrategyElement]) -> List[str]:
        """Check constraint violations for element combination."""
        violations = []
        
        for constraint in self.constraints:
            if not constraint.evaluate(elements):
                violations.append(f"Constraint violation: {constraint.constraint_type}")
        
        return violations
    
    def _estimate_performance(self, elements: List[StrategyElement]) -> float:
        """Estimate performance of synthesized strategy."""
        
        if not elements:
            return 0.0
        
        # Base performance from element impacts
        impacts = [e.typical_performance_impact or 0.0 for e in elements]
        base_performance = 0.5 + np.mean(impacts)  # Start from neutral performance
        
        # Synergy bonus for complementary elements
        synergy_bonus = self._calculate_synergy_bonus(elements)
        
        # Complexity penalty
        complexity_penalty = len(elements) * 0.02  # Small penalty for complexity
        
        estimated = base_performance + synergy_bonus - complexity_penalty
        return max(0.0, min(1.0, estimated))
    
    def _calculate_synergy_bonus(self, elements: List[StrategyElement]) -> float:
        """Calculate synergy bonus for complementary elements."""
        
        # Define synergistic element type pairs
        synergies = {
            (ElementType.OPTIMIZATION_METHOD, ElementType.LEARNING_RATE_SCHEDULE): 0.1,
            (ElementType.REGULARIZATION, ElementType.LOSS_FUNCTION): 0.08,
            (ElementType.ARCHITECTURE_PATTERN, ElementType.INITIALIZATION_STRATEGY): 0.06,
            (ElementType.ENSEMBLE_METHOD, ElementType.CONVERGENCE_CRITERION): 0.05
        }
        
        element_types = [e.element_type for e in elements]
        total_bonus = 0.0
        
        for (type1, type2), bonus in synergies.items():
            if type1 in element_types and type2 in element_types:
                total_bonus += bonus
        
        return total_bonus
    
    def _crossover(self, 
                  parent1: SynthesisCandidate,
                  parent2: SynthesisCandidate,
                  available_elements: List[StrategyElement]) -> Optional[SynthesisCandidate]:
        """Create offspring through crossover of two parent candidates."""
        
        # Simple crossover: take elements from both parents
        combined_elements = parent1.elements + parent2.elements
        
        # Remove duplicates
        unique_elements = []
        seen_ids = set()
        for element in combined_elements:
            if element.element_id not in seen_ids:
                unique_elements.append(element)
                seen_ids.add(element.element_id)
        
        # Limit size
        if len(unique_elements) > self.max_elements_per_strategy:
            unique_elements = random.sample(unique_elements, self.max_elements_per_strategy)
        
        # Check compatibility
        if self._check_element_compatibility(unique_elements):
            return SynthesisCandidate(
                elements=unique_elements,
                synthesis_method=SynthesisMethod.EVOLUTIONARY
            )
        
        return None
    
    def _candidate_to_strategy(self, 
                             candidate: SynthesisCandidate,
                             target_domain: Optional[Domain],
                             target_algorithm: Optional[AlgorithmType]) -> Optional[LearningStrategy]:
        """Convert synthesis candidate to learning strategy."""
        
        try:
            # Generate strategy metadata
            element_names = [e.name for e in candidate.elements]
            strategy_name = f"Synthesized_{candidate.synthesis_method.value}_{len(element_names)}elem"
            
            # Create description
            description = f"Synthesized strategy combining: {', '.join(element_names[:3])}"
            if len(element_names) > 3:
                description += f" and {len(element_names) - 3} more elements"
            
            # Determine algorithm type
            algorithm_type = target_algorithm or AlgorithmType.SYNTHESIZED
            
            # Combine parameters from all elements
            combined_parameters = {}
            for element in candidate.elements:
                combined_parameters.update(element.parameters)
            
            # Add synthesis metadata
            combined_parameters["synthesis_method"] = candidate.synthesis_method.value
            combined_parameters["fitness_score"] = candidate.fitness_score
            combined_parameters["novelty_score"] = candidate.novelty_score
            combined_parameters["element_count"] = len(candidate.elements)
            
            # Determine domain applicability
            if target_domain:
                domain_applicability = [target_domain]
            else:
                # Use intersection of all element domains
                common_domains = None
                for element in candidate.elements:
                    if element.compatible_domains:
                        if common_domains is None:
                            common_domains = set(element.compatible_domains)
                        else:
                            common_domains &= set(element.compatible_domains)
                
                domain_applicability = list(common_domains) if common_domains else [Domain.GENERAL]
            
            # Create strategy
            strategy = LearningStrategy(
                id=f"synth_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{random.randint(1000, 9999)}",
                name=strategy_name,
                description=description,
                algorithm_type=algorithm_type,
                parameters=combined_parameters,
                synthesis_lineage=[e.element_id for e in candidate.elements],
                domain_applicability=domain_applicability,
                tags=["synthesized", candidate.synthesis_method.value],
                validation_status="pending"
            )
            
            return strategy
            
        except Exception as e:
            self.logger.error(f"Error converting candidate to strategy: {e}")
            return None
    
    def _initialize_default_constraints(self) -> None:
        """Initialize default synthesis constraints."""
        
        self.constraints = [
            SynthesisConstraint(
                constraint_type="max_elements",
                parameters={"max_count": self.max_elements_per_strategy},
                priority=1.0
            ),
            SynthesisConstraint(
                constraint_type="compatibility",
                parameters={},
                priority=1.0
            ),
            SynthesisConstraint(
                constraint_type="computational_budget",
                parameters={"max_overhead": 10.0},
                priority=0.8
            ),
            SynthesisConstraint(
                constraint_type="required_types",
                parameters={"types": [ElementType.OPTIMIZATION_METHOD]},
                priority=0.6
            )
        ]
    
    def add_constraint(self, constraint: SynthesisConstraint) -> None:
        """Add a synthesis constraint."""
        self.constraints.append(constraint)
    
    def get_synthesis_stats(self) -> Dict[str, Any]:
        """Get synthesis statistics."""
        return self.synthesis_stats.copy()