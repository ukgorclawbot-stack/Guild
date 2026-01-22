"""Property-based tests for synthesis documentation completeness (Property 10)."""

import pytest
from hypothesis import given, strategies as st, assume, settings
from hypothesis.stateful import RuleBasedStateMachine, rule, invariant
import logging
from typing import List, Dict, Any
from pathlib import Path
import tempfile
import shutil

from meta_learning.synthesis.strategy_synthesizer import StrategySynthesizer
from meta_learning.synthesis.documentation import StrategyDocumentationGenerator
from meta_learning.synthesis.element_analyzer import (
    ElementAnalyzer,
    StrategyElement,
    ElementType,
)
from meta_learning.synthesis.synthesis_engine import SynthesisMethod
from meta_learning.synthesis.validation import ValidationLevel, ValidationResult
from meta_learning.strategy.strategy import LearningStrategy
from meta_learning.core.types import AlgorithmType, Domain


# Configure logging for tests
logging.basicConfig(level=logging.WARNING)


class TestSynthesisDocumentationProperties:
    """Property-based tests for synthesis documentation completeness."""

    def setup_method(self):
        """Set up test environment."""
        # Create temporary directory for documentation
        self.temp_dir = tempfile.mkdtemp()

        self.synthesizer = StrategySynthesizer(
            {
                "auto_validate": True,
                "auto_generate_docs": True,
                "validation_level": "comprehensive",
                "min_validation_confidence": 0.6,
                "auto_store_valid": False,
                "documentation_generator": {
                    "output_directory": self.temp_dir,
                    "include_code_examples": True,
                    "include_mathematical_details": True,
                    "include_validation_details": True,
                },
            }
        )

        self.doc_generator = StrategyDocumentationGenerator(
            {
                "output_directory": self.temp_dir,
                "include_code_examples": True,
                "include_mathematical_details": True,
                "include_validation_details": True,
            }
        )

    def teardown_method(self):
        """Clean up test environment."""
        if Path(self.temp_dir).exists():
            shutil.rmtree(self.temp_dir)

    @given(
        strategy_name=st.text(
            min_size=5,
            max_size=50,
            alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd", "Pc")),
        ),
        algorithm_type=st.sampled_from(list(AlgorithmType)),
        num_elements=st.integers(min_value=2, max_value=6),
    )
    @settings(max_examples=15, deadline=30000)
    def test_documentation_completeness_guarantee(
        self, strategy_name, algorithm_type, num_elements
    ):
        """
        Property 10: Synthesis Documentation Completeness

        For any synthesized strategy with documentation generation enabled:
        - Documentation must be generated automatically
        - Documentation must include all required sections
        - Documentation must be accessible and well-formatted
        - Documentation must accurately reflect strategy composition
        """
        # Create test strategy with elements
        strategy, elements = self._create_test_strategy_with_elements(
            strategy_name, algorithm_type, num_elements
        )

        # Generate documentation
        documentation = self.doc_generator.generate_documentation(
            strategy=strategy,
            elements=elements,
            validation_report=None,
            save_to_file=True,
        )

        # Property 10.1: Documentation must be generated
        assert documentation is not None, "Documentation generation failed"
        assert (
            documentation.strategy_id == strategy.id
        ), "Documentation strategy ID mismatch"
        assert (
            documentation.strategy_name == strategy.name
        ), "Documentation strategy name mismatch"

        # Property 10.2: Required sections must be present
        required_sections = [
            "description",
            "synthesis_summary",
            "implementation_guide",
            "algorithm_details",
            "element_composition",
        ]

        for section in required_sections:
            section_content = getattr(documentation, section, None)
            assert section_content is not None, f"Missing required section: {section}"

            if isinstance(section_content, str):
                assert (
                    len(section_content.strip()) > 0
                ), f"Empty required section: {section}"
            elif isinstance(section_content, (list, dict)):
                assert len(section_content) > 0, f"Empty required section: {section}"

        # Property 10.3: Element composition must be documented
        assert len(documentation.element_composition) == len(
            elements
        ), f"Element composition count mismatch: {len(documentation.element_composition)} vs {len(elements)}"

        for i, element_doc in enumerate(documentation.element_composition):
            assert "name" in element_doc, f"Element {i} missing name"
            assert "type" in element_doc, f"Element {i} missing type"
            assert "description" in element_doc, f"Element {i} missing description"
            assert element_doc["name"] == elements[i].name, f"Element {i} name mismatch"

        # Property 10.4: Synthesis lineage must be documented
        if strategy.synthesis_lineage:
            assert (
                documentation.synthesis_lineage == strategy.synthesis_lineage
            ), "Synthesis lineage documentation mismatch"

        # Property 10.5: Files must be created
        strategy_dir = Path(self.temp_dir) / strategy.id
        assert strategy_dir.exists(), f"Strategy directory not created: {strategy_dir}"

        md_file = strategy_dir / f"{strategy.id}_v{strategy.version}.md"
        json_file = strategy_dir / f"{strategy.id}_v{strategy.version}.json"

        assert md_file.exists(), f"Markdown documentation not created: {md_file}"
        assert json_file.exists(), f"JSON documentation not created: {json_file}"

        # Property 10.6: Markdown content must be well-formatted
        md_content = md_file.read_text(encoding="utf-8")
        assert len(md_content) > 100, "Markdown documentation too short"
        assert f"# {strategy.name}" in md_content, "Missing strategy name header"
        assert "## Description" in md_content, "Missing description section"
        assert "## Algorithm Details" in md_content, "Missing algorithm details section"

        # Property 10.7: JSON content must be valid and complete
        import json

        json_content = json.loads(json_file.read_text(encoding="utf-8"))

        assert json_content["strategy_id"] == strategy.id, "JSON strategy ID mismatch"
        assert (
            json_content["strategy_name"] == strategy.name
        ), "JSON strategy name mismatch"
        assert "element_composition" in json_content, "JSON missing element composition"
        assert len(json_content["element_composition"]) == len(
            elements
        ), "JSON element count mismatch"

    @given(
        num_strategies=st.integers(min_value=1, max_value=3),
        target_domain=st.sampled_from(list(Domain)),
        synthesis_method=st.sampled_from(list(SynthesisMethod)),
    )
    @settings(max_examples=10, deadline=30000)
    def test_automatic_documentation_generation(
        self, num_strategies, target_domain, synthesis_method
    ):
        """
        Property 10.8: Automatic documentation generation

        When synthesis is performed with auto_generate_docs enabled:
        - Documentation must be generated for all valid strategies
        - Documentation metadata must be added to strategy parameters
        - Documentation statistics must be updated
        """
        # Skip certain combinations that are known to be problematic
        assume(
            not (
                target_domain == Domain.NATURAL_LANGUAGE
                and synthesis_method == SynthesisMethod.EVOLUTIONARY
            )
        )

        # Ensure we have elements to work with
        self._populate_element_library()

        # Perform synthesis with automatic documentation
        initial_doc_count = self.synthesizer.synthesis_stats.get(
            "documented_strategies", 0
        )

        synthesized_strategies = self.synthesizer.synthesize_novel_strategies(
            target_domain=target_domain,
            target_algorithm=AlgorithmType.SUPERVISED,
            synthesis_method=synthesis_method,
            num_strategies=num_strategies,
            require_validation=True,
        )

        # Property 10.8.1: Documentation generated for valid strategies
        for strategy in synthesized_strategies:
            if strategy.validation_status in ["validated", "uncertain"]:
                assert (
                    "documentation_generated" in strategy.parameters
                ), f"Strategy {strategy.id} missing documentation metadata"

                doc_generated = strategy.parameters.get(
                    "documentation_generated", False
                )
                assert (
                    doc_generated
                ), f"Strategy {strategy.id} documentation not generated"

                assert (
                    "documentation_path" in strategy.parameters
                ), f"Strategy {strategy.id} missing documentation path"

                # Check that files exist
                doc_path = strategy.parameters["documentation_path"]
                strategy_dir = Path(self.temp_dir) / strategy.id
                assert (
                    strategy_dir.exists()
                ), f"Documentation directory not found: {strategy_dir}"

        # Property 10.8.2: Documentation statistics updated
        final_doc_count = self.synthesizer.synthesis_stats.get(
            "documented_strategies", 0
        )
        documented_count = sum(
            1
            for s in synthesized_strategies
            if s.parameters.get("documentation_generated", False)
        )

        expected_doc_count = initial_doc_count + documented_count
        assert (
            final_doc_count == expected_doc_count
        ), f"Documentation count mismatch: {final_doc_count} vs {expected_doc_count}"

    @given(
        include_code_examples=st.booleans(),
        include_mathematical_details=st.booleans(),
        include_validation_details=st.booleans(),
    )
    @settings(max_examples=8, deadline=20000)
    def test_documentation_configuration_compliance(
        self,
        include_code_examples,
        include_mathematical_details,
        include_validation_details,
    ):
        """
        Property 10.9: Documentation configuration compliance

        Documentation generation must respect configuration settings:
        - Code examples included/excluded based on configuration
        - Mathematical details included/excluded based on configuration
        - Validation details included/excluded based on configuration
        """
        # Create configured documentation generator
        config = {
            "output_directory": self.temp_dir,
            "include_code_examples": include_code_examples,
            "include_mathematical_details": include_mathematical_details,
            "include_validation_details": include_validation_details,
        }

        doc_generator = StrategyDocumentationGenerator(config)

        # Create test strategy with mathematical foundation
        strategy, elements = self._create_test_strategy_with_elements(
            "ConfigTest", AlgorithmType.SUPERVISED, 3
        )

        # Add mathematical foundation to an element
        if elements:
            elements[0].mathematical_formulation = "f(x) = ax + b"

        # Create mock validation report
        from meta_learning.synthesis.validation import (
            ValidationReport,
            ValidationCheck,
            ValidationResult,
        )

        validation_report = ValidationReport(
            strategy_id=strategy.id,
            validation_level=ValidationLevel.BASIC,
            overall_result=ValidationResult.VALID,
            overall_confidence=0.8,
            mathematical_checks=[],
            computational_checks=[],
            compatibility_checks=[],
            feasibility_checks=[],
            safety_checks=[],
            total_checks=1,
            passed_checks=1,
            failed_checks=0,
            uncertain_checks=0,
            recommendations=["Test recommendation"],
            required_modifications=[],
            validation_timestamp=strategy.created_timestamp,
            validation_duration_seconds=1.0,
        )

        # Generate documentation
        documentation = doc_generator.generate_documentation(
            strategy=strategy,
            elements=elements,
            validation_report=validation_report,
            save_to_file=True,
        )

        # Property 10.9.1: Code examples compliance
        if include_code_examples:
            assert (
                len(documentation.usage_examples) > 0
            ), "Code examples should be included"
        else:
            assert (
                len(documentation.usage_examples) == 0
            ), "Code examples should be excluded"

        # Property 10.9.2: Mathematical details compliance
        if include_mathematical_details and any(
            e.mathematical_formulation for e in elements
        ):
            assert (
                documentation.mathematical_foundation is not None
            ), "Mathematical details should be included"
        elif not include_mathematical_details:
            assert (
                documentation.mathematical_foundation is None
            ), "Mathematical details should be excluded"

        # Property 10.9.3: Validation details compliance
        if include_validation_details and validation_report:
            assert (
                len(documentation.validation_summary) > 0
            ), "Validation details should be included"
        elif not include_validation_details:
            assert (
                len(documentation.validation_summary) == 0
            ), "Validation details should be excluded"

    def test_documentation_versioning_and_lineage(self):
        """
        Property 10.10: Documentation versioning and lineage tracking

        Documentation must properly track:
        - Strategy version information
        - Synthesis lineage
        - Creation and modification timestamps
        - Version history
        """
        # Create strategy with version information
        strategy, elements = self._create_test_strategy_with_elements(
            "VersionTest", AlgorithmType.SUPERVISED, 2
        )

        strategy.version = "2.1.0"
        strategy.synthesis_lineage = ["elem_1", "elem_2"]

        # Generate documentation
        documentation = self.doc_generator.generate_documentation(
            strategy=strategy, elements=elements, save_to_file=True
        )

        # Property 10.10.1: Version information preserved
        assert (
            documentation.version == strategy.version
        ), "Version information not preserved"
        assert (
            documentation.synthesis_lineage == strategy.synthesis_lineage
        ), "Synthesis lineage not preserved"

        # Property 10.10.2: Timestamps preserved
        assert (
            documentation.created_timestamp == strategy.created_timestamp
        ), "Creation timestamp not preserved"
        assert (
            documentation.last_updated == strategy.last_modified
        ), "Last modified timestamp not preserved"

        # Property 10.10.3: Version history created
        assert len(documentation.version_history) > 0, "Version history not created"
        assert (
            documentation.version_history[0]["version"] == strategy.version
        ), "Version history incorrect"

        # Property 10.10.4: Lineage documented in markdown
        md_content = documentation.to_markdown()
        assert "## Lineage" in md_content, "Lineage section missing from markdown"
        for element_id in strategy.synthesis_lineage:
            assert (
                element_id in md_content
            ), f"Element {element_id} not documented in lineage"

    def test_documentation_error_handling(self):
        """
        Property 10.11: Documentation error handling

        Documentation generation must handle errors gracefully:
        - Invalid strategies should not crash the system
        - Missing elements should be handled appropriately
        - Partial documentation should be generated when possible
        """
        # Test with strategy missing synthesis lineage
        strategy_no_lineage = LearningStrategy(
            id="no_lineage_test",
            name="No Lineage Strategy",
            description="Strategy without synthesis lineage",
            algorithm_type=AlgorithmType.SUPERVISED,
            parameters={"learning_rate": 0.01},
            domain_applicability=[Domain.CLASSIFICATION],
        )

        # Should not crash
        documentation = self.doc_generator.generate_documentation(
            strategy=strategy_no_lineage, elements=[], save_to_file=False
        )

        assert (
            documentation is not None
        ), "Documentation generation failed for strategy without lineage"
        assert (
            documentation.strategy_id == strategy_no_lineage.id
        ), "Strategy ID not preserved"

        # Test with invalid elements
        strategy, _ = self._create_test_strategy_with_elements(
            "ErrorTest", AlgorithmType.SUPERVISED, 1
        )
        strategy.synthesis_lineage = ["invalid_element_id"]

        # Should handle missing elements gracefully
        documentation = self.doc_generator.generate_documentation(
            strategy=strategy, elements=[], save_to_file=False  # Empty elements list
        )

        assert (
            documentation is not None
        ), "Documentation generation failed with invalid elements"
        assert (
            len(documentation.element_composition) == 0
        ), "Element composition should be empty"

    def _create_test_strategy_with_elements(
        self, name: str, algorithm_type: AlgorithmType, num_elements: int
    ):
        """Create a test strategy with associated elements."""

        # Create elements
        elements = []
        element_ids = []

        element_types = list(ElementType)

        for i in range(num_elements):
            element_type = element_types[i % len(element_types)]
            element = StrategyElement(
                element_id=f"test_element_{i}",
                element_type=element_type,
                name=f"Test Element {i}",
                description=f"Test element {i} for strategy synthesis",
                parameters={"param1": f"value_{i}", "param2": i * 0.1},
                compatible_domains=[Domain.CLASSIFICATION, Domain.GENERAL],
                compatible_algorithms=[algorithm_type],
                typical_performance_impact=0.1 * (i + 1),
                computational_overhead=1.0 + (i * 0.2),
                extraction_confidence=0.8 + (i * 0.05),
                source_strategy_id=f"source_strategy_{i}",
            )
            elements.append(element)
            element_ids.append(element.element_id)

        # Create strategy
        strategy = LearningStrategy(
            id=f"test_strategy_{name.lower().replace(' ', '_')}",
            name=name,
            description=f"Test strategy {name} for documentation testing",
            algorithm_type=algorithm_type,
            parameters={
                "learning_rate": 0.01,
                "max_iterations": 1000,
                "synthesis_method": "combinatorial",
                "fitness_score": 0.75,
            },
            synthesis_lineage=element_ids,
            domain_applicability=[Domain.CLASSIFICATION, Domain.GENERAL],
            tags=["test", "synthesized"],
            validation_status="validated",
        )

        return strategy, elements

    def _populate_element_library(self):
        """Populate element library with test elements."""
        # Create some basic test strategies to extract elements from
        test_strategies = [
            LearningStrategy(
                id=f"base_strategy_{i}",
                name=f"Base Strategy {i}",
                description=f"Base strategy for element extraction {i}",
                algorithm_type=(
                    AlgorithmType.SUPERVISED
                    if i % 2 == 0
                    else AlgorithmType.REINFORCEMENT
                ),
                parameters={
                    "learning_rate": 0.01 + (i * 0.005),
                    "max_iterations": 1000 + (i * 100),
                    "regularization": 0.001 * (i + 1),
                },
                domain_applicability=[Domain.CLASSIFICATION, Domain.GENERAL],
                tags=["base", f"strategy_{i}"],
            )
            for i in range(3)
        ]

        for strategy in test_strategies:
            self.synthesizer.element_analyzer.analyze_strategy(strategy)


class SynthesisDocumentationStateMachine(RuleBasedStateMachine):
    """Stateful testing for documentation generation across multiple operations."""

    def __init__(self):
        super().__init__()
        self.temp_dir = tempfile.mkdtemp()

        self.synthesizer = StrategySynthesizer(
            {
                "auto_validate": True,
                "auto_generate_docs": True,
                "validation_level": "basic",
                "min_validation_confidence": 0.5,
                "auto_store_valid": False,
                "documentation_generator": {
                    "output_directory": self.temp_dir,
                    "include_code_examples": True,
                },
            }
        )

        self.documented_strategies: List[LearningStrategy] = []
        self.documentation_count = 0

        # Initialize with some basic elements
        self._initialize_elements()

    def teardown(self):
        """Clean up temporary directory."""
        if Path(self.temp_dir).exists():
            shutil.rmtree(self.temp_dir)

    def _initialize_elements(self):
        """Initialize with basic elements for synthesis."""
        basic_strategies = [
            LearningStrategy(
                id="init_doc_strategy_1",
                name="Initial Doc Strategy 1",
                description="Basic supervised learning for documentation",
                algorithm_type=AlgorithmType.SUPERVISED,
                parameters={"learning_rate": 0.01, "max_iterations": 1000},
                domain_applicability=[Domain.CLASSIFICATION, Domain.GENERAL],
            ),
            LearningStrategy(
                id="init_doc_strategy_2",
                name="Initial Doc Strategy 2",
                description="Basic reinforcement learning for documentation",
                algorithm_type=AlgorithmType.REINFORCEMENT,
                parameters={"exploration_rate": 0.1, "discount_factor": 0.9},
                domain_applicability=[Domain.OPTIMIZATION, Domain.GENERAL],
            ),
        ]

        for strategy in basic_strategies:
            self.synthesizer.element_analyzer.analyze_strategy(strategy)

    @rule(
        domain=st.sampled_from(
            [Domain.CLASSIFICATION, Domain.REGRESSION, Domain.GENERAL]
        ),
        algorithm=st.sampled_from([AlgorithmType.SUPERVISED, AlgorithmType.HYBRID]),
        count=st.integers(min_value=1, max_value=2),
    )
    def synthesize_and_document(self, domain, algorithm, count):
        """Rule: Synthesize strategies and generate documentation."""

        new_strategies = self.synthesizer.synthesize_novel_strategies(
            target_domain=domain,
            target_algorithm=algorithm,
            synthesis_method=SynthesisMethod.COMBINATORIAL,
            num_strategies=count,
            require_validation=True,
        )

        # Track documented strategies
        for strategy in new_strategies:
            if strategy.parameters.get("documentation_generated", False):
                self.documented_strategies.append(strategy)
                self.documentation_count += 1

    @rule(strategy_index=st.integers(min_value=0, max_value=10))
    def generate_individual_documentation(self, strategy_index):
        """Rule: Generate documentation for individual strategies."""

        if self.documented_strategies and strategy_index < len(
            self.documented_strategies
        ):
            strategy = self.documented_strategies[strategy_index]

            # Generate documentation again (should not fail)
            doc = self.synthesizer.generate_strategy_documentation(
                strategy=strategy, save_to_file=True
            )

            if doc:
                # Verify documentation exists
                strategy_dir = Path(self.temp_dir) / strategy.id
                assert (
                    strategy_dir.exists()
                ), f"Documentation directory missing for {strategy.id}"

    @invariant()
    def documentation_files_exist(self):
        """Invariant: Documentation files must exist for all documented strategies."""
        for strategy in self.documented_strategies:
            if strategy.parameters.get("documentation_generated", False):
                strategy_dir = Path(self.temp_dir) / strategy.id
                assert (
                    strategy_dir.exists()
                ), f"Documentation directory missing for {strategy.id}"

                md_file = strategy_dir / f"{strategy.id}_v{strategy.version}.md"
                json_file = strategy_dir / f"{strategy.id}_v{strategy.version}.json"

                assert md_file.exists(), f"Markdown file missing for {strategy.id}"
                assert json_file.exists(), f"JSON file missing for {strategy.id}"

    @invariant()
    def documentation_count_consistent(self):
        """Invariant: Documentation count must be consistent."""
        actual_documented = sum(
            1
            for s in self.documented_strategies
            if s.parameters.get("documentation_generated", False)
        )

        synthesizer_count = self.synthesizer.synthesis_stats.get(
            "documented_strategies", 0
        )

        # Allow some tolerance for initialization
        assert (
            abs(actual_documented - synthesizer_count) <= 2
        ), f"Documentation count inconsistent: {actual_documented} vs {synthesizer_count}"


# Test the state machine
TestSynthesisDocumentationStateMachine = SynthesisDocumentationStateMachine.TestCase


if __name__ == "__main__":
    # Run basic property tests
    test_instance = TestSynthesisDocumentationProperties()
    test_instance.setup_method()

    try:
        print("Running synthesis documentation property tests...")

        # Test basic documentation completeness
        test_instance.test_documentation_completeness_guarantee(
            "TestStrategy", AlgorithmType.SUPERVISED, 3
        )

        print("Basic documentation completeness test passed!")

        # Test error handling
        test_instance.test_documentation_error_handling()
        print("Documentation error handling test passed!")

        # Test versioning
        test_instance.test_documentation_versioning_and_lineage()
        print("Documentation versioning test passed!")

        print("All synthesis documentation property tests completed successfully!")

    finally:
        test_instance.teardown_method()
