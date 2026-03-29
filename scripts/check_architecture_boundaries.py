from __future__ import annotations

import argparse
import ast
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple


@dataclass(frozen=True)
class Violation:
    rule: str
    file: str
    line: int
    imported: str
    detail: str = ""

    def key(self) -> str:
        # Stable key for baselining.
        return f"{self.rule}|{self.file}|{self.line}|{self.imported}"

    def to_dict(self) -> Dict[str, object]:
        payload: Dict[str, object] = {
            "rule": self.rule,
            "file": self.file,
            "line": self.line,
            "imported": self.imported,
        }
        if self.detail:
            payload["detail"] = self.detail
        return payload


EXCLUDE_DIRS: Set[str] = {
    ".git",
    ".venv",
    ".venv-local-agent",
    ".venv-playwright",
    ".venv-voice",
    ".venv_precommit",
    ".venv_precommit_run",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "__pycache__",
    "artifacts",
    "backups",
    "temp",
    "worktrees",
    "node_modules",
    "node_modules.bak_20260204_123832",
}


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _iter_py_files(root: Path, *, subdir: str) -> Iterable[Path]:
    base = root / subdir
    if not base.exists():
        return
    for path in base.rglob("*.py"):
        if not path.is_file():
            continue
        parts = {p for p in path.parts}
        if parts & EXCLUDE_DIRS:
            continue
        yield path


def _parse_ast(path: Path) -> Optional[ast.AST]:
    try:
        raw = path.read_text(encoding="utf-8")
    except Exception:
        return None
    try:
        return ast.parse(raw, filename=str(path))
    except SyntaxError:
        return None


def _imports_from_tree(tree: ast.AST) -> List[Tuple[int, str]]:
    imports: List[Tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name:
                    imports.append((getattr(node, "lineno", 0) or 0, alias.name))
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if node.level and module:
                # Relative import; skip (handled by python semantics).
                continue
            if module:
                imports.append((getattr(node, "lineno", 0) or 0, module))
            else:
                # `from X import Y` where X is empty shouldn't happen here.
                continue
            # Also record `from plugins import foo` as `plugins.foo` for evaluation.
            if module == "plugins":
                for alias in node.names:
                    if alias.name:
                        imports.append(
                            (getattr(node, "lineno", 0) or 0, f"plugins.{alias.name}")
                        )
    return imports


def _plugin_id_from_path(path: Path) -> Optional[str]:
    try:
        parts = path.parts
        # .../plugins/<plugin_id>/...
        idx = parts.index("plugins")
        if idx + 1 < len(parts):
            plugin_id = parts[idx + 1]
            if plugin_id.startswith("_"):
                return None
            return plugin_id
    except ValueError:
        return None
    return None


def _imported_plugin_id(module: str) -> Optional[str]:
    if not module.startswith("plugins"):
        return None
    parts = module.split(".")
    if len(parts) < 2:
        return None
    return parts[1]


def _check_core_imports_plugins(root: Path) -> List[Violation]:
    violations: List[Violation] = []
    for path in _iter_py_files(root, subdir="core"):
        tree = _parse_ast(path)
        if tree is None:
            continue
        rel = str(path.relative_to(root)).replace("\\", "/")
        for line, module in _imports_from_tree(tree):
            if module == "plugins" or module.startswith("plugins."):
                violations.append(
                    Violation(
                        rule="core_imports_plugins",
                        file=rel,
                        line=line,
                        imported=module,
                    )
                )
    return violations


def _check_plugin_imports_other_plugins(root: Path) -> List[Violation]:
    violations: List[Violation] = []
    for path in _iter_py_files(root, subdir="plugins"):
        plugin_id = _plugin_id_from_path(path)
        if not plugin_id:
            continue
        tree = _parse_ast(path)
        if tree is None:
            continue
        rel = str(path.relative_to(root)).replace("\\", "/")
        for line, module in _imports_from_tree(tree):
            imported_plugin = _imported_plugin_id(module)
            if not imported_plugin:
                continue
            if imported_plugin != plugin_id:
                violations.append(
                    Violation(
                        rule="plugin_imports_other_plugin",
                        file=rel,
                        line=line,
                        imported=module,
                        detail=f"plugin={plugin_id} imports plugin={imported_plugin}",
                    )
                )
    return violations


def _load_baseline(path: Path) -> Set[str]:
    if not path.exists():
        return set()
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        items = payload.get("violations")
    else:
        items = payload
    keys: Set[str] = set()
    if isinstance(items, list):
        for item in items:
            if isinstance(item, dict):
                key = item.get("key")
                if isinstance(key, str) and key:
                    keys.add(key)
                    continue
                rule = item.get("rule")
                file = item.get("file")
                line = item.get("line")
                imported = item.get("imported")
                if all(isinstance(x, (str, int)) for x in (rule, file, line, imported)):
                    keys.add(f"{rule}|{file}|{line}|{imported}")
            elif isinstance(item, str):
                keys.add(item)
    return keys


def _write_baseline(path: Path, violations: List[Violation]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": 1,
        "violations": [
            {"key": v.key(), **v.to_dict()}
            for v in sorted(violations, key=lambda x: x.key())
        ],
    }
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="AAS architecture boundary check")
    parser.add_argument(
        "--baseline",
        default="scripts/architecture/boundary_baseline.json",
        help="Path to baseline JSON.",
    )
    parser.add_argument(
        "--write-baseline",
        action="store_true",
        help="Write current violations as the new baseline.",
    )
    parser.add_argument(
        "--fail-on-new",
        action="store_true",
        help="Fail if violations exist that are not in the baseline.",
    )
    parser.add_argument(
        "--fail-on-any",
        action="store_true",
        help="Fail if any violation exists (ignores baseline).",
    )
    parser.add_argument("--repo-root", type=str, help="Ignored")
    parser.add_argument("--json-out", type=str, help="Output JSON path")
    args = parser.parse_args()

    root = _repo_root()
    baseline_path = (root / args.baseline).resolve()

    violations: List[Violation] = []
    violations.extend(_check_core_imports_plugins(root))
    violations.extend(_check_plugin_imports_other_plugins(root))

    if args.write_baseline:
        _write_baseline(baseline_path, violations)
        print(f"Wrote baseline: {baseline_path}")
        print(f"Total violations baselined: {len(violations)}")
        return 0

    # Reporting
    print("Architecture boundary check")
    print(f"Repo: {root}")
    print(
        f"Baseline: {baseline_path} ({'present' if baseline_path.exists() else 'missing'})"
    )
    print(f"Violations: {len(violations)}")

    for v in sorted(violations, key=lambda x: (x.rule, x.file, x.line, x.imported)):
        suffix = f" ({v.detail})" if v.detail else ""
        print(f"- {v.rule}: {v.file}:{v.line} imports {v.imported}{suffix}")

    if args.fail_on_any and violations:
        return 2

    if args.fail_on_new:
        baseline_keys = _load_baseline(baseline_path)
        current_keys = {v.key() for v in violations}
        new = sorted(current_keys - baseline_keys)
        if new:
            print("New violations (not in baseline):")
            for key in new:
                print(f"- {key}")
            return 2

    if getattr(args, 'json_out', None):
        import json, pathlib
        out = pathlib.Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schemaName": "ArchitectureBoundaryStatus",
            "schemaVersion": "1.0.0",
            "violationCount": len(violations),
            "newViolationCount": len(new) if 'new' in locals() else 0,
            "violations": [v.key() for v in violations],
            "newViolations": new if 'new' in locals() else [],
            "ok": True,
        }
        out.write_text(json.dumps(payload, indent=2) + chr(10), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
