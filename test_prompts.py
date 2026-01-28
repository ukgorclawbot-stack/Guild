#!/usr/bin/env python3
"""
Test suite for AAS-286: AI Prompt Templates
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'plugins'))

from prompts import (PromptType, PromptTemplate, PromptLibrary,
                     PromptComposer, PromptOptimizer)


def test_prompt_template_rendering():
    """Test prompt template variable substitution"""
    print("\n📝 Testing Prompt Template Rendering...")
    
    template = PromptTemplate(
        id="greeting",
        name="Greeting Template",
        prompt_type=PromptType.CHAT,
        template_text="Hello, {name}! How are you, {name}?",
        variables=["name"],
        description="Simple greeting template"
    )
    
    # Test rendering
    rendered = template.render(name="Alice")
    assert rendered == "Hello, Alice! How are you, Alice?"
    print("  ✓ Template rendering works")
    
    # Test variable validation
    assert template.validate_variables({"name": "Bob"})
    assert not template.validate_variables({"other": "value"})
    print("  ✓ Variable validation works")


def test_prompt_library():
    """Test prompt template library"""
    print("\n📝 Testing Prompt Library...")
    
    library = PromptLibrary()
    
    # Check default templates loaded
    templates = library.list_templates()
    assert len(templates) > 0
    print(f"  ✓ Library initialized with {len(templates)} default templates")
    
    # Test template retrieval
    template = library.get_template("chat_basic")
    assert template is not None
    print("  ✓ Template retrieval works")
    
    # Test filtering by type
    chat_templates = library.list_templates(PromptType.CHAT)
    assert len(chat_templates) > 0
    print("  ✓ Template filtering by type works")
    
    # Test adding custom template
    custom = PromptTemplate(
        id="custom_template",
        name="Custom",
        prompt_type=PromptType.COMPLETION,
        template_text="Complete: {input}",
        variables=["input"],
        tags=["custom", "test"]
    )
    library.add_template(custom)
    assert library.get_template("custom_template") is not None
    print("  ✓ Custom template addition works")


def test_prompt_composer():
    """Test prompt composition"""
    print("\n📝 Testing Prompt Composer...")
    
    library = PromptLibrary()
    composer = PromptComposer(library)
    
    # Test single template composition
    prompt = composer.compose("chat_basic", input="Hello")
    assert "Hello" in prompt
    print("  ✓ Single template composition works")
    
    # Test system message addition
    with_system = composer.with_system_message(
        "You are a helpful assistant",
        "Answer my question"
    )
    assert "System:" in with_system
    assert "User:" in with_system
    print("  ✓ System message addition works")
    
    # Test context addition
    with_context = composer.with_context(
        "Context information",
        "Question"
    )
    assert "Context:" in with_context
    assert "Query:" in with_context
    print("  ✓ Context addition works")


def test_prompt_optimizer():
    """Test prompt optimization"""
    print("\n📝 Testing Prompt Optimizer...")
    
    base_prompt = "What is AI?"
    
    # Test clarity markers
    optimized = PromptOptimizer.add_clarity_markers(base_prompt)
    assert "REQUEST:" in optimized
    assert "INSTRUCTIONS:" in optimized
    print("  ✓ Clarity markers added")
    
    # Test constraint addition
    with_constraints = PromptOptimizer.add_constraints(
        base_prompt,
        ["Be concise", "Use technical terms"]
    )
    assert "Constraints:" in with_constraints
    print("  ✓ Constraints added")
    
    # Test output format specification
    with_format = PromptOptimizer.add_output_format(
        base_prompt,
        "JSON format"
    )
    assert "output format:" in with_format
    print("  ✓ Output format specification added")


def test_prompt_types():
    """Test all prompt type categories"""
    print("\n📝 Testing Prompt Types...")
    
    types = [
        PromptType.CHAT,
        PromptType.COMPLETION,
        PromptType.ANALYSIS,
        PromptType.GENERATION,
        PromptType.SUMMARIZATION,
        PromptType.CLASSIFICATION,
        PromptType.Q_AND_A,
    ]
    
    for prompt_type in types:
        template = PromptTemplate(
            id=f"test_{prompt_type.value}",
            name=f"Test {prompt_type.value}",
            prompt_type=prompt_type,
            template_text="Test template",
            variables=[]
        )
        assert template.prompt_type == prompt_type
    
    print(f"  ✓ All {len(types)} prompt types supported")


def test_prompt_composition_chain():
    """Test advanced prompt composition"""
    print("\n📝 Testing Advanced Composition...")
    
    library = PromptLibrary()
    composer = PromptComposer(library)
    
    # Add context to a template
    base = composer.compose("chat_basic", input="Tell me about Python")
    contextualized = composer.with_context(
        "Python is a programming language",
        base
    )
    optimized = PromptOptimizer.add_clarity_markers(contextualized)
    
    assert "Context:" in optimized
    assert "REQUEST:" in optimized
    assert "Python" in optimized
    print("  ✓ Advanced composition chain works")


def main():
    print("=" * 60)
    print("🧪 AAS-286: AI Prompt Templates Tests")
    print("=" * 60)
    
    try:
        test_prompt_template_rendering()
        test_prompt_library()
        test_prompt_composer()
        test_prompt_optimizer()
        test_prompt_types()
        test_prompt_composition_chain()
        
        print("\n" + "=" * 60)
        print("[OK] ALL PROMPT TEMPLATE TESTS PASSED!")
        print("=" * 60)
        return 0
    except Exception as e:
        print(f"\n[FAIL] TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
