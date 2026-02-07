from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional, Tuple, List

from loguru import logger

try:
    import tomllib
except ImportError:  # pragma: no cover
    import tomli as tomllib  # type: ignore[no-redef]


def _normalize_manifest_capabilities(
    raw: Any, *, warnings: List[str]
) -> list[dict[str, Any]]:
    if not raw:
        return []
    if isinstance(raw, list):
        normalized: list[dict[str, Any]] = []
        for item in raw:
            if isinstance(item, dict):
                name = (item.get("name") or "").strip()
                if not name:
                    warnings.append("Capability entry missing name; skipping")
                    continue
                capability = dict(item)
                if capability.get("schemaName") != "Capability":
                    capability["schemaName"] = "Capability"
                if not capability.get("schemaVersion"):
                    capability["schemaVersion"] = "1.0.0"
                if not capability.get("version"):
                    capability["version"] = "0.0.0"
                normalized.append(capability)
                continue
            name = str(item).strip()
            if name:
                normalized.append(
                    {
                        "schemaName": "Capability",
                        "schemaVersion": "1.0.0",
                        "name": name,
                        "version": "0.0.0",
                    }
                )
        return normalized
    return []


def _extract_hive_extension(raw: Dict[str, Any]) -> Dict[str, Any]:
    extensions = raw.get("extensions") or {}
    existing: Dict[str, Any] = {}
    if isinstance(extensions, dict):
        aas_ext = extensions.get("aas")
        if isinstance(aas_ext, dict):
            existing = dict(aas_ext)

    hive = raw.get("hive") or raw.get("module") or existing.get("hive")
    visibility = raw.get("visibility") or existing.get("visibility")
    exports = raw.get("exports") or raw.get("exported_capabilities") or existing.get(
        "exports"
    )
    kernel = raw.get("kernel") or raw.get("core") or existing.get("kernel")

    if exports is not None and not isinstance(exports, list):
        exports = [str(exports)]

    payload: Dict[str, Any] = {}
    if hive:
        payload["hive"] = str(hive)
    if visibility:
        payload["visibility"] = str(visibility)
    if exports is not None:
        payload["exports"] = list(exports)
    if kernel:
        payload["kernel"] = str(kernel)
    return payload


def _normalize_manifest(
    raw: Dict[str, Any], *, source: str, fallback_name: str
) -> Tuple[Dict[str, Any], List[str]]:
    warnings: List[str] = []
    schema_name = raw.get("schemaName")
    if not schema_name:
        warnings.append("schemaName missing; defaulted to PluginManifest")
        schema_name = "PluginManifest"
    elif schema_name != "PluginManifest":
        warnings.append("schemaName is not PluginManifest; defaulting")
        schema_name = "PluginManifest"
    schema_version = raw.get("schemaVersion")
    if not schema_version:
        warnings.append("schemaVersion missing; defaulted to 1.0.0")
        schema_version = "1.0.0"
    elif schema_version != "1.0.0":
        warnings.append("schemaVersion is not 1.0.0; defaulting")
        schema_version = "1.0.0"

    name = (raw.get("name") or fallback_name or "").strip()
    if not name:
        warnings.append("name missing; defaulted to directory name")
        name = fallback_name or "unknown"

    version = (raw.get("version") or "").strip()
    if not version:
        warnings.append("version missing; defaulted to 0.0.0")
        version = "0.0.0"

    entry = raw.get("entry") or raw.get("entry_point") or raw.get("path")
    if not entry:
        warnings.append("entry missing; defaulted to plugin.py")
        entry = "plugin.py"

    capabilities = _normalize_manifest_capabilities(
        raw.get("capabilities") or raw.get("provides") or [], warnings=warnings
    )
    if not capabilities:
        warnings.append("capabilities missing or empty")

    extensions = dict(raw.get("extensions") or {})
    hive_extension = _extract_hive_extension(raw)
    if hive_extension:
        aas_ext = extensions.get("aas")
        if not isinstance(aas_ext, dict):
            aas_ext = {}
        for key, value in hive_extension.items():
            aas_ext.setdefault(key, value)
        extensions["aas"] = aas_ext
    if source:
        extensions.setdefault(source, raw)

    manifest: Dict[str, Any] = {
        "schemaName": schema_name,
        "schemaVersion": schema_version,
        "name": name,
        "version": version,
        "description": raw.get("description", ""),
        "entry": entry,
        "type": raw.get("type") or "plugin",
        "enabled": raw.get("enabled", True),
        "owner": raw.get("owner"),
        "license": raw.get("license"),
        "repository": raw.get("repository") or raw.get("git_repository"),
        "capabilities": capabilities,
        "dependencies": raw.get("dependencies"),
        "interfaces": raw.get("interfaces"),
        "tags": raw.get("tags"),
        "configSchemaId": raw.get("configSchemaId"),
        "extensions": extensions,
    }
    manifest = {k: v for k, v in manifest.items() if v is not None}
    return manifest, warnings


def _load_simple_manifest(manifest_path: Path) -> Tuple[Dict[str, Any], List[str]]:
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    return _normalize_manifest(
        data,
        source=manifest_path.name,
        fallback_name=manifest_path.parent.name,
    )


def _load_pyproject_manifest(path: Path) -> Optional[Tuple[Dict[str, Any], List[str]]]:
    pyproject = path / "pyproject.toml"
    if not pyproject.exists():
        return None
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    project = data.get("project", {})
    entry_points = project.get("entry-points") or project.get("entry_points") or {}
    group = entry_points.get("aas.plugins") or {}
    if not group:
        return None
    tool_meta = data.get("tool", {}).get("aas", {}).get("plugin", {})
    entry_value = next(iter(group.values()))
    provides = tool_meta.get("provides", [])
    payload = {
        "schemaName": "PluginManifest",
        "schemaVersion": "1.0.0",
        "name": tool_meta.get("id") or project.get("name") or path.name,
        "version": project.get("version") or "0.0.0",
        "description": project.get("description") or tool_meta.get("name", ""),
        "entry": entry_value,
        "type": tool_meta.get("type", "plugin"),
        "enabled": tool_meta.get("enabled", True),
        "capabilities": provides,
        "extensions": {"tool.aas.plugin": tool_meta},
    }
    return _normalize_manifest(
        payload, source="pyproject.toml", fallback_name=path.name
    )


def _resolve_schema_root(start: Path) -> Optional[Path]:
    cursor = start.resolve()
    if cursor.is_file():
        cursor = cursor.parent
    for _ in range(6):
        candidate = cursor / "contracts" / "schema" / "plugin-manifest.v1.schema.json"
        if candidate.exists():
            return cursor
        if cursor.parent == cursor:
            break
        cursor = cursor.parent
    return None


def _validate_manifest_schema(
    manifest: Dict[str, Any], *, schema_root: Path
) -> Tuple[List[str], List[str]]:
    try:
        import jsonschema
    except ImportError:
        return [], ["jsonschema not installed; skipped strict validation"]

    try:
        manifest_schema = json.loads(
            (schema_root / "contracts/schema/plugin-manifest.v1.schema.json").read_text(
                encoding="utf-8"
            )
        )
        capability_schema = json.loads(
            (schema_root / "contracts/schema/capability.v1.schema.json").read_text(
                encoding="utf-8"
            )
        )
    except Exception as exc:
        return [f"Failed to load schema: {exc}"], []

    store = {
        manifest_schema.get("$id"): manifest_schema,
        capability_schema.get("$id"): capability_schema,
    }
    resolver = jsonschema.RefResolver.from_schema(manifest_schema, store=store)
    try:
        jsonschema.validate(
            instance=manifest, schema=manifest_schema, resolver=resolver
        )
        return [], []
    except jsonschema.ValidationError as exc:
        return [str(exc)], []


def load_manifest_report(
    path: Path,
) -> Tuple[Optional[Dict[str, Any]], List[str], List[str]]:
    if path.is_file() and path.suffix == ".py":
        path = path.parent
    manifest_path = path / "aas-plugin.json"
    if manifest_path.exists():
        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest, warnings = _normalize_manifest(
            raw, source=manifest_path.name, fallback_name=path.name
        )
        schema_root = _resolve_schema_root(path)
        if not schema_root:
            return (
                manifest,
                [],
                warnings + ["Schema root not found; skipped validation"],
            )
        errors, schema_warnings = _validate_manifest_schema(
            manifest, schema_root=schema_root
        )
        return manifest, errors, warnings + schema_warnings

    for candidate in ("plugin.manifest.json", "manifest.json"):
        candidate_path = path / candidate
        if candidate_path.exists():
            manifest, warnings = _load_simple_manifest(candidate_path)
            schema_root = _resolve_schema_root(path)
            if not schema_root:
                return (
                    manifest,
                    [],
                    warnings + ["Schema root not found; skipped validation"],
                )
            errors, schema_warnings = _validate_manifest_schema(
                manifest, schema_root=schema_root
            )
            return manifest, errors, warnings + schema_warnings

    pyproject_manifest = _load_pyproject_manifest(path)
    if pyproject_manifest:
        manifest, warnings = pyproject_manifest
        schema_root = _resolve_schema_root(path)
        if not schema_root:
            return (
                manifest,
                [],
                warnings + ["Schema root not found; skipped validation"],
            )
        errors, schema_warnings = _validate_manifest_schema(
            manifest, schema_root=schema_root
        )
        return manifest, errors, warnings + schema_warnings
    return None, [], []


def load_manifest(path: Path) -> Optional[Dict[str, Any]]:
    manifest, errors, warnings = load_manifest_report(path)
    if manifest is None:
        return None
    if warnings:
        logger.warning(
            "Manifest warnings for {}: {}",
            path,
            "; ".join(warnings),
        )
    if errors:
        logger.warning(
            "Manifest validation errors for {}: {}",
            path,
            "; ".join(errors),
        )
    return manifest


def get_hive_metadata(manifest: Dict[str, Any]) -> Dict[str, Any]:
    extensions = manifest.get("extensions") or {}
    if isinstance(extensions, dict):
        aas_ext = extensions.get("aas")
        if isinstance(aas_ext, dict):
            return dict(aas_ext)
    return {}
