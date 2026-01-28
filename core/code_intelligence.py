"""
Code Intelligence System for AAS-282: Implement Code-Aware Completions

This module provides comprehensive code analysis, understanding, and intelligent
completions for the AAS system, enabling it to understand its own codebase.
"""

import ast
import hashlib
from pathlib import Path
from typing import Dict, List, Optional, Any, Set, Tuple
from dataclasses import dataclass
from loguru import logger
import subprocess
import re

from core.knowledge_manager import KnowledgeManager
from core.config import AASConfig, load_config
from core.db_manager import DatabaseManager, get_db_manager


@dataclass
class CodeSymbol:
    """Represents a code symbol (function, class, variable, etc.)"""

    name: str
    symbol_type: str  # function, class, variable, method, property
    file_path: str
    line_number: int
    docstring: Optional[str] = None
    signature: Optional[str] = None
    parent_class: Optional[str] = None
    decorators: List[str] = None
    complexity: int = 0
    dependencies: List[str] = None

    def __post_init__(self):
        if self.decorators is None:
            self.decorators = []
        if self.dependencies is None:
            self.dependencies = []


@dataclass
class CodeFile:
    """Represents a code file with its metadata and symbols"""

    file_path: str
    language: str
    size_bytes: int
    line_count: int
    symbols: List[CodeSymbol]
    imports: List[str]
    last_modified: float
    git_hash: Optional[str] = None
    complexity_score: int = 0

    def __post_init__(self):
        if self.symbols is None:
            self.symbols = []
        if self.imports is None:
            self.imports = []


@dataclass
class WorkspaceContext:
    """Current workspace context for code-aware completions"""

    current_file: Optional[str] = None
    open_files: List[str] = None
    recent_changes: List[str] = None
    git_branch: Optional[str] = None
    git_status: Dict[str, str] = None
    cursor_position: Optional[Tuple[int, int]] = None  # (line, column)
    selected_text: Optional[str] = None

    def __post_init__(self):
        if self.open_files is None:
            self.open_files = []
        if self.recent_changes is None:
            self.recent_changes = []
        if self.git_status is None:
            self.git_status = {}


class CodeIntelligence:
    """
    Main Code Intelligence system that provides code-aware completions
    and codebase understanding for AAS.
    """

    def __init__(
        self,
        config: Optional[AASConfig] = None,
        db: Optional[DatabaseManager] = None,
        knowledge_manager: Optional[KnowledgeManager] = None,
    ):
        self.config = config or load_config()
        self.db = db or get_db_manager()
        self.knowledge_manager = knowledge_manager or KnowledgeManager(config, db)

        # Code analysis cache
        self._file_cache: Dict[str, CodeFile] = {}
        self._symbol_index: Dict[str, List[CodeSymbol]] = {}
        self._dependency_graph: Dict[str, Set[str]] = {}

        # Supported file extensions
        self.supported_extensions = {
            ".py": "python",
            ".js": "javascript",
            ".ts": "typescript",
            ".jsx": "javascript",
            ".tsx": "typescript",
            ".java": "java",
            ".cpp": "cpp",
            ".c": "c",
            ".h": "c",
            ".hpp": "cpp",
            ".cs": "csharp",
            ".go": "go",
            ".rs": "rust",
            ".php": "php",
            ".rb": "ruby",
            ".swift": "swift",
            ".kt": "kotlin",
            ".scala": "scala",
            ".md": "markdown",
            ".json": "json",
            ".yaml": "yaml",
            ".yml": "yaml",
            ".xml": "xml",
            ".html": "html",
            ".css": "css",
            ".sql": "sql",
        }

    def analyze_codebase(
        self, root_path: str = ".", force_refresh: bool = False
    ) -> Dict[str, Any]:
        """
        Analyze the entire codebase and build comprehensive understanding.
        """
        logger.info(f"Starting codebase analysis from: {root_path}")

        root_path = Path(root_path).resolve()
        analysis_results: Dict[str, Any] = {
            "total_files": 0,
            "analyzed_files": 0,
            "total_symbols": 0,
            "languages": {},
            "complexity_score": 0,
            "analysis_time": 0,
        }

        import time

        start_time = time.time()

        # Find all code files
        code_files = self._find_code_files(root_path)
        analysis_results["total_files"] = len(code_files)

        # Analyze each file
        for file_path in code_files:
            try:
                code_file = self._analyze_file(file_path, force_refresh)
                if code_file:
                    self._file_cache[str(file_path)] = code_file
                    analysis_results["analyzed_files"] += 1
                    analysis_results["total_symbols"] += len(code_file.symbols)
                    analysis_results["complexity_score"] += code_file.complexity_score

                    # Track language statistics
                    lang = code_file.language
                    if lang not in analysis_results["languages"]:
                        analysis_results["languages"][lang] = {"files": 0, "symbols": 0}
                    analysis_results["languages"][lang]["files"] += 1
                    analysis_results["languages"][lang]["symbols"] += len(
                        code_file.symbols
                    )

            except Exception as e:
                logger.warning(f"Failed to analyze {file_path}: {e}")

        # Build symbol index and dependency graph
        self._build_symbol_index()
        self._build_dependency_graph()

        # Index code knowledge in RAG system
        self._index_code_knowledge()

        analysis_results["analysis_time"] = time.time() - start_time
        logger.info(f"Codebase analysis complete: {analysis_results}")

        return analysis_results

    def _find_code_files(self, root_path: Path) -> List[Path]:
        """Find all code files in the given directory."""
        code_files = []

        # Directories to skip
        skip_dirs = {
            ".git",
            ".venv",
            "venv",
            "__pycache__",
            "node_modules",
            ".pytest_cache",
            ".mypy_cache",
            ".ruff_cache",
            "build",
            "dist",
            "target",
            "bin",
            "obj",
            ".idea",
            ".vscode",
            "artifacts",
            "logs",
            "temp",
            "tmp",
        }

        for file_path in root_path.rglob("*"):
            # Skip directories and non-files
            try:
                if not file_path.is_file():
                    continue
            except (OSError, PermissionError):
                # Skip files we can't access
                continue

            # Skip files in excluded directories
            if any(skip_dir in file_path.parts for skip_dir in skip_dirs):
                continue

            # Check if it's a supported code file
            if file_path.suffix.lower() in self.supported_extensions:
                code_files.append(file_path)

        return code_files

    def _analyze_file(
        self, file_path: Path, force_refresh: bool = False
    ) -> Optional[CodeFile]:
        """Analyze a single code file."""
        try:
            # Check if file is already cached and up-to-date
            file_key = str(file_path)
            if not force_refresh and file_key in self._file_cache:
                cached_file = self._file_cache[file_key]
                if cached_file.last_modified >= file_path.stat().st_mtime:
                    return cached_file

            # Read file content
            try:
                content = file_path.read_text(encoding="utf-8", errors="ignore")
            except Exception as e:
                logger.warning(f"Could not read {file_path}: {e}")
                return None

            # Get file metadata
            stat = file_path.stat()
            language = self.supported_extensions.get(
                file_path.suffix.lower(), "unknown"
            )

            # Analyze based on language
            symbols = []
            imports = []
            complexity_score = 0

            if language == "python":
                symbols, imports, complexity_score = self._analyze_python_file(
                    content, file_path
                )
            elif language in ["javascript", "typescript"]:
                symbols, imports, complexity_score = self._analyze_js_ts_file(
                    content, file_path
                )
            elif language == "markdown":
                symbols, imports, complexity_score = self._analyze_markdown_file(
                    content, file_path
                )
            else:
                # Basic analysis for other languages
                symbols, imports, complexity_score = self._analyze_generic_file(
                    content, file_path, language
                )

            # Get git information
            git_hash = self._get_git_hash(file_path)

            return CodeFile(
                file_path=str(file_path),
                language=language,
                size_bytes=stat.st_size,
                line_count=len(content.splitlines()),
                symbols=symbols,
                imports=imports,
                last_modified=stat.st_mtime,
                git_hash=git_hash,
                complexity_score=complexity_score,
            )

        except Exception as e:
            logger.error(f"Error analyzing file {file_path}: {e}")
            return None

    def _analyze_python_file(
        self, content: str, file_path: Path
    ) -> Tuple[List[CodeSymbol], List[str], int]:
        """Analyze Python file using AST."""
        symbols = []
        imports = []
        complexity_score = 0

        try:
            tree = ast.parse(content)

            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    # Function definition
                    symbol = CodeSymbol(
                        name=node.name,
                        symbol_type="function",
                        file_path=str(file_path),
                        line_number=node.lineno,
                        docstring=ast.get_docstring(node),
                        signature=self._get_function_signature(node),
                        decorators=[
                            d.id if isinstance(d, ast.Name) else str(d)
                            for d in node.decorator_list
                        ],
                        complexity=self._calculate_complexity(node),
                    )
                    symbols.append(symbol)
                    complexity_score += symbol.complexity

                elif isinstance(node, ast.ClassDef):
                    # Class definition
                    symbol = CodeSymbol(
                        name=node.name,
                        symbol_type="class",
                        file_path=str(file_path),
                        line_number=node.lineno,
                        docstring=ast.get_docstring(node),
                        decorators=[
                            d.id if isinstance(d, ast.Name) else str(d)
                            for d in node.decorator_list
                        ],
                        complexity=len(node.body),
                    )
                    symbols.append(symbol)

                    # Analyze class methods
                    for item in node.body:
                        if isinstance(item, ast.FunctionDef):
                            method_symbol = CodeSymbol(
                                name=item.name,
                                symbol_type="method",
                                file_path=str(file_path),
                                line_number=item.lineno,
                                docstring=ast.get_docstring(item),
                                signature=self._get_function_signature(item),
                                parent_class=node.name,
                                decorators=[
                                    d.id if isinstance(d, ast.Name) else str(d)
                                    for d in item.decorator_list
                                ],
                                complexity=self._calculate_complexity(item),
                            )
                            symbols.append(method_symbol)
                            complexity_score += method_symbol.complexity

                elif isinstance(node, (ast.Import, ast.ImportFrom)):
                    # Import statements
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            imports.append(alias.name)
                    else:  # ImportFrom
                        module = node.module or ""
                        for alias in node.names:
                            imports.append(f"{module}.{alias.name}")

        except SyntaxError as e:
            logger.warning(f"Syntax error in {file_path}: {e}")
        except Exception as e:
            logger.warning(f"Error parsing Python file {file_path}: {e}")

        return symbols, imports, complexity_score

    def _analyze_js_ts_file(
        self, content: str, file_path: Path
    ) -> Tuple[List[CodeSymbol], List[str], int]:
        """Basic analysis for JavaScript/TypeScript files."""
        symbols = []
        imports = []
        complexity_score = 0

        lines = content.splitlines()

        for i, line in enumerate(lines, 1):
            line = line.strip()

            # Function declarations
            if re.match(r"^\s*function\s+(\w+)", line):
                match = re.match(r"^\s*function\s+(\w+)", line)
                if match:
                    symbols.append(
                        CodeSymbol(
                            name=match.group(1),
                            symbol_type="function",
                            file_path=str(file_path),
                            line_number=i,
                            complexity=line.count("i")
                            + line.count("for")
                            + line.count("while")
                            + 1,
                        )
                    )

            # Class declarations
            elif re.match(r"^\s*class\s+(\w+)", line):
                match = re.match(r"^\s*class\s+(\w+)", line)
                if match:
                    symbols.append(
                        CodeSymbol(
                            name=match.group(1),
                            symbol_type="class",
                            file_path=str(file_path),
                            line_number=i,
                        )
                    )

            # Import statements
            elif "import" in line and ("from" in line or "require" in line):
                imports.append(line.strip())

        complexity_score = len(
            [
                line
                for line in lines
                if any(
                    keyword in line
                    for keyword in ["i", "for", "while", "switch", "catch"]
                )
            ]
        )

        return symbols, imports, complexity_score

    def _analyze_markdown_file(
        self, content: str, file_path: Path
    ) -> Tuple[List[CodeSymbol], List[str], int]:
        """Analyze Markdown files for documentation symbols."""
        symbols = []
        imports = []
        complexity_score = 0

        lines = content.splitlines()

        for i, line in enumerate(lines, 1):
            # Headers as symbols
            if line.startswith("#"):
                level = len(line) - len(line.lstrip("#"))
                title = line.lstrip("# ").strip()
                if title:
                    symbols.append(
                        CodeSymbol(
                            name=title,
                            symbol_type=f"header_h{level}",
                            file_path=str(file_path),
                            line_number=i,
                        )
                    )

        return symbols, imports, complexity_score

    def _analyze_generic_file(
        self, content: str, file_path: Path, language: str
    ) -> Tuple[List[CodeSymbol], List[str], int]:
        """Generic analysis for unsupported languages."""
        symbols = []
        imports = []

        # Basic line-based analysis
        lines = content.splitlines()
        complexity_score = len(
            [
                line
                for line in lines
                if any(
                    keyword in line.lower()
                    for keyword in ["i", "for", "while", "function", "class"]
                )
            ]
        )

        return symbols, imports, complexity_score

    def _get_function_signature(self, node: ast.FunctionDef) -> str:
        """Extract function signature from AST node."""
        try:
            args = []
            for arg in node.args.args:
                args.append(arg.arg)
            return f"{node.name}({', '.join(args)})"
        except Exception:
            return node.name

    def _calculate_complexity(self, node: ast.AST) -> int:
        """Calculate cyclomatic complexity of an AST node."""
        complexity = 1  # Base complexity

        for child in ast.walk(node):
            if isinstance(
                child,
                (
                    ast.If,
                    ast.While,
                    ast.For,
                    ast.AsyncFor,
                    ast.ExceptHandler,
                    ast.With,
                    ast.AsyncWith,
                ),
            ):
                complexity += 1
            elif isinstance(child, ast.BoolOp):
                complexity += len(child.values) - 1

        return complexity

    def _get_git_hash(self, file_path: Path) -> Optional[str]:
        """Get git hash for a file."""
        try:
            result = subprocess.run(
                ["git", "log", "-1", "--format=%H", str(file_path)],
                capture_output=True,
                text=True,
                cwd=file_path.parent,
            )
            if result.returncode == 0:
                return result.stdout.strip()
        except Exception:
            pass
        return None

    def _build_symbol_index(self):
        """Build searchable index of all symbols."""
        self._symbol_index.clear()

        for code_file in self._file_cache.values():
            for symbol in code_file.symbols:
                if symbol.name not in self._symbol_index:
                    self._symbol_index[symbol.name] = []
                self._symbol_index[symbol.name].append(symbol)

    def _build_dependency_graph(self):
        """Build dependency graph between files."""
        self._dependency_graph.clear()

        for file_path, code_file in self._file_cache.items():
            deps = set()
            for import_stmt in code_file.imports:
                # Try to resolve import to actual file
                resolved_file = self._resolve_import(import_stmt, file_path)
                if resolved_file:
                    deps.add(resolved_file)
            self._dependency_graph[file_path] = deps

    def _resolve_import(self, import_stmt: str, current_file: str) -> Optional[str]:
        """Try to resolve an import statement to an actual file."""
        # This is a simplified implementation
        # In practice, this would need to handle various import patterns

        # For Python relative imports
        if import_stmt.startswith("."):
            # Handle relative imports (simplified)
            return None

        # For absolute imports, try to find in the codebase
        for file_path in self._file_cache.keys():
            if import_stmt in file_path or Path(file_path).stem in import_stmt:
                return file_path

        return None

    def _index_code_knowledge(self):
        """Index code knowledge in the RAG system."""
        logger.info("Indexing code knowledge in RAG system...")

        for file_path, code_file in self._file_cache.items():
            # Create document content for the file
            content_parts = [
                f"File: {file_path}",
                f"Language: {code_file.language}",
                f"Lines: {code_file.line_count}",
                f"Complexity: {code_file.complexity_score}",
                "",
            ]

            if code_file.imports:
                content_parts.append("Imports:")
                content_parts.extend(
                    [f"  - {imp}" for imp in code_file.imports[:10]]
                )  # Limit imports
                content_parts.append("")

            if code_file.symbols:
                content_parts.append("Symbols:")
                for symbol in code_file.symbols[:20]:  # Limit symbols
                    symbol_desc = f"  - {symbol.symbol_type} {symbol.name}"
                    if symbol.signature:
                        symbol_desc += f": {symbol.signature}"
                    if symbol.docstring:
                        symbol_desc += f" - {symbol.docstring[:100]}..."
                    content_parts.append(symbol_desc)

            content = "\n".join(content_parts)

            # Index in RAG system
            try:
                self.knowledge_manager.ingest_document(
                    content=content,
                    doc_id=f"code_file_{hashlib.md5(file_path.encode()).hexdigest()}",
                    doc_type="code_file",
                    metadata={
                        "file_path": file_path,
                        "language": code_file.language,
                        "symbol_count": len(code_file.symbols),
                        "complexity": code_file.complexity_score,
                        "last_modified": code_file.last_modified,
                    },
                )
            except Exception as e:
                logger.warning(f"Failed to index code file {file_path}: {e}")

    def get_workspace_context(self) -> WorkspaceContext:
        """Get current workspace context."""
        context = WorkspaceContext()

        try:
            # Get git information
            result = subprocess.run(
                ["git", "branch", "--show-current"], capture_output=True, text=True
            )
            if result.returncode == 0:
                context.git_branch = result.stdout.strip()

            # Get git status
            result = subprocess.run(
                ["git", "status", "--porcelain"], capture_output=True, text=True
            )
            if result.returncode == 0:
                for line in result.stdout.splitlines():
                    if line.strip():
                        status = line[:2].strip()
                        file_path = line[3:].strip()
                        context.git_status[file_path] = status
                        if status in ["M", "A", "D"]:  # Modified, Added, Deleted
                            context.recent_changes.append(file_path)

        except Exception as e:
            logger.warning(f"Failed to get git context: {e}")

        return context

    def get_code_completions(
        self, query: str, context: Optional[WorkspaceContext] = None, limit: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Get intelligent code completions based on query and context.
        """
        logger.info(f"Getting code completions for: {query[:50]}...")

        if context is None:
            context = self.get_workspace_context()

        # Use RAG system to find relevant code
        rag_results = self.knowledge_manager.semantic_search(
            query, limit=limit * 2, node_type="code_file_chunk", min_similarity=0.1
        )

        completions = []
        for result in rag_results[:limit]:
            metadata = result.get("metadata", {})
            completion = {
                "content": result["content"],
                "file_path": metadata.get("file_path", "unknown"),
                "language": metadata.get("language", "unknown"),
                "similarity": result["similarity"],
                "symbol_count": metadata.get("symbol_count", 0),
                "complexity": metadata.get("complexity", 0),
                "completion_type": "code_reference",
            }
            completions.append(completion)

        # Add symbol-based completions
        symbol_completions = self._get_symbol_completions(query, limit)
        completions.extend(symbol_completions)

        # Sort by relevance
        completions.sort(key=lambda x: x.get("similarity", 0), reverse=True)

        return completions[:limit]

    def _get_symbol_completions(self, query: str, limit: int) -> List[Dict[str, Any]]:
        """Get completions based on symbol matching."""
        completions = []
        query_lower = query.lower()

        for symbol_name, symbols in self._symbol_index.items():
            if query_lower in symbol_name.lower():
                for symbol in symbols[:2]:  # Limit per symbol name
                    completion = {
                        "content": f"{symbol.symbol_type} {symbol.name}",
                        "file_path": symbol.file_path,
                        "line_number": symbol.line_number,
                        "symbol_type": symbol.symbol_type,
                        "signature": symbol.signature,
                        "docstring": symbol.docstring,
                        "completion_type": "symbol_match",
                        "similarity": self._calculate_string_similarity(
                            query_lower, symbol_name.lower()
                        ),
                    }
                    completions.append(completion)

        return completions

    def _calculate_string_similarity(self, s1: str, s2: str) -> float:
        """Calculate simple string similarity."""
        if s1 == s2:
            return 1.0
        if s1 in s2 or s2 in s1:
            return 0.8

        # Simple character overlap
        common_chars = set(s1) & set(s2)
        total_chars = set(s1) | set(s2)

        if not total_chars:
            return 0.0

        return len(common_chars) / len(total_chars)

    def get_codebase_summary(self) -> Dict[str, Any]:
        """Get comprehensive summary of the codebase."""
        total_files = len(self._file_cache)
        total_symbols = sum(len(cf.symbols) for cf in self._file_cache.values())
        total_complexity = sum(cf.complexity_score for cf in self._file_cache.values())

        # Language breakdown
        languages = {}
        for code_file in self._file_cache.values():
            lang = code_file.language
            if lang not in languages:
                languages[lang] = {"files": 0, "symbols": 0, "complexity": 0}
            languages[lang]["files"] += 1
            languages[lang]["symbols"] += len(code_file.symbols)
            languages[lang]["complexity"] += code_file.complexity_score

        # Top symbols by type
        symbol_types = {}
        for code_file in self._file_cache.values():
            for symbol in code_file.symbols:
                if symbol.symbol_type not in symbol_types:
                    symbol_types[symbol.symbol_type] = 0
                symbol_types[symbol.symbol_type] += 1

        return {
            "total_files": total_files,
            "total_symbols": total_symbols,
            "total_complexity": total_complexity,
            "average_complexity_per_file": total_complexity / max(total_files, 1),
            "languages": languages,
            "symbol_types": symbol_types,
            "dependency_graph_size": len(self._dependency_graph),
            "indexed_files": len(
                [cf for cf in self._file_cache.values() if cf.symbols]
            ),
        }

    def search_code(
        self,
        query: str,
        file_type: Optional[str] = None,
        symbol_type: Optional[str] = None,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """Search code with various filters."""
        results = []

        # Search in symbols
        for symbol_name, symbols in self._symbol_index.items():
            if query.lower() in symbol_name.lower():
                for symbol in symbols:
                    if symbol_type and symbol.symbol_type != symbol_type:
                        continue

                    code_file = self._file_cache.get(symbol.file_path)
                    if file_type and code_file and code_file.language != file_type:
                        continue

                    results.append(
                        {
                            "type": "symbol",
                            "name": symbol.name,
                            "symbol_type": symbol.symbol_type,
                            "file_path": symbol.file_path,
                            "line_number": symbol.line_number,
                            "signature": symbol.signature,
                            "docstring": symbol.docstring,
                            "parent_class": symbol.parent_class,
                            "language": code_file.language if code_file else "unknown",
                        }
                    )

        # Search in file paths
        for file_path, code_file in self._file_cache.items():
            if query.lower() in file_path.lower():
                if file_type and code_file.language != file_type:
                    continue

                results.append(
                    {
                        "type": "file",
                        "file_path": file_path,
                        "language": code_file.language,
                        "symbol_count": len(code_file.symbols),
                        "complexity": code_file.complexity_score,
                        "line_count": code_file.line_count,
                    }
                )

        return results[:limit]

