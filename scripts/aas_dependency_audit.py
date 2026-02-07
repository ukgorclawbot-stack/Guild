"""Audit Python imports vs requirements.txt."""

from __future__ import annotations

import argparse
import ast
import json
import re
from pathlib import Path
from typing import Dict, Iterable, List, Set


PROJECT_ROOT = Path(__file__).resolve().parent.parent
REQUIREMENTS_FILE = PROJECT_ROOT / "requirements.txt"
OUTPUT_FILE = PROJECT_ROOT / "artifacts" / "dependency_audit.json"

EXCLUDE_DIRS = {
    ".venv",
    "node_modules",
    "node_modules.bak_20260204_123832",
    "artifacts",
    "temp",
    "dist",
    "build",
}

MODULE_TO_PACKAGE = {
    "PIL": "pillow",
    "pystray": "pystray",
    "watchdog": "watchdog",
    "yaml": "pyyaml",
    "jwt": "PyJWT",
    "sklearn": "scikit-learn",
    "cv2": "opencv-python",
    "psutil": "psutil",
    "openai": "openai",
    "chromadb": "chromadb",
    "langchain": "langchain-core",
    "grpc": "grpcio",
}


def _iter_python_files(root: Path) -> Iterable[Path]:
    for path in root.rglob("*.py"):
        if any(part in EXCLUDE_DIRS for part in path.parts):
            continue
        yield path


def _parse_imports(path: Path) -> Set[str]:
    try:
        source = path.read_text(encoding="utf-8")
    except Exception:
        return set()
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return set()

    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imports.add(node.module.split(".")[0])
    return imports


def _parse_requirements(path: Path) -> Set[str]:
    if not path.exists():
        return set()
    packages = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = re.split(r"[<=>]", stripped, maxsplit=1)
        if match:
            packages.add(match[0].strip())
    return packages


def _normalize_package(name: str) -> str:
    return name.lower().replace("_", "-")


def run_audit(root: Path = PROJECT_ROOT) -> Dict[str, object]:
    requirements = _parse_requirements(REQUIREMENTS_FILE)
    normalized_requirements = {_normalize_package(name) for name in requirements}

    imports: Set[str] = set()
    for path in _iter_python_files(root):
        imports.update(_parse_imports(path))

    mapped_packages = set()
    missing_packages = set()
    unknown_modules = set()

    for module in sorted(imports):
        if module in {"__future__", "typing"}:
            continue
        package = MODULE_TO_PACKAGE.get(module, module)
        normalized = _normalize_package(package)
        if normalized in normalized_requirements:
            mapped_packages.add(package)
        else:
            if package != module:
                missing_packages.add(package)
            else:
                unknown_modules.add(module)

    report = {
        "requirements_count": len(requirements),
        "imports_count": len(imports),
        "missing_packages": sorted(missing_packages),
        "unknown_modules": sorted(unknown_modules),
    }
    return report


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AAS Dependency Audit")
    parser.add_argument("--output", default=str(OUTPUT_FILE))
    args = parser.parse_args(argv)

    report = run_audit(PROJECT_ROOT)
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
