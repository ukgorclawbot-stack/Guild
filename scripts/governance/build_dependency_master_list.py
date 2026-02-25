#!/usr/bin/env python3
"""Build a deterministic cross-ecosystem dependency master list for AAS."""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python 3.11+ in CI.
    tomllib = None


DEFAULT_JSON_OUT = Path("artifacts/diagnostics/dependency_master_list.json")
DEFAULT_MARKDOWN_OUT = Path("docs/planning/DEPENDENCY_MASTER_LIST_LATEST.md")

EXCLUDED_DIRS = {
    ".git",
    ".venv",
    ".venv_ci",
    ".venv_wsl",
    ".venv_win",
    "venv",
    "env",
    "__pycache__",
    "node_modules",
    "dist",
    "build",
    "temp",
    "artifacts",
    ".mypy_cache",
    ".pytest_cache",
}

PYTHON_REQUIREMENT_RE = re.compile(
    r"^\s*([A-Za-z0-9][A-Za-z0-9_.-]*)(?:\[[^\]]+\])?(.*)$"
)
WORKFLOW_USES_RE = re.compile(r"^\s*-?\s*uses\s*:\s*([^\s#]+)\s*$")
DOCKER_FROM_RE = re.compile(r"^\s*FROM\s+(.+)$", re.IGNORECASE)
DOCKER_IMAGE_RE = re.compile(r"^\s*image\s*:\s*['\"]?([^'\"#\s]+)")
SUBMODULE_HEADER_RE = re.compile(r'^\s*\[submodule\s+"([^"]+)"\]\s*$')
SUBMODULE_STATUS_RE = re.compile(r"^[ +\-U]?([0-9a-f]{40})\s+(.+?)(?:\s+\(|$)")

NATIVEIZATION_RULES: dict[tuple[str, str], tuple[str, str]] = {
    (
        "python",
        "requests",
    ): (
        "high",
        "Wrap network calls behind an AAS transport facade to reduce direct usage.",
    ),
    (
        "python",
        "aiohttp",
    ): (
        "high",
        "Consolidate async HTTP behavior into a single AAS transport adapter.",
    ),
    (
        "python",
        "httpx",
    ): (
        "medium",
        "Standardize HTTP client selection to one adapter per use-case.",
    ),
    (
        "python",
        "langchain-core",
    ): (
        "high",
        "Move orchestration contracts into AAS-native provider interfaces.",
    ),
    (
        "python",
        "langchain-openai",
    ): (
        "high",
        "Route model-provider specifics through AAS-native LLM contracts.",
    ),
    (
        "python",
        "langgraph",
    ): (
        "high",
        "Port graph orchestration primitives behind internal execution API.",
    ),
    (
        "python",
        "openai",
    ): (
        "high",
        "Keep provider SDK behind an internal adapter with strict envelope contracts.",
    ),
    (
        "python",
        "torch",
    ): (
        "medium",
        "Isolate heavyweight ML runtime to optional plugin profile.",
    ),
    (
        "python",
        "sentence-transformers",
    ): (
        "medium",
        "Shift embedding operations to pluggable backend interface.",
    ),
    (
        "python",
        "chromadb",
    ): (
        "medium",
        "Wrap vector store APIs and decouple storage provider implementation.",
    ),
    (
        "python",
        "opencv-python",
    ): (
        "medium",
        "Restrict CV runtime to optional capability bundles.",
    ),
    (
        "python",
        "pyautogui",
    ): (
        "medium",
        "Encapsulate desktop control under AAS host-control capability contracts.",
    ),
    (
        "python",
        "pystray",
    ): (
        "low",
        "Maintain as optional UX surface; keep UI/runtime boundaries explicit.",
    ),
}

RETAIN_EXTERNAL = {
    ("python", "cryptography"),
    ("python", "pyjwt"),
    ("python", "jsonschema"),
    ("python", "grpcio"),
    ("python", "protobuf"),
}


@dataclass(frozen=True)
class DependencyRef:
    ecosystem: str
    name: str
    specifier: str
    source_file: str
    source_kind: str
    scope: str
    pinned: bool


class FileFinder:
    def __init__(self, root: Path) -> None:
        self.root = root
        self._files: list[tuple[str, Path]] | None = None

    def _load_files(self) -> list[tuple[str, Path]]:
        if self._files is not None:
            return self._files
        rg_files = self._load_with_ripgrep()
        if rg_files is not None:
            self._files = rg_files
            return rg_files
        self._files = self._load_with_os_walk()
        return self._files

    def _load_with_ripgrep(self) -> list[tuple[str, Path]] | None:
        import shutil

        if shutil.which("rg") is None:
            return None
        try:
            proc = subprocess.run(
                ["rg", "--files", "--hidden"],
                cwd=self.root,
                text=True,
                capture_output=True,
                check=False,
            )
            if proc.returncode != 0:
                return None
        except FileNotFoundError:
            return None
        files: list[tuple[str, Path]] = []
        for rel in sorted(
            line.strip() for line in proc.stdout.splitlines() if line.strip()
        ):
            candidate = self.root / rel
            if not candidate.is_file():
                continue
            if _is_excluded(candidate):
                continue
            files.append((rel, candidate))
        return files

    def _load_with_os_walk(self) -> list[tuple[str, Path]]:
        files: list[tuple[str, Path]] = []
        for current_root, dirnames, filenames in os.walk(self.root):
            dirnames[:] = [
                name for name in sorted(dirnames) if not _is_excluded_dirname(name)
            ]
            base = Path(current_root)
            for filename in sorted(filenames):
                candidate = base / filename
                if _is_excluded(candidate):
                    continue
                rel = candidate.relative_to(self.root).as_posix()
                files.append((rel, candidate))
        return files

    def find(self, pattern: str) -> list[Path]:
        path_scoped = "/" in pattern
        matched: list[Path] = []
        for rel, candidate in self._load_files():
            target = rel if path_scoped else candidate.name
            if fnmatch.fnmatch(target, pattern):
                matched.append(candidate)
        return matched


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Build a deterministic AAS dependency master list and nativeization "
            "opportunity snapshot."
        )
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root path.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=DEFAULT_JSON_OUT,
        help=f"Master dependency JSON output path (default: {DEFAULT_JSON_OUT}).",
    )
    parser.add_argument(
        "--markdown-out",
        type=Path,
        default=DEFAULT_MARKDOWN_OUT,
        help=(f"Markdown summary output path (default: {DEFAULT_MARKDOWN_OUT})."),
    )
    parser.add_argument(
        "--no-markdown",
        action="store_true",
        help="Skip markdown summary generation.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Compute report without writing outputs.",
    )
    return parser.parse_args()


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _normalize_name(value: str) -> str:
    return value.strip().lower().replace("_", "-")


def _resolve(root: Path, path: Path) -> Path:
    if path.is_absolute():
        return path
    return root / path


def _repo_rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def _is_excluded_dirname(name: str) -> bool:
    if name in EXCLUDED_DIRS:
        return True
    return name.startswith(".venv")


def _is_excluded(path: Path) -> bool:
    return any(_is_excluded_dirname(part) for part in path.parts)


def _strip_inline_comment(line: str) -> str:
    marker_index = line.find(" #")
    if marker_index >= 0:
        return line[:marker_index].strip()
    return line.strip()


def _is_python_pinned(specifier: str) -> bool:
    spec = specifier.strip()
    if not spec:
        return False
    if "==" in spec or "===" in spec:
        return True
    if " @ " in spec:
        return True
    if spec.startswith("@"):
        return True
    return bool(re.fullmatch(r"\d+(?:\.\d+){1,3}(?:[-+a-zA-Z0-9.]*)?", spec))


def _is_npm_pinned(specifier: str) -> bool:
    spec = specifier.strip()
    if not spec:
        return False
    lowered = spec.lower()
    if lowered in {"*", "latest"}:
        return False
    if lowered.startswith(
        ("workspace:", "file:", "link:", "github:", "git+", "npm:", "patch:")
    ):
        return False
    if spec[0] in {"^", "~", ">", "<", "="}:
        return False
    return bool(re.fullmatch(r"v?\d+\.\d+\.\d+(?:[-+a-zA-Z0-9.]*)?", spec))


def _is_action_pinned(specifier: str) -> bool:
    version = specifier.strip()
    return bool(re.fullmatch(r"[0-9a-f]{40}", version))


def _is_docker_pinned(specifier: str) -> bool:
    spec = specifier.strip()
    if not spec:
        return False
    if spec.startswith("@sha256:"):
        return True
    if spec.lower() == "latest":
        return False
    return bool(spec)


def _parse_python_requirement_entry(raw_entry: str) -> tuple[str, str] | None:
    entry = _strip_inline_comment(raw_entry)
    if not entry or entry.startswith("#"):
        return None
    if entry.startswith(("-r ", "--requirement ", "-c ", "--constraint ")):
        return None

    normalized = entry
    if entry.startswith(("-e ", "--editable ")):
        candidate = entry.split(maxsplit=1)[1] if " " in entry else ""
        egg = re.search(r"#egg=([A-Za-z0-9_.-]+)", candidate)
        if egg:
            return (_normalize_name(egg.group(1)), f" @ {candidate.strip()}")
        return None

    marker_split = normalized.split(";", maxsplit=1)
    requirement_part = marker_split[0].strip()
    match = PYTHON_REQUIREMENT_RE.match(requirement_part)
    if not match:
        return None
    package = _normalize_name(match.group(1))
    specifier = match.group(2).strip()
    return package, specifier


def _collect_requirements(path: Path, root: Path) -> list[DependencyRef]:
    refs: list[DependencyRef] = []
    source_file = _repo_rel(path, root)
    scope = "constraints" if path.name.startswith("constraints") else "runtime"
    for raw in path.read_text(encoding="utf-8").splitlines():
        parsed = _parse_python_requirement_entry(raw)
        if parsed is None:
            continue
        name, specifier = parsed
        refs.append(
            DependencyRef(
                ecosystem="python",
                name=name,
                specifier=specifier,
                source_file=source_file,
                source_kind="requirements_txt",
                scope=scope,
                pinned=_is_python_pinned(specifier),
            )
        )
    return refs


def _parse_pep508_requirement(entry: str) -> tuple[str, str] | None:
    text = entry.strip()
    if not text:
        return None
    parsed = _parse_python_requirement_entry(text)
    if parsed is None:
        return None
    return parsed


def _collect_pyproject(path: Path, root: Path) -> list[DependencyRef]:
    refs: list[DependencyRef] = []
    if tomllib is None:
        raise RuntimeError("tomllib is required to parse pyproject.toml")
    payload = tomllib.loads(path.read_text(encoding="utf-8"))
    source_file = _repo_rel(path, root)

    project = payload.get("project")
    if isinstance(project, dict):
        dependencies = project.get("dependencies")
        if isinstance(dependencies, list):
            for entry in dependencies:
                if not isinstance(entry, str):
                    continue
                parsed = _parse_pep508_requirement(entry)
                if parsed is None:
                    continue
                name, specifier = parsed
                refs.append(
                    DependencyRef(
                        ecosystem="python",
                        name=name,
                        specifier=specifier,
                        source_file=source_file,
                        source_kind="pyproject_project_dependencies",
                        scope="runtime",
                        pinned=_is_python_pinned(specifier),
                    )
                )

        optional = project.get("optional-dependencies")
        if isinstance(optional, dict):
            for group, values in sorted(optional.items()):
                if not isinstance(values, list):
                    continue
                for entry in values:
                    if not isinstance(entry, str):
                        continue
                    parsed = _parse_pep508_requirement(entry)
                    if parsed is None:
                        continue
                    name, specifier = parsed
                    refs.append(
                        DependencyRef(
                            ecosystem="python",
                            name=name,
                            specifier=specifier,
                            source_file=source_file,
                            source_kind="pyproject_optional_dependencies",
                            scope=f"optional:{group}",
                            pinned=_is_python_pinned(specifier),
                        )
                    )

    tool = payload.get("tool")
    if isinstance(tool, dict):
        poetry = tool.get("poetry")
        if isinstance(poetry, dict):
            poetry_deps = poetry.get("dependencies")
            if isinstance(poetry_deps, dict):
                for name, value in sorted(poetry_deps.items()):
                    package = _normalize_name(str(name))
                    if package == "python":
                        continue
                    specifier = _extract_poetry_specifier(value)
                    refs.append(
                        DependencyRef(
                            ecosystem="python",
                            name=package,
                            specifier=specifier,
                            source_file=source_file,
                            source_kind="pyproject_poetry_dependencies",
                            scope="runtime",
                            pinned=_is_python_pinned(specifier),
                        )
                    )

            poetry_groups = poetry.get("group")
            if isinstance(poetry_groups, dict):
                for group, group_payload in sorted(poetry_groups.items()):
                    if not isinstance(group_payload, dict):
                        continue
                    group_deps = group_payload.get("dependencies")
                    if not isinstance(group_deps, dict):
                        continue
                    for name, value in sorted(group_deps.items()):
                        package = _normalize_name(str(name))
                        specifier = _extract_poetry_specifier(value)
                        refs.append(
                            DependencyRef(
                                ecosystem="python",
                                name=package,
                                specifier=specifier,
                                source_file=source_file,
                                source_kind="pyproject_poetry_group_dependencies",
                                scope=f"optional:{group}",
                                pinned=_is_python_pinned(specifier),
                            )
                        )

    dep_groups = payload.get("dependency-groups")
    if isinstance(dep_groups, dict):
        for group, values in sorted(dep_groups.items()):
            if not isinstance(values, list):
                continue
            for value in values:
                if isinstance(value, str):
                    parsed = _parse_pep508_requirement(value)
                elif isinstance(value, dict):
                    include_group = value.get("include-group")
                    if isinstance(include_group, str):
                        parsed = None
                    else:
                        parsed = None
                else:
                    parsed = None
                if parsed is None:
                    continue
                name, specifier = parsed
                refs.append(
                    DependencyRef(
                        ecosystem="python",
                        name=name,
                        specifier=specifier,
                        source_file=source_file,
                        source_kind="pyproject_dependency_groups",
                        scope=f"optional:{group}",
                        pinned=_is_python_pinned(specifier),
                    )
                )
    return refs


def _extract_poetry_specifier(value: Any) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        version = value.get("version")
        if isinstance(version, str):
            return version.strip()
        git = value.get("git")
        rev = value.get("rev") or value.get("tag") or value.get("branch")
        if isinstance(git, str):
            if isinstance(rev, str) and rev.strip():
                return f" @ {git}@{rev.strip()}"
            return f" @ {git}"
    return ""


def _collect_package_json(path: Path, root: Path) -> list[DependencyRef]:
    refs: list[DependencyRef] = []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Invalid JSON in {path}: {exc}") from exc

    sections = (
        ("dependencies", "runtime"),
        ("devDependencies", "dev"),
        ("peerDependencies", "peer"),
        ("optionalDependencies", "optional"),
        ("overrides", "override"),
        ("resolutions", "resolution"),
    )
    source_file = _repo_rel(path, root)
    for section, scope in sections:
        block = payload.get(section)
        if not isinstance(block, dict):
            continue
        for package, spec in sorted(block.items()):
            if isinstance(spec, str):
                specifier = spec.strip()
            elif isinstance(spec, dict):
                specifier = json.dumps(spec, sort_keys=True, separators=(",", ":"))
            else:
                specifier = str(spec)
            refs.append(
                DependencyRef(
                    ecosystem="npm",
                    name=str(package).strip().lower(),
                    specifier=specifier,
                    source_file=source_file,
                    source_kind="package_json",
                    scope=scope,
                    pinned=_is_npm_pinned(specifier),
                )
            )
    return refs


def _split_container_ref(ref: str) -> tuple[str, str]:
    text = ref.strip()
    if not text:
        return "", ""
    if "@sha256:" in text:
        name, digest = text.split("@sha256:", maxsplit=1)
        return name.strip(), f"@sha256:{digest.strip()}"
    slash_index = text.rfind("/")
    colon_index = text.rfind(":")
    if colon_index > slash_index:
        return text[:colon_index].strip(), text[colon_index + 1 :].strip()
    return text, ""


def _collect_dockerfile(path: Path, root: Path) -> list[DependencyRef]:
    refs: list[DependencyRef] = []
    source_file = _repo_rel(path, root)
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        match = DOCKER_FROM_RE.match(raw_line)
        if not match:
            continue
        from_tail = match.group(1).strip()
        if not from_tail:
            continue
        tokens = from_tail.split()
        image_ref = ""
        for token in tokens:
            if token.startswith("--"):
                continue
            if token.lower() == "as":
                break
            image_ref = token
            break
        if not image_ref:
            continue
        name, specifier = _split_container_ref(image_ref)
        if not name:
            continue
        refs.append(
            DependencyRef(
                ecosystem="docker-image",
                name=name.lower(),
                specifier=specifier,
                source_file=source_file,
                source_kind="dockerfile_from",
                scope="runtime",
                pinned=_is_docker_pinned(specifier),
            )
        )
    return refs


def _collect_docker_compose(path: Path, root: Path) -> list[DependencyRef]:
    refs: list[DependencyRef] = []
    source_file = _repo_rel(path, root)
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        match = DOCKER_IMAGE_RE.match(raw_line)
        if not match:
            continue
        image_ref = match.group(1).strip()
        name, specifier = _split_container_ref(image_ref)
        if not name:
            continue
        refs.append(
            DependencyRef(
                ecosystem="docker-image",
                name=name.lower(),
                specifier=specifier,
                source_file=source_file,
                source_kind="docker_compose_image",
                scope="runtime",
                pinned=_is_docker_pinned(specifier),
            )
        )
    return refs


def _collect_workflow_actions(path: Path, root: Path) -> list[DependencyRef]:
    refs: list[DependencyRef] = []
    source_file = _repo_rel(path, root)
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        match = WORKFLOW_USES_RE.match(raw_line)
        if not match:
            continue
        usage = match.group(1).strip()
        if usage.startswith("docker://"):
            image_ref = usage[len("docker://") :].strip()
            name, specifier = _split_container_ref(image_ref)
            refs.append(
                DependencyRef(
                    ecosystem="docker-image",
                    name=name.lower(),
                    specifier=specifier,
                    source_file=source_file,
                    source_kind="workflow_docker_image",
                    scope="ci",
                    pinned=_is_docker_pinned(specifier),
                )
            )
            continue
        if "@" in usage:
            action, version = usage.split("@", maxsplit=1)
        else:
            action, version = usage, ""
        refs.append(
            DependencyRef(
                ecosystem="github-action",
                name=action.lower(),
                specifier=version.strip(),
                source_file=source_file,
                source_kind="workflow_uses",
                scope="ci",
                pinned=_is_action_pinned(version),
            )
        )
    return refs


def _collect_git_submodules(root: Path) -> list[DependencyRef]:
    gitmodules = root / ".gitmodules"
    if not gitmodules.exists():
        return []
    content = gitmodules.read_text(encoding="utf-8")
    module_entries: list[dict[str, str]] = []
    current: dict[str, str] = {}

    for line in content.splitlines():
        header = SUBMODULE_HEADER_RE.match(line)
        if header:
            if current:
                module_entries.append(current)
            current = {"name": header.group(1)}
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", maxsplit=1)
        key = key.strip()
        value = value.strip()
        if key in {"path", "url"} and current is not None:
            current[key] = value
    if current:
        module_entries.append(current)

    commit_by_path = _get_submodule_commit_map(root)
    refs: list[DependencyRef] = []
    for entry in module_entries:
        path = entry.get("path", "")
        name = entry.get("name", path).strip().lower()
        if not name:
            continue
        commit = commit_by_path.get(path, "")
        url = entry.get("url", "").strip()
        specifier = commit if commit else url
        refs.append(
            DependencyRef(
                ecosystem="git-submodule",
                name=name,
                specifier=specifier,
                source_file=".gitmodules",
                source_kind="git_submodule",
                scope="control-plane",
                pinned=bool(commit),
            )
        )
    return refs


def _get_submodule_commit_map(root: Path) -> dict[str, str]:
    proc = subprocess.run(
        ["git", "-C", str(root), "submodule", "status", "--cached"],
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        return {}
    mapping: dict[str, str] = {}
    for line in proc.stdout.splitlines():
        match = SUBMODULE_STATUS_RE.match(line.strip())
        if not match:
            continue
        commit = match.group(1)
        path = match.group(2).strip()
        mapping[path] = commit
    return mapping


def _nativeization_strategy(ecosystem: str, name: str) -> tuple[str, str]:
    key = (ecosystem, name)
    if key in RETAIN_EXTERNAL:
        return (
            "retain_external_harden",
            "Keep external package and enforce pinning, SBOM, and contract wrappers.",
        )
    if key in NATIVEIZATION_RULES:
        priority, note = NATIVEIZATION_RULES[key]
        return (f"candidate_{priority}", note)
    if ecosystem in {"github-action", "docker-image", "git-submodule"}:
        return (
            "pin_and_monitor",
            "Use immutable pins and periodic upgrade windows; not a native replacement target.",
        )
    return (
        "monitor",
        "Track usage; native replacement only if operational pain justifies ownership cost.",
    )


def _collect_refs(root: Path) -> tuple[list[DependencyRef], list[dict[str, str]]]:
    refs: list[DependencyRef] = []
    manifests: list[dict[str, str]] = []
    finder = FileFinder(root)

    requirement_files = finder.find("requirements*.txt") + finder.find(
        "constraints*.txt"
    )
    for path in sorted(set(requirement_files)):
        refs.extend(_collect_requirements(path, root))
        manifests.append(
            {"path": _repo_rel(path, root), "kind": "python_requirements_manifest"}
        )

    for path in finder.find("pyproject.toml"):
        refs.extend(_collect_pyproject(path, root))
        manifests.append({"path": _repo_rel(path, root), "kind": "pyproject_manifest"})

    for path in finder.find("package.json"):
        refs.extend(_collect_package_json(path, root))
        manifests.append({"path": _repo_rel(path, root), "kind": "npm_manifest"})

    dockerfiles = (
        finder.find("Dockerfile")
        + finder.find("Dockerfile.*")
        + finder.find("*.dockerfile")
    )
    for path in sorted(set(dockerfiles)):
        refs.extend(_collect_dockerfile(path, root))
        manifests.append({"path": _repo_rel(path, root), "kind": "dockerfile"})

    compose_files = (
        finder.find("docker-compose.yml")
        + finder.find("docker-compose.yaml")
        + finder.find("docker-compose*.yml")
        + finder.find("docker-compose*.yaml")
    )
    for path in sorted(set(compose_files)):
        refs.extend(_collect_docker_compose(path, root))
        manifests.append({"path": _repo_rel(path, root), "kind": "docker_compose"})

    workflows = finder.find(".github/workflows/*.yml") + finder.find(
        ".github/workflows/*.yaml"
    )
    for path in sorted(set(workflows)):
        refs.extend(_collect_workflow_actions(path, root))
        manifests.append({"path": _repo_rel(path, root), "kind": "github_workflow"})

    submodule_refs = _collect_git_submodules(root)
    if submodule_refs:
        refs.extend(submodule_refs)
        manifests.append({"path": ".gitmodules", "kind": "gitmodules"})

    manifests_sorted = sorted(
        manifests, key=lambda item: (item.get("path", ""), item.get("kind", ""))
    )
    return refs, manifests_sorted


def _build_dependency_rows(refs: Iterable[DependencyRef]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], list[DependencyRef]] = {}
    for ref in refs:
        grouped.setdefault((ref.ecosystem, ref.name), []).append(ref)

    rows: list[dict[str, Any]] = []
    for (ecosystem, name), entries in sorted(grouped.items()):
        specifiers = sorted({entry.specifier for entry in entries if entry.specifier})
        source_files = sorted({entry.source_file for entry in entries})
        scopes = sorted({entry.scope for entry in entries})
        source_kinds = sorted({entry.source_kind for entry in entries})
        pinned_refs = sum(1 for entry in entries if entry.pinned)
        total_refs = len(entries)
        pin_ratio = round((pinned_refs / total_refs), 4) if total_refs else 0.0
        native_strategy, native_note = _nativeization_strategy(ecosystem, name)

        rows.append(
            {
                "dependency_id": f"{ecosystem}:{name}",
                "ecosystem": ecosystem,
                "name": name,
                "references": total_refs,
                "pinned_references": pinned_refs,
                "pin_ratio": pin_ratio,
                "specifiers": specifiers,
                "scopes": scopes,
                "source_kinds": source_kinds,
                "source_files": source_files,
                "nativeization_strategy": native_strategy,
                "nativeization_note": native_note,
            }
        )
    return rows


def _reduction_opportunities(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_ecosystem: dict[str, set[str]] = {}
    for row in rows:
        ecosystem = str(row.get("ecosystem", ""))
        name = str(row.get("name", ""))
        by_ecosystem.setdefault(ecosystem, set()).add(name)

    python_deps = by_ecosystem.get("python", set())
    opportunities: list[dict[str, Any]] = []

    def add_if_present(
        *,
        opportunity_id: str,
        title: str,
        priority: str,
        dependencies: list[str],
        proposal: str,
    ) -> None:
        present = sorted(dep for dep in dependencies if dep in python_deps)
        if not present:
            return
        opportunities.append(
            {
                "id": opportunity_id,
                "title": title,
                "priority": priority,
                "dependencies_in_scope": present,
                "proposal": proposal,
            }
        )

    transport_overlap = sorted(
        dep for dep in ("requests", "aiohttp", "httpx") if dep in python_deps
    )
    if len(transport_overlap) >= 2:
        opportunities.append(
            {
                "id": "transport-client-consolidation",
                "title": "Consolidate HTTP client stack",
                "priority": "high",
                "dependencies_in_scope": transport_overlap,
                "proposal": (
                    "Adopt one AAS-native transport interface and migrate callers "
                    "from direct library imports to adapter-backed calls."
                ),
            }
        )

    add_if_present(
        opportunity_id="llm-orchestration-native-contracts",
        title="Reduce direct LLM orchestration framework coupling",
        priority="high",
        dependencies=["langchain-core", "langchain-openai", "langgraph", "openai"],
        proposal=(
            "Define AAS-native model/session/graph contracts, then keep SDK usage "
            "behind plugin/provider adapters."
        ),
    )
    add_if_present(
        opportunity_id="heavy-ml-optionalization",
        title="Make heavy ML dependencies optional capability bundles",
        priority="high",
        dependencies=["torch", "sentence-transformers", "chromadb", "opencv-python"],
        proposal=(
            "Move heavy ML dependencies behind optional extras and capability gates "
            "to shrink default runtime footprint."
        ),
    )
    add_if_present(
        opportunity_id="desktop-control-boundary",
        title="Enforce host-control boundary for desktop automation libs",
        priority="medium",
        dependencies=["pyautogui", "pystray", "pillow", "mss"],
        proposal=(
            "Use an AAS host-control adapter layer so UI/automation libraries are "
            "replaceable and isolated."
        ),
    )
    add_if_present(
        opportunity_id="serialization-surface-reduction",
        title="Reduce overlapping serialization/validation stacks",
        priority="medium",
        dependencies=["pydantic", "dataclasses-json", "jsonschema"],
        proposal=(
            "Standardize internal models around one primary representation and keep "
            "conversion bridges at integration edges."
        ),
    )
    return sorted(opportunities, key=lambda item: str(item["id"]))


def _forbid_library_output(path: Path, root: Path, label: str) -> list[str]:
    try:
        rel = path.relative_to(root).as_posix()
    except ValueError:
        return []
    if rel == "Library" or rel.startswith("Library/"):
        return [f"direct_write_to_library_forbidden:{label}:{rel}"]
    return []


def _build_payload(
    *,
    root: Path,
    refs: list[DependencyRef],
    manifests: list[dict[str, str]],
) -> dict[str, Any]:
    rows = _build_dependency_rows(refs)
    ecosystem_counts: dict[str, int] = {}
    unpinned_counts: dict[str, int] = {}
    for row in rows:
        ecosystem = str(row["ecosystem"])
        ecosystem_counts[ecosystem] = ecosystem_counts.get(ecosystem, 0) + 1
        if int(row["pinned_references"]) < int(row["references"]):
            unpinned_counts[ecosystem] = unpinned_counts.get(ecosystem, 0) + 1

    return {
        "generated_utc": _now_utc(),
        "repo_root": str(root.resolve()),
        "manifest_count": len(manifests),
        "dependency_count": len(rows),
        "reference_count": len(refs),
        "ecosystem_counts": dict(sorted(ecosystem_counts.items())),
        "unpinned_dependency_counts": dict(sorted(unpinned_counts.items())),
        "manifests": manifests,
        "dependencies": rows,
        "reduction_opportunities": _reduction_opportunities(rows),
    }


def _stable_hash(payload: dict[str, Any]) -> str:
    normalized = dict(payload)
    normalized.pop("generated_utc", None)
    encoded = json.dumps(normalized, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return hashlib.sha256(encoded).hexdigest()


def _render_markdown(payload: dict[str, Any], json_out_rel: str) -> str:
    dependencies = payload.get("dependencies", [])
    opportunities = payload.get("reduction_opportunities", [])

    lines: list[str] = []
    lines.append("# AAS Dependency Master List (Latest)")
    lines.append("")
    lines.append(f"- Generated (UTC): `{payload.get('generated_utc', '')}`")
    lines.append(f"- Manifest files scanned: `{payload.get('manifest_count', 0)}`")
    lines.append(f"- Unique dependencies: `{payload.get('dependency_count', 0)}`")
    lines.append(
        f"- Total dependency references: `{payload.get('reference_count', 0)}`"
    )
    lines.append(f"- Source artifact: `{json_out_rel}`")
    lines.append("")
    lines.append("## Ecosystem Counts")
    lines.append("")
    lines.append("| Ecosystem | Unique deps | Deps with unpinned refs |")
    lines.append("| --- | ---: | ---: |")
    ecosystem_counts = payload.get("ecosystem_counts", {})
    unpinned_counts = payload.get("unpinned_dependency_counts", {})
    for ecosystem in sorted(ecosystem_counts):
        lines.append(
            f"| `{ecosystem}` | {ecosystem_counts[ecosystem]} | "
            f"{unpinned_counts.get(ecosystem, 0)} |"
        )

    lines.append("")
    lines.append("## Priority Nativeization Candidates")
    lines.append("")
    lines.append("| Dependency | Ecosystem | Strategy | Pin ratio |")
    lines.append("| --- | --- | --- | ---: |")
    candidates = [
        row
        for row in dependencies
        if str(row.get("nativeization_strategy", "")).startswith("candidate_")
    ]
    for row in sorted(
        candidates,
        key=lambda item: (
            str(item.get("nativeization_strategy", "")),
            str(item.get("dependency_id", "")),
        ),
    ):
        lines.append(
            f"| `{row.get('name')}` | `{row.get('ecosystem')}` | "
            f"`{row.get('nativeization_strategy')}` | {row.get('pin_ratio')} |"
        )

    lines.append("")
    lines.append("## Reduction Opportunities")
    lines.append("")
    if not opportunities:
        lines.append("- None detected from current manifests.")
    else:
        for opportunity in opportunities:
            deps = ", ".join(
                f"`{item}`" for item in opportunity.get("dependencies_in_scope", [])
            )
            lines.append(
                f"- `{opportunity.get('id')}` ({opportunity.get('priority')}): "
                f"{opportunity.get('title')} | deps: {deps}"
            )
            lines.append(f"  proposal: {opportunity.get('proposal')}")

    lines.append("")
    lines.append("## Rebuild")
    lines.append("")
    lines.append(
        "- `python3 scripts/governance/build_dependency_master_list.py "
        "--json-out artifacts/diagnostics/dependency_master_list.json "
        "--markdown-out docs/planning/DEPENDENCY_MASTER_LIST_LATEST.md`"
    )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    args = parse_args()
    repo_root = args.repo_root.resolve()
    json_out = _resolve(repo_root, args.json_out)
    markdown_out = _resolve(repo_root, args.markdown_out)

    violations: list[str] = []
    violations.extend(_forbid_library_output(json_out, repo_root, "json_out"))
    if not args.no_markdown:
        violations.extend(
            _forbid_library_output(markdown_out, repo_root, "markdown_out")
        )

    if violations:
        print("dependency-master-list")
        print("status: error")
        for violation in violations:
            print(f"- {violation}")
        return 2

    refs, manifests = _collect_refs(repo_root)
    payload = _build_payload(root=repo_root, refs=refs, manifests=manifests)
    stable_hash = _stable_hash(payload)

    old_hash = None
    if json_out.exists():
        try:
            old_payload = json.loads(json_out.read_text(encoding="utf-8"))
            old_hash = _stable_hash(old_payload)
        except Exception:
            old_hash = None

    changed = old_hash != stable_hash

    if not args.dry_run:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        if not args.no_markdown:
            markdown_out.parent.mkdir(parents=True, exist_ok=True)
            markdown_rel = _repo_rel(json_out, repo_root)
            markdown_out.write_text(
                _render_markdown(payload, markdown_rel), encoding="utf-8"
            )

    print("dependency-master-list")
    print(f"repo_root: {repo_root}")
    print(f"manifest_count: {payload['manifest_count']}")
    print(f"dependency_count: {payload['dependency_count']}")
    print(f"reference_count: {payload['reference_count']}")
    print(f"stable_hash: {stable_hash}")
    print(f"changed: {'true' if changed else 'false'}")
    print(f"json_out: {json_out}")
    if not args.no_markdown:
        print(f"markdown_out: {markdown_out}")
    print("status: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
