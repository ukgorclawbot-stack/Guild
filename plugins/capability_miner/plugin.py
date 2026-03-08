from __future__ import annotations

import ast
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set


DEFAULT_REPOS = [
    "AaroneousAutomationSuite",
    "Guild",
    "Library",
    "Merlin",
    "Maelstrom",
    "MyFortress",
    "Workbench",
    "AndroidApp",
]

FEDERATION_UTILITY_PATTERNS = [
    "validate",
    "summarize",
    "aggregate",
    "telemetry",
    "export",
    "share",
    "status",
    "health",
    "publish",
    "siphon",
    "orchestrate",
    "automate",
    "policy",
]

VENDORED_PATH_MARKERS = [
    "node_modules",
    ".venv",
    "venv",
    "site-packages",
    "wizSDK",
    "Deimos-Wizard101",
    "WizGallery",
]


@dataclass
class FunctionCandidate:
    repo: str
    file_path: str
    function_name: str
    signature: str
    line_number: int
    private: bool
    decorated: bool
    docstring_present: bool
    reference_count: int
    complexity: int
    derived_capability: str
    score: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "repo": self.repo,
            "file_path": self.file_path,
            "function_name": self.function_name,
            "signature": self.signature,
            "line_number": self.line_number,
            "private": self.private,
            "decorated": self.decorated,
            "docstring_present": self.docstring_present,
            "reference_count": self.reference_count,
            "complexity": self.complexity,
            "derived_capability": self.derived_capability,
            "score": round(self.score, 4),
        }


class CapabilityMinerPlugin:
    id = "capability_miner"
    version = "0.1.0"
    capabilities = [
        "capability.miner.scan",
        "capability.miner.suggest",
        "capability.miner.publish_catalog",
        "capability.miner.health",
    ]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub
        self.workspace_root = self._resolve_workspace_root()

    def commands(self) -> Dict[str, Any]:
        return {
            "capability.miner.scan": self.scan,
            "capability.miner.suggest": self.suggest,
            "capability.miner.publish_catalog": self.publish_catalog,
            "capability.miner.health": self.health,
        }

    def health(self) -> Dict[str, Any]:
        return {
            "ok": True,
            "plugin": self.id,
            "version": self.version,
            "workspace_root": str(self.workspace_root),
        }

    def scan(
        self,
        repos: Optional[List[str]] = None,
        include_private: bool = False,
        max_results: int = 500,
    ) -> Dict[str, Any]:
        repo_roots = self._resolve_repo_roots(repos)
        known_capabilities = self._known_capabilities()
        text_index = self._build_reference_index(repo_roots)

        candidates: List[FunctionCandidate] = []
        scanned_files = 0
        for repo_name, repo_root in repo_roots:
            for py_file in self._iter_python_files(repo_root):
                scanned_files += 1
                source = self._read_text(py_file)
                if not source:
                    continue
                try:
                    tree = ast.parse(source)
                except SyntaxError:
                    continue

                for node in ast.walk(tree):
                    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        continue
                    if node.name.startswith("__") and node.name.endswith("__"):
                        continue

                    private = node.name.startswith("_")
                    if private and not include_private:
                        continue

                    derived = self._derive_capability(repo_name, node.name)
                    if derived in known_capabilities:
                        continue

                    ref_count = self._reference_count(text_index, node.name)
                    if ref_count > 3:
                        # Heuristic: heavily used functions are likely already intentionally local/public.
                        continue

                    complexity = self._complexity(node)
                    score = self._score_candidate(
                        reference_count=ref_count,
                        complexity=complexity,
                        private=private,
                        decorated=bool(node.decorator_list),
                        has_docstring=bool(ast.get_docstring(node)),
                        function_name=node.name,
                    )

                    candidate = FunctionCandidate(
                        repo=repo_name,
                        file_path=str(py_file.relative_to(self.workspace_root)),
                        function_name=node.name,
                        signature=self._signature(node),
                        line_number=node.lineno,
                        private=private,
                        decorated=bool(node.decorator_list),
                        docstring_present=bool(ast.get_docstring(node)),
                        reference_count=ref_count,
                        complexity=complexity,
                        derived_capability=derived,
                        score=score,
                    )
                    candidates.append(candidate)

        candidates.sort(key=lambda item: item.score, reverse=True)
        candidates = candidates[: max(1, int(max_results))]

        return {
            "ok": True,
            "workspace": str(self.workspace_root),
            "repos": [name for name, _ in repo_roots],
            "scanned_files": scanned_files,
            "candidate_count": len(candidates),
            "candidates": [c.to_dict() for c in candidates],
        }

    def suggest(
        self,
        repos: Optional[List[str]] = None,
        limit: int = 50,
        include_private: bool = False,
    ) -> Dict[str, Any]:
        scan_result = self.scan(
            repos=repos,
            include_private=include_private,
            max_results=max(1, int(limit)) * 3,
        )
        if not scan_result.get("ok"):
            return scan_result

        candidates = scan_result.get("candidates", [])
        picked = candidates[: max(1, int(limit))]
        proposals = [self._proposal_from_candidate(c) for c in picked]

        return {
            "ok": True,
            "proposal_count": len(proposals),
            "proposals": proposals,
            "source_candidate_count": len(candidates),
        }

    def publish_catalog(
        self,
        repos: Optional[List[str]] = None,
        limit: int = 100,
        output_path: Optional[str] = None,
        register_tools: bool = True,
    ) -> Dict[str, Any]:
        suggestion = self.suggest(repos=repos, limit=limit)
        if not suggestion.get("ok"):
            return suggestion

        proposals = suggestion.get("proposals", [])
        catalog = {
            "schema": "aas.capability-miner.catalog.v1",
            "generated_at_utc": self._utc_now(),
            "workspace_root": str(self.workspace_root),
            "proposal_count": len(proposals),
            "proposals": proposals,
        }

        target = self._resolve_output_path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(catalog, indent=2), encoding="utf-8")

        registered = 0
        if register_tools and self.hub and hasattr(self.hub, "tool_catalog"):
            catalog_service = self.hub.tool_catalog
            for proposal in proposals:
                tool_id = proposal.get("derived_capability")
                if not tool_id:
                    continue
                catalog_service.add_tool(
                    tool_id=tool_id,
                    name=proposal.get("function_name") or tool_id,
                    owner=proposal.get("repo") or "unknown",
                    status="proposed",
                    metadata=proposal,
                )
                registered += 1

        digest = hashlib.sha256(json.dumps(proposals, sort_keys=True).encode()).hexdigest()
        return {
            "ok": True,
            "catalog_path": str(target),
            "proposal_count": len(proposals),
            "tool_proposals_registered": registered,
            "digest": digest,
        }

    def _resolve_workspace_root(self) -> Path:
        env_root = Path.cwd()
        if self.hub and hasattr(self.hub, "workspace"):
            try:
                root = getattr(self.hub.workspace, "workspace_root", None)
                if root:
                    env_root = Path(root)
            except Exception:
                pass

        # Normalize to the outer workspace if we are under AaroneousAutomationSuite.
        if env_root.name == "AaroneousAutomationSuite" and env_root.parent.exists():
            return env_root.parent
        return env_root

    def _resolve_repo_roots(self, repos: Optional[List[str]]) -> List[tuple[str, Path]]:
        requested = repos or DEFAULT_REPOS
        roots: List[tuple[str, Path]] = []
        for repo in requested:
            repo_name = str(repo).strip()
            if not repo_name:
                continue
            if repo_name == "AaroneousAutomationSuite":
                candidate = self.workspace_root / "AaroneousAutomationSuite"
            else:
                candidate = self.workspace_root / repo_name
            if candidate.exists() and candidate.is_dir():
                roots.append((repo_name, candidate))
        if not roots:
            roots.append(("AaroneousAutomationSuite", self.workspace_root / "AaroneousAutomationSuite"))
        return roots

    def _iter_python_files(self, repo_root: Path) -> Iterable[Path]:
        skip_dirs = {
            ".git",
            "node_modules",
            "__pycache__",
            ".venv",
            "venv",
            "artifacts",
            "bin",
            "obj",
            "_tmp",
            "_archive",
            ".pytest_cache",
            "worktrees",
        }
        for path in repo_root.rglob("*.py"):
            if any(part in skip_dirs for part in path.parts):
                continue
            # Filter vendored/embedded library code
            if any(marker in str(path) for marker in VENDORED_PATH_MARKERS):
                continue
            yield path

    def _read_text(self, file_path: Path) -> str:
        try:
            return file_path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            return ""

    def _known_capabilities(self) -> Set[str]:
        capabilities: Set[str] = set()

        if self.hub and hasattr(self.hub, "plugin_manager"):
            try:
                self.hub.plugin_manager.ensure_discovered()
                summary = self.hub.plugin_manager.capabilities.summary()
                for capability_name in summary.keys():
                    capabilities.add(str(capability_name))
            except Exception:
                pass

        # Also load from manifests directly for offline use.
        plugins_root = self.workspace_root / "AaroneousAutomationSuite" / "plugins"
        if plugins_root.exists():
            for manifest_path in plugins_root.rglob("aas-plugin.json"):
                text = self._read_text(manifest_path)
                if not text:
                    continue
                try:
                    payload = json.loads(text)
                except json.JSONDecodeError:
                    continue
                for cap in payload.get("capabilities", []) or []:
                    if isinstance(cap, dict) and cap.get("name"):
                        capabilities.add(str(cap["name"]))
                    elif isinstance(cap, str):
                        capabilities.add(cap)

        # Load Library federation contracts to avoid re-proposing federation capabilities
        library_contracts = self.workspace_root / "AaroneousAutomationSuite" / "Library" / "contracts"
        if library_contracts.exists():
            for schema_path in library_contracts.rglob("*.schema.json"):
                text = self._read_text(schema_path)
                if not text:
                    continue
                try:
                    schema = json.loads(text)
                    # Extract capability hints from schema titles/IDs
                    if "$id" in schema:
                        capabilities.add(str(schema["$id"]))
                    if "title" in schema:
                        capabilities.add(str(schema["title"]))
                except json.JSONDecodeError:
                    continue
        return capabilities

    def _build_reference_index(self, repo_roots: List[tuple[str, Path]]) -> Dict[str, int]:
        index: Dict[str, int] = {}
        for _, root in repo_roots:
            for py_file in self._iter_python_files(root):
                source = self._read_text(py_file)
                if not source:
                    continue
                for token in self._extract_name_tokens(source):
                    index[token] = index.get(token, 0) + 1
        return index

    @staticmethod
    def _extract_name_tokens(source: str) -> Iterable[str]:
        token = []
        for ch in source:
            if ch.isalnum() or ch == "_":
                token.append(ch)
            else:
                if token:
                    value = "".join(token)
                    if value and not value[0].isdigit():
                        yield value
                    token = []
        if token:
            value = "".join(token)
            if value and not value[0].isdigit():
                yield value

    @staticmethod
    def _reference_count(index: Dict[str, int], function_name: str) -> int:
        return int(index.get(function_name, 0))

    @staticmethod
    def _derive_capability(repo: str, function_name: str) -> str:
        repo_norm = repo.strip().lower().replace(" ", "-").replace("_", "-")
        fn_norm = function_name.strip().lower()
        return f"cap.mined.{repo_norm}.{fn_norm}"

    @staticmethod
    def _signature(node: ast.AST) -> str:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return ""
        names = [arg.arg for arg in getattr(node.args, "args", [])]
        return f"{node.name}({', '.join(names)})"

    @staticmethod
    def _complexity(node: ast.AST) -> int:
        score = 1
        for child in ast.walk(node):
            if isinstance(child, (ast.If, ast.For, ast.While, ast.Try, ast.With, ast.Match)):
                score += 1
        return score

    @staticmethod
    def _score_candidate(
        *,
        reference_count: int,
        complexity: int,
        private: bool,
        decorated: bool,
        has_docstring: bool,
        function_name: str = "",
    ) -> float:
        # Higher score => stronger candidate for cross-repo exposure.
        score = 0.0
        score += max(0.0, 4.0 - min(4.0, float(reference_count)))
        score += min(3.0, float(complexity) * 0.25)
        score += 1.2 if has_docstring else 0.0
        score += 0.6 if decorated else 0.0
        score -= 1.0 if private else 0.0

        # Boost federation-useful patterns
        fn_lower = function_name.lower()
        for pattern in FEDERATION_UTILITY_PATTERNS:
            if pattern in fn_lower:
                score += 0.8
                break

        return max(0.0, score)

    @staticmethod
    def _proposal_from_candidate(candidate: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "repo": candidate.get("repo"),
            "file_path": candidate.get("file_path"),
            "function_name": candidate.get("function_name"),
            "signature": candidate.get("signature"),
            "line_number": candidate.get("line_number"),
            "derived_capability": candidate.get("derived_capability"),
            "score": candidate.get("score"),
            "rationale": {
                "low_reference_count": int(candidate.get("reference_count", 0)) <= 2,
                "documented": bool(candidate.get("docstring_present", False)),
                "not_private": not bool(candidate.get("private", False)),
            },
        }

    def _resolve_output_path(self, output_path: Optional[str]) -> Path:
        if output_path:
            path = Path(output_path)
            if not path.is_absolute():
                path = self.workspace_root / path
            return path
        return self.workspace_root / "artifacts" / "capability_miner" / "catalog.json"

    @staticmethod
    def _utc_now() -> str:
        from datetime import datetime, timezone

        return datetime.now(timezone.utc).isoformat()


def register(hub: Optional[Any] = None) -> CapabilityMinerPlugin:
    return CapabilityMinerPlugin(hub)
