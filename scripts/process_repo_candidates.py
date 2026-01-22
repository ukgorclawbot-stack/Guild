#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from loguru import logger

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.mimic_manager import MimicManager
from core.plugin_template_generator import PluginTemplateGenerator
from core.unified_plugin_system import PluginType


CANDIDATES_PATH = Path("plugins/repositories_candidates.json")
PLUGINS_ROOT = Path("plugins")
CATALOG_PATH = Path("plugins/repositories.json")


@dataclass
class Candidate:
    full_name: str
    url: str
    category: str
    priority: str
    reason: str
    capabilities: Optional[List[str]] = None
    plugin_id: Optional[str] = None
    status: Optional[str] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Candidate":
        return cls(
            full_name=data.get("full_name") or "",
            url=data.get("url") or "",
            category=data.get("category") or "mimic",
            priority=data.get("priority") or "low",
            reason=data.get("reason") or "",
            capabilities=data.get("capabilities"),
            plugin_id=data.get("plugin_id"),
            status=data.get("status"),
        )


def _slugify(value: str) -> str:
    out = []
    prev_underscore = False
    for ch in value.lower():
        if ch.isalnum():
            out.append(ch)
            prev_underscore = False
        else:
            if not prev_underscore:
                out.append("_")
                prev_underscore = True
    slug = "".join(out).strip("_")
    return slug or "repo"


def _derive_plugin_id(candidate: Candidate) -> str:
    if candidate.plugin_id:
        return candidate.plugin_id
    repo_name = candidate.full_name.split("/")[-1] if candidate.full_name else ""
    base = _slugify(repo_name or candidate.url.rsplit("/", 1)[-1])
    suffix = "mimic" if candidate.category == "mimic" else "integration"
    plugin_id = base
    if (PLUGINS_ROOT / plugin_id).exists():
        plugin_id = f"{base}_{suffix}"
    return plugin_id


def _default_capabilities(candidate: Candidate) -> List[str]:
    if candidate.category == "integration":
        return ["External Integration", "Status Sync", "Command Bridge"]
    return ["Feature Extraction", "Workflow Automation", "Task Execution"]


def _load_candidates() -> Dict[str, Any]:
    if not CANDIDATES_PATH.exists():
        raise FileNotFoundError(f"Missing {CANDIDATES_PATH}")
    return json.loads(CANDIDATES_PATH.read_text(encoding="utf-8"))


def _select_candidate(
    data: Dict[str, Any], name: Optional[str]
) -> Optional[Dict[str, Any]]:
    candidates = data.get("candidates", [])
    if name:
        for entry in candidates:
            if entry.get("full_name") == name or entry.get("url") == name:
                return entry
        return None
    for entry in candidates:
        if entry.get("status") != "processed":
            return entry
    return None


async def _run_mimic_analysis(url: str) -> Dict[str, Any]:
    mm = MimicManager()
    return await mm.analyze_git_repo(url)


def _create_scaffold(candidate: Candidate, plugin_id: str) -> Path:
    generator = PluginTemplateGenerator()
    plugin_type = (
        PluginType.MIMIC if candidate.category == "mimic" else PluginType.INTEGRATION
    )
    capabilities = candidate.capabilities or _default_capabilities(candidate)
    description = candidate.reason or f"Plugin derived from {candidate.full_name}"
    return generator.generate_plugin_template(
        name=plugin_id,
        plugin_type=plugin_type,
        capabilities=capabilities,
        description=description,
        git_repository=candidate.url,
    )


def _update_candidate(
    entry: Dict[str, Any], plugin_dir: Path, mimic_result: Optional[Dict[str, Any]]
) -> None:
    entry["status"] = "processed"
    entry["processed_at"] = datetime.now(timezone.utc).isoformat()
    actions = entry.get("actions") or {}
    if mimic_result is not None:
        actions["mimic_analyze"] = (
            "queued" if mimic_result.get("status") == "success" else "failed"
        )
        actions["mimic_result"] = mimic_result
    actions["scaffold"] = "created"
    actions["plugin_dir"] = str(plugin_dir)
    entry["actions"] = actions


def _tune_plugin(plugin_id: str) -> bool:
    tune_script = REPO_ROOT / "scripts" / "tune_plugin_scaffolds.py"
    if not tune_script.exists():
        logger.warning("tune_plugin_scaffolds.py missing; skipping tuning")
        return False
    result = subprocess.run(
        [sys.executable, str(tune_script), "--plugin", plugin_id],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        logger.warning(f"Tuning failed for {plugin_id}: {result.stderr.strip()}")
        return False
    return True


def _update_integration_endpoints(plugin_id: str) -> bool:
    endpoint_script = REPO_ROOT / "scripts" / "update_integration_endpoints.py"
    if not endpoint_script.exists():
        logger.warning("update_integration_endpoints.py missing; skipping endpoints")
        return False
    result = subprocess.run(
        [sys.executable, str(endpoint_script), "--plugin", plugin_id, "--discover"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        logger.warning(
            f"Endpoint update failed for {plugin_id}: {result.stderr.strip()}"
        )
        return False
    return True


def _catalog_allowlist() -> set[str]:
    raw = os.getenv("PLUGIN_CATALOG_ALLOW_OWNERS", "aarogaming,aaroneous")
    return {owner.strip().lower() for owner in raw.split(",") if owner.strip()}


def _repo_owner(candidate: Candidate) -> str:
    if candidate.full_name and "/" in candidate.full_name:
        return candidate.full_name.split("/", 1)[0].lower()
    if candidate.url:
        try:
            parts = candidate.url.rstrip("/").split("/")
            if len(parts) >= 2:
                return parts[-2].lower()
        except Exception:
            return ""
    return ""


def _upsert_catalog_entry(
    candidate: Candidate, plugin_id: str, allow_external: bool
) -> Dict[str, Any]:
    if not CATALOG_PATH.exists():
        catalog = {"version": 1, "plugins": []}
    else:
        catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    plugins = catalog.get("plugins", [])
    if not isinstance(plugins, list):
        plugins = []

    owner = _repo_owner(candidate)
    allowlist = _catalog_allowlist()
    allowed = allow_external or (owner in allowlist)
    if not allowed:
        return {"added": False, "reason": f"owner '{owner}' not in allowlist"}

    entry = {
        "id": plugin_id,
        "url": candidate.url,
        "ref": "main",
        "description": candidate.reason or "",
        "auto_update": owner in allowlist,
        "mimic_analysis": candidate.category == "mimic",
        "tags": ["candidate", candidate.category, owner or "external"],
    }

    updated = False
    for idx, existing in enumerate(plugins):
        if existing.get("id") == plugin_id:
            plugins[idx] = entry
            updated = True
            break
    if not updated:
        plugins.append(entry)

    catalog["version"] = catalog.get("version", 1)
    catalog["plugins"] = plugins
    CATALOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CATALOG_PATH.write_text(json.dumps(catalog, indent=2), encoding="utf-8")
    return {"added": True}


async def main() -> int:
    parser = argparse.ArgumentParser(description="Process next repo candidate.")
    parser.add_argument("--name", help="Process a specific full_name or URL.")
    parser.add_argument(
        "--dry-run", action="store_true", help="Show next candidate only."
    )
    parser.add_argument(
        "--allow-external-catalog",
        action="store_true",
        help="Allow catalog entries for non-allowlisted owners.",
    )
    parser.add_argument(
        "--backfill-catalog",
        action="store_true",
        help="Upsert catalog entries for all candidates.",
    )
    args = parser.parse_args()

    data = _load_candidates()
    if args.backfill_catalog:
        updated = 0
        for entry in data.get("candidates", []):
            candidate = Candidate.from_dict(entry)
            if not candidate.url:
                continue
            plugin_id = entry.get("plugin_id") or _derive_plugin_id(candidate)
            result = _upsert_catalog_entry(
                candidate, plugin_id, args.allow_external_catalog
            )
            actions = entry.get("actions") or {}
            actions["catalog_added"] = result.get("added", False)
            if result.get("reason"):
                actions["catalog_reason"] = result["reason"]
            entry["actions"] = actions
            entry["plugin_id"] = plugin_id
            if result.get("added"):
                updated += 1
        CANDIDATES_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
        logger.success(f"Catalog backfill complete: {updated} entries updated")
        return 0
    entry = _select_candidate(data, args.name)
    if not entry:
        logger.info("No pending candidates found.")
        return 0

    candidate = Candidate.from_dict(entry)
    if args.dry_run:
        logger.info(f"Next candidate: {candidate.full_name} ({candidate.category})")
        return 0

    plugin_id = _derive_plugin_id(candidate)
    plugin_dir = _create_scaffold(candidate, plugin_id)

    mimic_result = None
    if candidate.category == "mimic":
        mimic_result = await _run_mimic_analysis(candidate.url)

    tuned = _tune_plugin(plugin_id)
    endpoints_updated = False
    if candidate.category == "integration":
        endpoints_updated = _update_integration_endpoints(plugin_id)
    catalog_result = _upsert_catalog_entry(
        candidate, plugin_id, args.allow_external_catalog
    )

    entry["plugin_id"] = plugin_id
    _update_candidate(entry, plugin_dir, mimic_result)
    actions = entry.get("actions") or {}
    actions["tuned"] = tuned
    actions["endpoints_updated"] = endpoints_updated
    actions["catalog_added"] = catalog_result.get("added", False)
    if catalog_result.get("reason"):
        actions["catalog_reason"] = catalog_result["reason"]
    entry["actions"] = actions
    CANDIDATES_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")

    logger.success(f"Processed {candidate.full_name} -> {plugin_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(__import__("asyncio").run(main()))
