"""
Lightweight plugin registry and loader utilities.

Provides a single source of truth for available plugins, their locations,
and enabled state without scattering import logic across the codebase.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import importlib.util
import importlib
import sys
import os
from loguru import logger

from core.plugin_manifest import load_manifest, get_hive_metadata


@dataclass
class PluginMeta:
    name: str
    path: Path
    enabled: bool = True
    description: str = ""
    entry_point: Optional[str] = None
    root: Optional[Path] = None
    hive: str = "aas"
    visibility: str = "global"
    exports: List[str] = field(default_factory=list)
    kernel: Optional[str] = None
    local_name: Optional[str] = None


DEFAULT_PLUGINS: Dict[str, PluginMeta] = {
    "ai_assistant": PluginMeta(
        name="ai_assistant",
        path=Path("plugins/ai_assistant/assistant.py"),
        description="Core AI assistant utilities",
        hive="aas",
    ),
    "home_assistant": PluginMeta(
        name="home_assistant",
        path=Path("plugins/home_assistant/plugin.py"),
        description="Home Assistant bridge",
        hive="aas",
    ),
    "dev_studio": PluginMeta(
        name="dev_studio",
        path=Path("plugins/dev_studio/studio.py"),
        description="Dev studio helpers and audits",
        hive="aas",
    ),
}

DEFAULT_HIVE_ROOTS: List[Tuple[str, Path]] = [
    ("aas", Path("plugins")),
    ("merlin", Path("Merlin") / "plugins"),
    ("maelstrom", Path("Maelstrom") / "plugins"),
    ("library", Path("Library") / "plugins"),
    ("workbench", Path("Workbench") / "plugins"),
    ("myfortress", Path("MyFortress") / "plugins"),
    ("android", Path("AndroidApp") / "plugins"),
]


def _namespace_plugin_id(hive: str, name: str) -> str:
    if hive == "aas":
        return name
    if name.startswith(f"{hive}."):
        return name
    return f"{hive}.{name}"


def _iter_hive_roots() -> List[Tuple[str, Path]]:
    roots = list(DEFAULT_HIVE_ROOTS)
    plugin_dir = os.getenv("PLUGIN_DIR")
    if plugin_dir:
        roots = [
            (hive, Path(plugin_dir)) if hive == "aas" else (hive, path)
            for hive, path in roots
        ]
    raw = os.getenv("AAS_PLUGIN_ROOTS") or os.getenv("PLUGIN_ROOTS")
    if raw:
        for entry in raw.split(","):
            entry = entry.strip()
            if not entry:
                continue
            if "=" in entry:
                hive, path = entry.split("=", 1)
                hive = hive.strip().lower() or "custom"
            else:
                path = entry
                hive = Path(path).name.lower() or "custom"
            roots.append((hive, Path(path.strip())))

    seen: set[Tuple[str, Path]] = set()
    unique: List[Tuple[str, Path]] = []
    for hive, path in roots:
        key = (hive, path)
        if key in seen:
            continue
        seen.add(key)
        unique.append((hive, path))
    return unique


def get_hive_roots() -> List[Tuple[str, Path]]:
    return _iter_hive_roots()


def _split_plugin_id(plugin_id: str, known_hives: Optional[set[str]] = None) -> Tuple[Optional[str], str]:
    if "." not in plugin_id:
        return None, plugin_id
    prefix, rest = plugin_id.split(".", 1)
    if known_hives is None or prefix in known_hives:
        return prefix, rest
    return None, plugin_id


def resolve_plugin_path(plugin_id: str) -> Optional[Path]:
    roots = _iter_hive_roots()
    hive_names = {h for h, _ in roots}
    hive, local_name = _split_plugin_id(plugin_id, hive_names)
    candidates: List[Path] = []
    for root_hive, root in roots:
        if hive and root_hive != hive:
            continue
        candidates.append(root / local_name)
    if not candidates:
        candidates.append(Path("plugins") / plugin_id)
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def group_plugins_by_hive(
    plugins: Optional[List["PluginMeta"]] = None,
) -> Dict[str, List["PluginMeta"]]:
    if plugins is None:
        plugins = get_plugin_registry()
    grouped: Dict[str, List["PluginMeta"]] = {}
    for meta in plugins:
        grouped.setdefault(meta.hive or "aas", []).append(meta)
    return grouped


def _load_manifest_plugins(root: Path, default_hive: str) -> Dict[str, PluginMeta]:
    """Load plugins using the canonical manifest loader."""
    registry: Dict[str, PluginMeta] = {}
    if not root.exists():
        return registry
    for plugin_dir in root.iterdir():
        if not plugin_dir.is_dir():
            continue
        name = plugin_dir.name
        if name.startswith(".") or name.startswith("_") or name == "__pycache__":
            continue
        try:
            manifest = load_manifest(plugin_dir)
            if not manifest:
                continue
            plugin_name = manifest.get("name") or name
            enabled = bool(manifest.get("enabled", True))
            hive_meta = get_hive_metadata(manifest)
            hive = (hive_meta.get("hive") or default_hive or "aas").strip()
            visibility = str(hive_meta.get("visibility") or "global").lower()
            exports = hive_meta.get("exports") or []
            if not isinstance(exports, list):
                exports = [str(exports)]
            kernel = hive_meta.get("kernel")
            plugin_id = _namespace_plugin_id(hive, plugin_name)
            entry = manifest.get("entry")
            entry_point = None
            path = plugin_dir
            if entry:
                entry_path = plugin_dir / entry
                if ":" in entry and not entry_path.exists():
                    entry_point = entry
                else:
                    path = entry_path
            if plugin_id in registry:
                logger.warning(
                    f"Duplicate plugin id detected ({plugin_id}); skipping {plugin_dir}"
                )
                continue
            registry[plugin_id] = PluginMeta(
                name=plugin_id,
                path=Path(path),
                enabled=enabled,
                description=manifest.get("description", ""),
                entry_point=entry_point,
                root=plugin_dir if entry_point else None,
                hive=hive,
                visibility=visibility,
                exports=[str(item) for item in exports if item],
                kernel=str(kernel) if kernel else None,
                local_name=plugin_name,
            )
        except Exception as e:
            logger.warning(f"Failed to load plugin manifest for {plugin_dir}: {e}")
    return registry


def get_plugin_registry(
    extra: Optional[Dict[str, PluginMeta]] = None,
) -> List[PluginMeta]:
    """Return the current registry, merging any extra entries."""
    registry = DEFAULT_PLUGINS.copy()
    for hive, root in _iter_hive_roots():
        manifest_plugins = _load_manifest_plugins(root, default_hive=hive)
        registry.update(manifest_plugins)
    if extra:
        registry.update(extra)
    # Only return enabled plugins
    return [p for p in registry.values() if p.enabled]


def safe_import_plugin(plugin: PluginMeta):
    """
    Try to import a plugin module from the provided path.
    Returns the module or None on failure, logging a warning instead of raising.
    """
    try:
        if plugin.entry_point:
            module_name, _, attr = plugin.entry_point.partition(":")
            if module_name:
                if plugin.root and str(plugin.root.parent) not in sys.path:
                    sys.path.insert(0, str(plugin.root.parent))
                module = importlib.import_module(module_name)
                return getattr(module, attr) if attr else module
        if not plugin.path.exists():
            logger.warning(f"Plugin path missing: {plugin.path}")
            return None
        module_name = plugin.name.replace(".", "_")
        if str(plugin.path.parent) not in sys.path:
            sys.path.insert(0, str(plugin.path.parent))
        spec = importlib.util.spec_from_file_location(module_name, plugin.path)
        if spec and spec.loader:
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)  # type: ignore
            logger.debug(f"Loaded plugin module: {plugin.name} ({plugin.path})")
            return module
    except Exception as e:
        logger.warning(f"Failed to load plugin {plugin.name}: {e}")
    return None


def summarize_plugins(plugins: List[PluginMeta]) -> List[dict]:
    """Return metadata summaries for UI/CLI consumption."""
    return [
        {
            "name": p.name,
            "path": str(p.path),
            "enabled": p.enabled,
            "description": p.description,
            "hive": p.hive,
            "visibility": p.visibility,
        }
        for p in plugins
    ]
