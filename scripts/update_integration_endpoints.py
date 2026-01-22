#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, Any, Optional, Iterable
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from loguru import logger

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

CATALOG_PATH = REPO_ROOT / "scripts" / "integration_endpoint_catalog.json"
PLUGINS_ROOT = REPO_ROOT / "plugins"

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None


def _load_catalog() -> Dict[str, Any]:
    if not CATALOG_PATH.exists():
        raise FileNotFoundError(f"Missing catalog: {CATALOG_PATH}")
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


def _update_plugin(plugin_id: str, entry: Dict[str, Any]) -> bool:
    plugin_dir = PLUGINS_ROOT / plugin_id
    if not plugin_dir.exists():
        logger.warning(f"Missing plugin directory: {plugin_dir}")
        return False

    config_path = plugin_dir / "config.json"
    if config_path.exists():
        config = json.loads(config_path.read_text(encoding="utf-8"))
    else:
        config = {"enabled": True, "log_level": "INFO", "settings": {}}

    settings = config.get("settings") or {}
    if "base_url" in entry:
        settings["base_url"] = entry["base_url"]
    if "endpoint_map" in entry:
        settings["endpoint_map"] = entry["endpoint_map"]
    config["settings"] = settings
    config_path.write_text(json.dumps(config, indent=2), encoding="utf-8")
    return True


def _load_manifest(plugin_dir: Path) -> Optional[Dict[str, Any]]:
    manifest_path = plugin_dir / "manifest.json"
    if not manifest_path.exists():
        return None
    try:
        return json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None


def _parse_repo_info(repo_url: str) -> Optional[tuple[str, str]]:
    if not repo_url:
        return None
    cleaned = repo_url.rstrip("/")
    if cleaned.endswith(".git"):
        cleaned = cleaned[:-4]
    match = re.match(r"https?://github.com/([^/]+)/([^/]+)$", cleaned)
    if not match:
        return None
    return match.group(1), match.group(2)


def _candidate_spec_paths() -> Iterable[str]:
    return [
        "openapi.json",
        "openapi.yaml",
        "openapi.yml",
        "swagger.json",
        "swagger.yaml",
        "swagger.yml",
        "docs/openapi.json",
        "docs/openapi.yaml",
        "docs/api/openapi.json",
        "docs/api/openapi.yaml",
        "docs/api/swagger.json",
        "docs/api/swagger.yaml",
        "api/openapi.json",
        "api/openapi.yaml",
        "api/swagger.json",
        "api/swagger.yaml",
    ]


def _fetch_spec(repo_url: str) -> Optional[Dict[str, Any]]:
    parsed = _parse_repo_info(repo_url)
    if not parsed:
        return None
    owner, repo = parsed
    for branch in ("main", "master", "develop"):
        for path in _candidate_spec_paths():
            raw_url = (
                f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{path}"
            )
            try:
                req = Request(raw_url, headers={"User-Agent": "AAS-Endpoint"})
                with urlopen(req, timeout=15) as resp:
                    content = resp.read().decode("utf-8")
                if path.endswith(".json"):
                    return json.loads(content)
                if yaml is not None:
                    return yaml.safe_load(content)
            except (HTTPError, URLError, json.JSONDecodeError):
                continue
    return None


def _tokenize(text: str) -> set[str]:
    return {token for token in re.split(r"[^a-z0-9]+", text.lower()) if token}


def _operation_label(op: Dict[str, Any], path: str) -> str:
    parts = [op.get("summary"), op.get("operationId"), op.get("description"), path]
    return " ".join(part for part in parts if part)


def _score_operation(cap_tokens: set[str], op_tokens: set[str], method: str) -> float:
    score = len(cap_tokens & op_tokens)
    if method == "GET" and {"list", "get", "status"} & cap_tokens:
        score += 0.5
    return score


def _map_capabilities(spec: Dict[str, Any], capabilities: list[str]) -> Dict[str, Any]:
    endpoint_map: Dict[str, Any] = {}
    paths = spec.get("paths", {})
    for capability in capabilities:
        cap_tokens = _tokenize(capability)
        best = None
        best_score = 0.0
        for path, ops in paths.items():
            if not isinstance(ops, dict):
                continue
            for method, op in ops.items():
                if method.lower() not in {"get", "post", "put", "patch", "delete"}:
                    continue
                if not isinstance(op, dict):
                    continue
                label = _operation_label(op, path)
                score = _score_operation(cap_tokens, _tokenize(label), method.upper())
                if score > best_score:
                    best_score = score
                    best = (path, method.upper(), op)
        if best and best_score > 0:
            path, method, op = best
            params = op.get("parameters") or []
            query_params = [p for p in params if p.get("in") == "query"]
            path_params = [p for p in params if p.get("in") == "path"]
            endpoint_map[capability] = {
                "method": method,
                "path": path,
                "params_from_data": bool(query_params),
                "path_params_from_data": bool(path_params),
                "body_from_data": bool(op.get("requestBody")),
            }
    return endpoint_map


def _discover_entry(plugin_id: str, plugin_dir: Path) -> Optional[Dict[str, Any]]:
    manifest = _load_manifest(plugin_dir)
    if not manifest or manifest.get("plugin_type") != "integration":
        return None
    repo_url = manifest.get("git_repository")
    if not repo_url:
        return None
    spec = _fetch_spec(repo_url)
    if not spec:
        return None
    endpoint_map = _map_capabilities(spec, manifest.get("capabilities", []))
    if not endpoint_map:
        return None
    base_url = None
    servers = spec.get("servers") or []
    if servers:
        base_url = servers[0].get("url")
    return {
        "base_url": base_url or "",
        "endpoint_map": endpoint_map,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Update integration endpoint maps.")
    parser.add_argument("--plugin", help="Update a single plugin id.")
    parser.add_argument(
        "--discover",
        action="store_true",
        help="Discover endpoints from upstream specs.",
    )
    args = parser.parse_args()

    catalog = _load_catalog()
    plugins = catalog.get("plugins") or {}
    if not isinstance(plugins, dict):
        raise SystemExit("Invalid catalog format")

    updated = 0
    if args.plugin:
        entry = plugins.get(args.plugin)
        if not entry and args.discover:
            plugin_dir = PLUGINS_ROOT / args.plugin
            entry = _discover_entry(args.plugin, plugin_dir)
        if not entry:
            raise SystemExit(f"Unknown plugin id: {args.plugin}")
        if _update_plugin(args.plugin, entry):
            updated = 1
    else:
        for plugin_id, entry in plugins.items():
            if _update_plugin(plugin_id, entry):
                updated += 1
        if args.discover:
            for plugin_id in PLUGINS_ROOT.iterdir():
                if not plugin_id.is_dir():
                    continue
                if plugin_id.name in plugins:
                    continue
                entry = _discover_entry(plugin_id.name, plugin_id)
                if entry and _update_plugin(plugin_id.name, entry):
                    updated += 1

    logger.success(f"Updated endpoint maps for {updated} plugins")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
