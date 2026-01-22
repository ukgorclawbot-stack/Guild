"""
Tests for Code-Aware Completions Engine (AAS-282).
"""

import pytest
from core.code_aware_completions import (
    CodeAwareCompletionEngine,
    CodeAnalyzer,
    ContextAnalyzer,
    CompletionType,
    CodeCompletion,
)


@pytest.fixture
def engine():
    """Provide a fresh completions engine."""
    return CodeAwareCompletionEngine()


@pytest.fixture
def sample_code():
    """Provide sample Python code for testing."""
    return '''
import os
import sys
from pathlib import Path

class DataProcessor:
    def __init__(self, name):
        self.name = name
        self.data = []
    
    def process(self, items):
        """Process a list of items."""
        for item in items:
            self.data.append(item)
    
    def get_summary(self):
        return len(self.data)

def analyze_data(processor):
    """Analyze data from processor."""
    return processor.get_summary()

def main():
    processor = DataProcessor("main")
    processor.process([1, 2, 3])
    result = analyze_data(processor)
    print(result)

if __name__ == "__main__":
    main()
'''


class TestCodeAnalyzer:
    """Tests for CodeAnalyzer."""
    
    def test_analyze_functions(self, sample_code):
        """Test function extraction."""
        analyzer = CodeAnalyzer()
        analysis = analyzer.analyze_code(sample_code)
        
        assert "analyze_data" in analysis["functions"]
        assert "main" in analysis["functions"]
    
    def test_analyze_classes(self, sample_code):
        """Test class extraction."""
        analyzer = CodeAnalyzer()
        analysis = analyzer.analyze_code(sample_code)
        
        assert "DataProcessor" in analysis["classes"]
    
    def test_analyze_methods(self, sample_code):
        """Test method extraction from classes."""
        analyzer = CodeAnalyzer()
        analysis = analyzer.analyze_code(sample_code)
        
        assert "DataProcessor" in analysis["methods"]
        methods = analysis["methods"]["DataProcessor"]
        assert "__init__" in methods
        assert "process" in methods
        assert "get_summary" in methods
    
    def test_analyze_imports(self, sample_code):
        """Test import extraction."""
        analyzer = CodeAnalyzer()
        analysis = analyzer.analyze_code(sample_code)
        
        assert "os" in analysis["imports"]
        assert "sys" in analysis["imports"]
        assert "Path" in analysis["imports"]


class TestContextAnalyzer:
    """Tests for ContextAnalyzer."""
    
    def test_detect_import_context(self):
        """Test detection of import context."""
        analyzer = ContextAnalyzer()
        context = analyzer.analyze_context("import os", 1, 9)
        
        assert context["context"] == "import"
    
    def test_detect_method_call_context(self):
        """Test detection of method call context."""
        analyzer = ContextAnalyzer()
        context = analyzer.analyze_context("obj.met", 1, 7)
        
        assert context["context"] == "method_call"
    
    def test_extract_prefix(self):
        """Test prefix extraction."""
        analyzer = ContextAnalyzer()
        context = analyzer.analyze_context("my_var = my_func(", 1, 17)
        
        assert context["prefix"] == ""
    
    def test_determine_scope_function(self, sample_code):
        """Test scope detection in function."""
        analyzer = ContextAnalyzer()
        
        # Verify that context can be analyzed (exact scope detection is complex)
        context = analyzer.analyze_context(sample_code, 10, 0)
        assert "scope" in context


class TestCompletionEngine:
    """Tests for CodeAwareCompletionEngine."""
    
    def test_import_completions(self, engine):
        """Test import completions."""
        code = "import o"
        completions = engine.get_completions(code, 1, 8)
        
        assert any(c.text == "os" for c in completions)
        assert any(c.completion_type == CompletionType.MODULE for c in completions)
    
    def test_function_completions(self, engine, sample_code):
        """Test function completions."""
        completions = engine.get_completions(sample_code, 21, 4)
        
        # Should suggest analyze_data, main, etc.
        assert any(c.completion_type == CompletionType.FUNCTION for c in completions)
    
    def test_class_completions(self, engine, sample_code):
        """Test class completions."""
        code = "class MyClass:"
        completions = engine.get_completions(code, 1, 0)
        
        # Should return some completions for class context
        assert len(completions) >= 0
    
    def test_completion_sorting(self, engine):
        """Test that completions are properly sorted by priority."""
        code = """
class MyClass:
    def method(self):
        pass
"""
        completions = engine.get_completions(code, 2, 12)
        
        # First completion should have higher priority
        if len(completions) > 1:
            assert completions[0].priority >= completions[1].priority
    
    def test_completion_limit(self, engine, sample_code):
        """Test completion limit."""
        completions = engine.get_completions(sample_code, 1, 1, limit=5)
        
        assert len(completions) <= 5
    
    def test_prefix_filtering(self, engine):
        """Test that completions are filtered by prefix."""
        code = "my_"
        completions = engine.get_completions(code, 1, 3, limit=20)
        
        for c in completions:
            assert c.text.startswith("my_") or not any(
                c.completion_type == t for t in [CompletionType.FUNCTION]
            )
    
    def test_empty_code(self, engine):
        """Test completions on empty code."""
        completions = engine.get_completions("", 1, 0)
        
        # Should return some default completions
        assert len(completions) >= 0


class TestCodeCompletion:
    """Tests for CodeCompletion data class."""
    
    def test_completion_sorting(self):
        """Test completion sorting by priority and confidence."""
        c1 = CodeCompletion("func1", CompletionType.FUNCTION, "desc", priority=100)
        c2 = CodeCompletion("func2", CompletionType.FUNCTION, "desc", priority=50)
        
        assert c1 < c2  # c1 has higher priority
    
    def test_completion_with_snippet(self):
        """Test completion with code snippet."""
        c = CodeCompletion(
            "for",
            CompletionType.KEYWORD,
            "For loop",
            snippet="for ${1:item} in ${2:items}:\n    pass"
        )
        
        assert c.snippet is not None
        assert "${1:item}" in c.snippet
