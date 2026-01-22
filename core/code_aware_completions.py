"""
Code-Aware Completions Engine (AAS-282)

Provides intelligent code completions that understand syntax, context,
and project structure for enhanced developer productivity.
"""

from typing import List, Dict, Optional, Set, Any
from dataclasses import dataclass
from enum import Enum
import ast
import re
from loguru import logger


class CompletionType(Enum):
    """Types of code completions."""

    FUNCTION = "function"
    CLASS = "class"
    VARIABLE = "variable"
    MODULE = "module"
    KEYWORD = "keyword"
    IMPORT = "import"
    METHOD = "method"
    PROPERTY = "property"
    CONSTANT = "constant"


@dataclass
class CodeCompletion:
    """Represents a single code completion suggestion."""

    text: str
    completion_type: CompletionType
    description: str
    documentation: Optional[str] = None
    confidence: float = 0.8
    priority: int = 0
    snippet: Optional[str] = None

    def __lt__(self, other):
        """Sort by priority (descending) then confidence."""
        if self.priority != other.priority:
            return self.priority > other.priority
        return self.confidence > other.confidence


class CodeAnalyzer:
    """Analyzes Python code for extraction of symbols and structure."""

    def __init__(self):
        self.functions: Set[str] = set()
        self.classes: Set[str] = set()
        self.variables: Set[str] = set()
        self.modules: Set[str] = set()
        self.imports: Dict[str, str] = {}  # {name: source}
        self.methods: Dict[str, List[str]] = {}  # {class_name: [methods]}

    def analyze_code(self, code: str) -> Dict[str, Any]:
        """
        Analyze Python code and extract symbols.

        Args:
            code: Python source code string

        Returns:
            Dict with extracted symbols and metadata
        """
        try:
            tree = ast.parse(code)
        except SyntaxError as e:
            logger.warning(f"Syntax error analyzing code: {e}")
            return self._empty_analysis()

        self._walk_ast(tree)

        return {
            "functions": self.functions,
            "classes": self.classes,
            "variables": self.variables,
            "modules": self.modules,
            "imports": self.imports,
            "methods": self.methods,
        }

    def _walk_ast(self, node):
        """Recursively walk AST and extract symbols."""
        for child in ast.walk(node):
            if isinstance(child, ast.FunctionDef):
                self.functions.add(child.name)
            elif isinstance(child, ast.ClassDef):
                self.classes.add(child.name)
                # Extract methods from class
                methods = [n.name for n in child.body if isinstance(n, ast.FunctionDef)]
                self.methods[child.name] = methods
            elif isinstance(child, ast.Assign):
                for target in child.targets:
                    if isinstance(target, ast.Name):
                        self.variables.add(target.id)
            elif isinstance(child, ast.Import):
                for alias in child.names:
                    name = alias.asname or alias.name
                    self.imports[name] = alias.name
            elif isinstance(child, ast.ImportFrom):
                module = child.module or ""
                for alias in child.names:
                    name = alias.asname or alias.name
                    self.imports[name] = f"{module}.{alias.name}"

    def _empty_analysis(self) -> Dict[str, Any]:
        """Return empty analysis result."""
        return {
            "functions": set(),
            "classes": set(),
            "variables": set(),
            "modules": set(),
            "imports": {},
            "methods": {},
        }


class ContextAnalyzer:
    """Analyzes the current typing context for relevant completions."""

    def __init__(self):
        self.keyword_patterns = {
            "function_de": r"^\s*def\s+\w+\s*\($",
            "class_de": r"^\s*class\s+\w+\s*[\(:]?$",
            "import": r"^\s*(?:from|import)\s+",
            "decorator": r"^\s*@",
            "assignment": r"^\s*\w+\s*=\s*$",
            "method_call": r"\.\s*\w*$",
            "function_call": r"\(\s*\w*$",
        }

    def analyze_context(self, code: str, line_num: int, col_num: int) -> Dict[str, Any]:
        """
        Analyze the typing context at a specific location.

        Args:
            code: Full source code
            line_num: Line number (1-indexed)
            col_num: Column number (0-indexed)

        Returns:
            Dict with context info
        """
        lines = code.split("\n")
        if line_num > len(lines):
            return {"context": "unknown", "scope": "global"}

        current_line = lines[line_num - 1][:col_num]

        # Determine context
        context = self._detect_context(current_line)

        # Determine scope (function, class, module)
        scope = self._determine_scope(lines, line_num)

        # Get prefix for filtering
        prefix = self._extract_prefix(current_line)

        return {
            "context": context,
            "scope": scope,
            "prefix": prefix,
            "line": current_line,
        }

    def _detect_context(self, line: str) -> str:
        """Detect the typing context."""
        for context, pattern in self.keyword_patterns.items():
            if re.search(pattern, line):
                return context
        return "expression"

    def _determine_scope(self, lines: List[str], current_line: int) -> str:
        """Determine the scope (module, class, function)."""
        indent_level = len(lines[current_line - 1]) - len(
            lines[current_line - 1].lstrip()
        )

        # Look backwards for the defining context
        for i in range(current_line - 2, -1, -1):
            line = lines[i]
            if not line.strip():
                continue

            line_indent = len(line) - len(line.lstrip())
            if line_indent >= indent_level:
                continue

            if re.match(r"^\s*def\s+", line):
                return "function"
            elif re.match(r"^\s*class\s+", line):
                return "class"

        return "module"

    def _extract_prefix(self, line: str) -> str:
        """Extract the word prefix being typed."""
        # Match trailing word characters or dots
        match = re.search(r"[\w.]*$", line)
        return match.group() if match else ""


class CodeAwareCompletionEngine:
    """
    Main engine for code-aware completions.

    Combines code analysis, context detection, and knowledge
    to provide intelligent completion suggestions.
    """

    def __init__(self, workspace_path: Optional[str] = None):
        self.workspace_path = workspace_path
        self.analyzer = CodeAnalyzer()
        self.context_analyzer = ContextAnalyzer()

        # Built-in Python completions
        self.builtin_completions = self._load_builtins()

        # Cache of analyzed files
        self.symbol_cache: Dict[str, Dict[str, Any]] = {}

        logger.info("🔤 Code-Aware Completions Engine initialized")

    def get_completions(
        self,
        code: str,
        line_num: int,
        col_num: int,
        file_path: Optional[str] = None,
        limit: int = 10,
    ) -> List[CodeCompletion]:
        """
        Get code-aware completions for a specific location.

        Args:
            code: Full source code
            line_num: Line number (1-indexed)
            col_num: Column number (0-indexed)
            file_path: Optional file path for context
            limit: Maximum number of completions to return

        Returns:
            List of sorted CodeCompletion objects
        """
        # Analyze current code context
        analysis = self.analyzer.analyze_code(code)
        context = self.context_analyzer.analyze_context(code, line_num, col_num)

        completions = []

        # Get completions based on context
        if context["context"] == "import":
            completions = self._get_import_completions(context["prefix"], analysis)
        elif context["context"] == "method_call":
            completions = self._get_method_completions(
                context["prefix"], context["scope"], analysis
            )
        elif context["context"] == "function_call":
            completions = self._get_function_completions(
                context["prefix"], context["scope"], analysis
            )
        elif context["context"] == "decorator":
            completions = self._get_decorator_completions(context["prefix"])
        elif context["context"] == "class_de":
            completions = self._get_class_completions(context["prefix"])
        elif context["context"] == "function_de":
            completions = self._get_function_signature_completions(context["prefix"])
        else:
            # General expression context
            completions = self._get_general_completions(context["prefix"], analysis)

        # Filter by prefix and limit
        prefix = context["prefix"]
        filtered = [c for c in completions if c.text.startswith(prefix)]
        sorted_completions = sorted(filtered)

        return sorted_completions[:limit]

    def _get_import_completions(
        self, prefix: str, analysis: Dict[str, Any]
    ) -> List[CodeCompletion]:
        """Get import statement completions."""
        completions = []

        # Common stdlib modules
        stdlib_modules = [
            "os",
            "sys",
            "re",
            "json",
            "math",
            "random",
            "datetime",
            "time",
            "collections",
            "itertools",
            "functools",
            "pathlib",
            "io",
            "pickle",
            "csv",
            "sqlite3",
            "asyncio",
            "threading",
            "logging",
        ]

        for module in stdlib_modules:
            if module.startswith(prefix):
                completions.append(
                    CodeCompletion(
                        text=module,
                        completion_type=CompletionType.MODULE,
                        description=f"Standard library module: {module}",
                        priority=100,
                    )
                )

        # Local imports from analysis
        for imported_name in analysis["imports"].keys():
            if imported_name.startswith(prefix):
                completions.append(
                    CodeCompletion(
                        text=imported_name,
                        completion_type=CompletionType.IMPORT,
                        description=f"Imported: {analysis['imports'][imported_name]}",
                        priority=80,
                    )
                )

        return completions

    def _get_method_completions(
        self, prefix: str, scope: str, analysis: Dict[str, Any]
    ) -> List[CodeCompletion]:
        """Get method/attribute completions."""
        completions = []

        # Object methods and built-in attributes
        builtin_methods = [
            "__init__",
            "__str__",
            "__repr__",
            "__len__",
            "__getitem__",
            "__setitem__",
            "__iter__",
            "__next__",
            "__enter__",
            "__exit__",
            "append",
            "extend",
            "pop",
            "insert",
            "remove",
            "clear",
            "sort",
            "reverse",
        ]

        for method in builtin_methods:
            if method.startswith(prefix):
                completions.append(
                    CodeCompletion(
                        text=method,
                        completion_type=CompletionType.METHOD,
                        description=f"Built-in method: {method}",
                        priority=50,
                    )
                )

        # Analyzed methods from classes
        for class_name, methods in analysis["methods"].items():
            for method in methods:
                if method.startswith(prefix):
                    completions.append(
                        CodeCompletion(
                            text=method,
                            completion_type=CompletionType.METHOD,
                            description=f"Method of {class_name}",
                            priority=70,
                        )
                    )

        return completions

    def _get_function_completions(
        self, prefix: str, scope: str, analysis: Dict[str, Any]
    ) -> List[CodeCompletion]:
        """Get function call completions."""
        completions = []

        # Analyzed functions
        for func in analysis["functions"]:
            if func.startswith(prefix):
                completions.append(
                    CodeCompletion(
                        text=func,
                        completion_type=CompletionType.FUNCTION,
                        description=f"Function: {func}",
                        priority=70,
                    )
                )

        # Built-in functions
        builtin_functions = [
            "print",
            "len",
            "range",
            "enumerate",
            "zip",
            "map",
            "filter",
            "sum",
            "max",
            "min",
            "sorted",
            "reversed",
            "all",
            "any",
            "open",
            "input",
            "eval",
            "exec",
        ]

        for func in builtin_functions:
            if func.startswith(prefix):
                completions.append(
                    CodeCompletion(
                        text=func,
                        completion_type=CompletionType.FUNCTION,
                        description=f"Built-in function: {func}",
                        priority=50,
                    )
                )

        return completions

    def _get_decorator_completions(self, prefix: str) -> List[CodeCompletion]:
        """Get decorator completions."""
        decorators = [
            "property",
            "staticmethod",
            "classmethod",
            "abstractmethod",
            "lru_cache",
            "wraps",
        ]

        return [
            CodeCompletion(
                text=dec,
                completion_type=CompletionType.KEYWORD,
                description=f"Decorator: {dec}",
                priority=90,
            )
            for dec in decorators
            if dec.startswith(prefix)
        ]

    def _get_class_completions(self, prefix: str) -> List[CodeCompletion]:
        """Get class definition suggestions."""
        completions = []

        # Common base classes
        base_classes = [
            "Exception",
            "object",
            "ABC",
            "Enum",
        ]

        for base in base_classes:
            if base.startswith(prefix):
                completions.append(
                    CodeCompletion(
                        text=base,
                        completion_type=CompletionType.CLASS,
                        description=f"Base class: {base}",
                        priority=80,
                    )
                )

        return completions

    def _get_function_signature_completions(self, prefix: str) -> List[CodeCompletion]:
        """Get function parameter suggestions."""
        # Common parameter patterns
        params = ["sel", "args", "kwargs", "callback", "handler"]

        return [
            CodeCompletion(
                text=param,
                completion_type=CompletionType.VARIABLE,
                description=f"Common parameter: {param}",
                priority=60,
            )
            for param in params
            if param.startswith(prefix)
        ]

    def _get_general_completions(
        self, prefix: str, analysis: Dict[str, Any]
    ) -> List[CodeCompletion]:
        """Get general symbol completions."""
        completions = []

        # Variables
        for var in analysis["variables"]:
            if var.startswith(prefix):
                completions.append(
                    CodeCompletion(
                        text=var,
                        completion_type=CompletionType.VARIABLE,
                        description=f"Variable: {var}",
                        priority=60,
                    )
                )

        # Functions
        for func in analysis["functions"]:
            if func.startswith(prefix):
                completions.append(
                    CodeCompletion(
                        text=func,
                        completion_type=CompletionType.FUNCTION,
                        description=f"Function: {func}",
                        priority=70,
                    )
                )

        # Classes
        for cls in analysis["classes"]:
            if cls.startswith(prefix):
                completions.append(
                    CodeCompletion(
                        text=cls,
                        completion_type=CompletionType.CLASS,
                        description=f"Class: {cls}",
                        priority=75,
                    )
                )

        return completions

    def _load_builtins(self) -> List[str]:
        """Load Python built-in names."""
        return [
            "True",
            "False",
            "None",
            "print",
            "len",
            "range",
            "str",
            "int",
            "float",
            "list",
            "dict",
            "set",
            "tuple",
            "bool",
            "Exception",
            "ValueError",
            "TypeError",
        ]
