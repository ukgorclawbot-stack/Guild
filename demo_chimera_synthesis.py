#!/usr/bin/env python3
"""
Demo: Chimera Strategy Synthesis System

This demo showcases the revolutionary Meta-Learning Architecture's Strategy Synthesizer,
which can create novel learning strategies by combining and evolving existing approaches.
"""

import logging
import tempfile
from pathlib import Path

from meta_learning.synthesis import StrategySynthesizer
from meta_learning.strategy.strategy import LearningStrategy
from meta_learning.core.types import Domain, AlgorithmType
from meta_learning.synthesis.synthesis_engine import SynthesisMethod

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("chimera_demo")


def create_sample_strategies():
    """Create sample strategies to seed the synthesis system."""

    strategies = [
        LearningStrategy(
            id="gradient_descent_advanced",
            name="Advanced Gradient Descent",
            description="Gradient descent with momentum and adaptive learning rate",
            algorithm_type=AlgorithmType.SUPERVISED,
            parameters={
                "learning_rate": 0.01,
                "momentum": 0.9,
                "adaptive_lr": True,
                "max_iterations": 1000,
                "regularization": 0.001,
            },
            domain_applicability=[
                Domain.CLASSIFICATION,
                Domain.REGRESSION,
                Domain.GENERAL,
            ],
            tags=["optimization", "supervised", "adaptive"],
        ),
        LearningStrategy(
            id="ensemble_bagging",
            name="Bootstrap Aggregating Ensemble",
            description="Ensemble method using bootstrap sampling and voting",
            algorithm_type=AlgorithmType.HYBRID,
            parameters={
                "n_estimators": 10,
                "bootstrap": True,
                "voting": "majority",
                "max_features": "sqrt",
                "random_state": 42,
            },
            domain_applicability=[
                Domain.CLASSIFICATION,
                Domain.REGRESSION,
                Domain.GENERAL,
            ],
            tags=["ensemble", "bagging", "robust"],
        ),
        LearningStrategy(
            id="reinforcement_q_learning",
            name="Q-Learning with Experience Replay",
            description="Q-learning algorithm with experience replay buffer",
            algorithm_type=AlgorithmType.REINFORCEMENT,
            parameters={
                "learning_rate": 0.1,
                "discount_factor": 0.95,
                "exploration_rate": 0.1,
                "exploration_decay": 0.995,
                "replay_buffer_size": 10000,
                "batch_size": 32,
            },
            domain_applicability=[Domain.OPTIMIZATION, Domain.PLANNING, Domain.GENERAL],
            tags=["reinforcement", "q_learning", "experience_replay"],
        ),
        LearningStrategy(
            id="neural_architecture_search",
            name="Differentiable Neural Architecture Search",
            description="Automated neural architecture search using gradient-based optimization",
            algorithm_type=AlgorithmType.META_LEARNING,
            parameters={
                "search_space": "darts",
                "epochs": 50,
                "learning_rate": 0.025,
                "weight_decay": 3e-4,
                "arch_learning_rate": 3e-4,
                "arch_weight_decay": 1e-3,
            },
            domain_applicability=[
                Domain.COMPUTER_VISION,
                Domain.NATURAL_LANGUAGE,
                Domain.GENERAL,
            ],
            tags=["meta_learning", "architecture_search", "automated"],
        ),
        LearningStrategy(
            id="transfer_learning_fine_tuning",
            name="Progressive Transfer Learning",
            description="Transfer learning with progressive unfreezing and fine-tuning",
            algorithm_type=AlgorithmType.HYBRID,
            parameters={
                "pretrained_model": "resnet50",
                "freeze_layers": 0.8,
                "unfreeze_schedule": "progressive",
                "fine_tune_lr": 1e-4,
                "warmup_epochs": 5,
                "total_epochs": 30,
            },
            domain_applicability=[
                Domain.COMPUTER_VISION,
                Domain.NATURAL_LANGUAGE,
                Domain.GENERAL,
            ],
            tags=["transfer_learning", "fine_tuning", "progressive"],
        ),
    ]

    return strategies


def demonstrate_element_analysis(synthesizer, strategies):
    """Demonstrate element analysis and extraction."""

    print("\n" + "=" * 80)
    print("🔬 ELEMENT ANALYSIS & EXTRACTION")
    print("=" * 80)

    total_elements = 0

    for strategy in strategies:
        print(f"\n📋 Analyzing strategy: {strategy.name}")
        elements = synthesizer.element_analyzer.analyze_strategy(strategy)
        total_elements += len(elements)

        print(f"   ✓ Extracted {len(elements)} elements:")
        for element in elements[:3]:  # Show first 3 elements
            print(f"     • {element.name} ({element.element_type.value})")
            print(f"       Confidence: {element.extraction_confidence:.2f}")
            print(
                f"       Performance Impact: {element.typical_performance_impact or 0.0:+.2f}"
            )

        if len(elements) > 3:
            print(f"     ... and {len(elements) - 3} more elements")

    print(f"\n📊 Total elements extracted: {total_elements}")

    # Show element library statistics
    stats = synthesizer.element_analyzer.get_analysis_stats()
    print(f"📈 Element type distribution:")
    for element_type, count in stats.get("element_type_distribution", {}).items():
        print(f"   • {element_type.replace('_', ' ').title()}: {count}")


def demonstrate_strategy_synthesis(synthesizer):
    """Demonstrate novel strategy synthesis."""

    print("\n" + "=" * 80)
    print("🧬 STRATEGY SYNTHESIS")
    print("=" * 80)

    synthesis_scenarios = [
        {
            "name": "Classification Specialist",
            "domain": Domain.CLASSIFICATION,
            "algorithm": AlgorithmType.SUPERVISED,
            "method": SynthesisMethod.COMBINATORIAL,
            "count": 2,
        },
        {
            "name": "Hybrid Optimizer",
            "domain": Domain.OPTIMIZATION,
            "algorithm": AlgorithmType.HYBRID,
            "method": SynthesisMethod.EVOLUTIONARY,
            "count": 2,
        },
        {
            "name": "General Purpose Learner",
            "domain": Domain.GENERAL,
            "algorithm": AlgorithmType.META_LEARNING,
            "method": SynthesisMethod.TEMPLATE_BASED,
            "count": 1,
        },
    ]

    all_synthesized = []

    for scenario in synthesis_scenarios:
        print(f"\n🎯 Synthesizing: {scenario['name']}")
        print(f"   Domain: {scenario['domain'].value}")
        print(f"   Algorithm: {scenario['algorithm'].value}")
        print(f"   Method: {scenario['method'].value}")

        strategies = synthesizer.synthesize_novel_strategies(
            target_domain=scenario["domain"],
            target_algorithm=scenario["algorithm"],
            synthesis_method=scenario["method"],
            num_strategies=scenario["count"],
            require_validation=True,
        )

        print(f"   ✓ Generated {len(strategies)} validated strategies")

        for strategy in strategies:
            print(f"     🧪 {strategy.name}")
            print(f"        ID: {strategy.id}")
            print(f"        Validation: {strategy.validation_status}")
            print(f"        Elements: {len(strategy.synthesis_lineage or [])}")

            # Show key parameters
            key_params = {
                k: v
                for k, v in strategy.parameters.items()
                if not k.startswith(("synthesis_", "validation_", "documentation_"))
            }
            if key_params:
                print(f"        Key Parameters: {list(key_params.keys())[:3]}")

        all_synthesized.extend(strategies)

    return all_synthesized


def demonstrate_validation_and_documentation(synthesizer, strategies):
    """Demonstrate validation and documentation features."""

    print("\n" + "=" * 80)
    print("📋 VALIDATION & DOCUMENTATION")
    print("=" * 80)

    if not strategies:
        print("❌ No strategies to validate and document")
        return

    # Show validation statistics
    validation_stats = synthesizer.validator.get_validation_stats()
    print(f"\n📊 Validation Statistics:")
    print(f"   • Total validations: {validation_stats.get('total_validations', 0)}")
    print(f"   • Valid strategies: {validation_stats.get('valid_strategies', 0)}")
    print(
        f"   • Average confidence: {validation_stats.get('average_confidence', 0.0):.2f}"
    )

    # Show documentation statistics
    doc_stats = synthesizer.get_documentation_stats()
    print(f"\n📚 Documentation Statistics:")
    print(f"   • Total documented: {doc_stats.get('total_documented', 0)}")
    print(f"   • Successful generations: {doc_stats.get('successful_generations', 0)}")
    print(
        f"   • Average generation time: {doc_stats.get('average_generation_time', 0.0):.2f}s"
    )

    # Generate documentation for a sample strategy
    if strategies:
        sample_strategy = strategies[0]
        print(f"\n📖 Generating detailed documentation for: {sample_strategy.name}")

        documentation = synthesizer.generate_strategy_documentation(
            strategy=sample_strategy, save_to_file=True
        )

        if documentation:
            print(f"   ✓ Documentation generated successfully")
            print(f"   📁 Location: docs/strategies/{sample_strategy.id}/")
            print(f"   📄 Files: Markdown + JSON formats")

            # Show a snippet of the markdown
            md_content = documentation.to_markdown()
            lines = md_content.split("\n")
            print(f"\n📝 Documentation Preview (first 10 lines):")
            for i, line in enumerate(lines[:10]):
                print(f"   {i+1:2d}: {line}")
            print(f"   ... ({len(lines)} total lines)")


def demonstrate_performance_analysis(synthesizer):
    """Demonstrate performance analysis and statistics."""

    print("\n" + "=" * 80)
    print("📈 PERFORMANCE ANALYSIS")
    print("=" * 80)

    # Get comprehensive synthesis statistics
    stats = synthesizer.get_synthesis_stats()

    print(f"🎯 Synthesis Performance:")
    print(f"   • Total requests: {stats.get('total_synthesis_requests', 0)}")
    print(f"   • Successful syntheses: {stats.get('successful_syntheses', 0)}")
    print(f"   • Success rate: {stats.get('success_rate', 0.0):.1%}")
    print(f"   • Average time: {stats.get('average_synthesis_time', 0.0):.3f}s")

    print(f"\n🔬 Element Library:")
    element_stats = stats.get("element_library_stats", {})
    print(f"   • Total elements: {element_stats.get('total_elements', 0)}")
    print(
        f"   • Element types: {len(element_stats.get('element_type_distribution', {}))}"
    )

    print(f"\n✅ Validation Performance:")
    validation_stats = stats.get("validation_stats", {})
    print(f"   • Total validations: {validation_stats.get('total_validations', 0)}")
    print(
        f"   • Average confidence: {validation_stats.get('average_confidence', 0.0):.2f}"
    )
    print(
        f"   • Average pass rate: {validation_stats.get('average_pass_rate', 0.0):.1%}"
    )

    print(f"\n🏆 Quality Metrics:")
    synthesis_engine_stats = stats.get("synthesis_engine_stats", {})
    print(
        f"   • Best fitness score: {synthesis_engine_stats.get('best_fitness', 0.0):.3f}"
    )
    print(
        f"   • Average fitness: {synthesis_engine_stats.get('average_fitness', 0.0):.3f}"
    )


def main():
    """Main demo function."""

    print("🚀 CHIMERA STRATEGY SYNTHESIS SYSTEM DEMO")
    print("=" * 80)
    print("Demonstrating revolutionary Meta-Learning Architecture capabilities:")
    print("• Novel strategy synthesis from existing approaches")
    print("• Automatic validation and quality assurance")
    print("• Comprehensive documentation generation")
    print("• Performance analysis and optimization")

    # Create temporary directory for documentation
    temp_dir = tempfile.mkdtemp()
    print(f"\n📁 Documentation will be saved to: {temp_dir}")

    try:
        # Initialize the Strategy Synthesizer
        print("\n🔧 Initializing Strategy Synthesizer...")
        synthesizer = StrategySynthesizer(
            {
                "auto_validate": True,
                "auto_generate_docs": True,
                "validation_level": "comprehensive",
                "min_validation_confidence": 0.6,
                "auto_store_valid": False,
                "documentation_generator": {
                    "output_directory": temp_dir,
                    "include_code_examples": True,
                    "include_mathematical_details": True,
                    "include_validation_details": True,
                },
            }
        )
        print("✓ Strategy Synthesizer initialized successfully")

        # Create and analyze sample strategies
        print("\n📚 Creating sample learning strategies...")
        sample_strategies = create_sample_strategies()
        print(f"✓ Created {len(sample_strategies)} sample strategies")

        # Demonstrate element analysis
        demonstrate_element_analysis(synthesizer, sample_strategies)

        # Demonstrate strategy synthesis
        synthesized_strategies = demonstrate_strategy_synthesis(synthesizer)

        # Demonstrate validation and documentation
        demonstrate_validation_and_documentation(synthesizer, synthesized_strategies)

        # Demonstrate performance analysis
        demonstrate_performance_analysis(synthesizer)

        print("\n" + "=" * 80)
        print("🎉 DEMO COMPLETED SUCCESSFULLY!")
        print("=" * 80)
        print("The Chimera Strategy Synthesis System has demonstrated:")
        print("✓ Automatic element extraction from existing strategies")
        print("✓ Novel strategy synthesis using multiple methods")
        print("✓ Comprehensive validation and quality assurance")
        print("✓ Automatic documentation generation")
        print("✓ Performance monitoring and analysis")
        print("\nThis represents a significant step toward genuine recursive")
        print("self-improvement in machine learning systems! 🧬🤖")

        if synthesized_strategies:
            print(f"\n📊 Final Results:")
            print(f"   • {len(synthesized_strategies)} novel strategies synthesized")
            print(f"   • Documentation available at: {temp_dir}")
            print(f"   • Ready for deployment and testing")

    except Exception as e:
        logger.error(f"Demo failed with error: {e}")
        print(f"\n❌ Demo failed: {e}")
        raise

    finally:
        print(f"\n🗂️  Documentation files saved to: {temp_dir}")
        print("   (Files will be cleaned up when the temporary directory is removed)")


if __name__ == "__main__":
    main()
