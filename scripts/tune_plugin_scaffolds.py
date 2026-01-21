#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

from loguru import logger

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.plugin_template_generator import PluginTemplateGenerator
from core.unified_plugin_system import PluginType


@dataclass
class PluginTuning:
    plugin_type: PluginType
    description: str
    capabilities: List[str]
    config_defaults: Dict[str, object]
    config_types: Dict[str, str]


def _schema_for(types: Dict[str, str]) -> Dict[str, object]:
    properties = {}
    for key, typ in types.items():
        properties[key] = {"type": typ}
    return {
        "type": "object",
        "properties": properties,
        "additionalProperties": True,
    }


PLUGIN_TUNING: Dict[str, PluginTuning] = {
    "llm_router": PluginTuning(
        plugin_type=PluginType.MIMIC,
        description="LLM routing and fallback policies inspired by llm-router.",
        capabilities=[
            "Route LLM Request",
            "Select Model",
            "Failover Policy",
            "Route Metrics",
        ],
        config_defaults={
            "default_provider": "",
            "fallback_provider": "",
            "timeout_s": 30,
            "max_retries": 1,
        },
        config_types={
            "default_provider": "string",
            "fallback_provider": "string",
            "timeout_s": "integer",
            "max_retries": "integer",
        },
    ),
    "playwright_automation": PluginTuning(
        plugin_type=PluginType.MIMIC,
        description="Browser automation plugin inspired by Playwright workflows.",
        capabilities=[
            "Run Browser Script",
            "Capture Screenshot",
            "Extract Content",
            "Run Scenario",
        ],
        config_defaults={
            "browser": "chromium",
            "headless": True,
            "timeout_s": 30,
            "viewport": "1280x720",
        },
        config_types={
            "browser": "string",
            "headless": "boolean",
            "timeout_s": "integer",
            "viewport": "string",
        },
    ),
    "n8n": PluginTuning(
        plugin_type=PluginType.MIMIC,
        description="Workflow automation plugin inspired by n8n.",
        capabilities=[
            "Trigger Workflow",
            "List Workflows",
            "Get Execution Status",
        ],
        config_defaults={
            "base_url": "",
            "api_key_env": "N8N_API_KEY",
            "timeout_s": 30,
        },
        config_types={
            "base_url": "string",
            "api_key_env": "string",
            "timeout_s": "integer",
        },
    ),
    "flow_launcher": PluginTuning(
        plugin_type=PluginType.MIMIC,
        description="Launcher automation plugin inspired by Flow.Launcher.",
        capabilities=[
            "Query Launcher",
            "Launch Item",
            "Refresh Index",
        ],
        config_defaults={
            "launcher_path": "",
            "allow_fuzzy": True,
            "timeout_s": 10,
        },
        config_types={
            "launcher_path": "string",
            "allow_fuzzy": "boolean",
            "timeout_s": "integer",
        },
    ),
    "buzz": PluginTuning(
        plugin_type=PluginType.MIMIC,
        description="Audio transcription plugin inspired by buzz.",
        capabilities=[
            "Transcribe Audio",
            "Detect Language",
            "Export Transcript",
        ],
        config_defaults={
            "model": "base",
            "language": "auto",
            "device": "cpu",
            "output_format": "txt",
        },
        config_types={
            "model": "string",
            "language": "string",
            "device": "string",
            "output_format": "string",
        },
    ),
    "aider_split_install": PluginTuning(
        plugin_type=PluginType.MIMIC,
        description="Repo prep and patch workflows inspired by aider_split_install.",
        capabilities=[
            "Prepare Repo",
            "Apply Patch Set",
            "Run Validation",
        ],
        config_defaults={
            "template_path": "",
            "venv_path": "",
            "timeout_s": 60,
        },
        config_types={
            "template_path": "string",
            "venv_path": "string",
            "timeout_s": "integer",
        },
    ),
    "lingo_dev": PluginTuning(
        plugin_type=PluginType.MIMIC,
        description="Localization sync plugin inspired by lingo.dev.",
        capabilities=[
            "Extract Strings",
            "Sync Localization",
            "Apply Translations",
        ],
        config_defaults={
            "base_url": "",
            "api_key_env": "LINGO_API_KEY",
            "project_id": "",
            "timeout_s": 30,
        },
        config_types={
            "base_url": "string",
            "api_key_env": "string",
            "project_id": "string",
            "timeout_s": "integer",
        },
    ),
    "pathway": PluginTuning(
        plugin_type=PluginType.MIMIC,
        description="Streaming data pipeline plugin inspired by Pathway.",
        capabilities=[
            "Create Pipeline",
            "Run Pipeline",
            "Stream Updates",
        ],
        config_defaults={
            "base_url": "",
            "api_key_env": "PATHWAY_API_KEY",
            "pipeline_id": "",
            "timeout_s": 30,
        },
        config_types={
            "base_url": "string",
            "api_key_env": "string",
            "pipeline_id": "string",
            "timeout_s": "integer",
        },
    ),
    "go2rtc": PluginTuning(
        plugin_type=PluginType.INTEGRATION,
        description="Streaming bridge integration for go2rtc.",
        capabilities=[
            "List Streams",
            "Start Stream",
            "Stop Stream",
            "Stream Status",
        ],
        config_defaults={
            "base_url": "",
            "api_key_env": "GO2RTC_API_KEY",
            "timeout_s": 30,
            "endpoint_map": {},
        },
        config_types={
            "base_url": "string",
            "api_key_env": "string",
            "timeout_s": "integer",
            "endpoint_map": "object",
        },
    ),
    "sunshine": PluginTuning(
        plugin_type=PluginType.INTEGRATION,
        description="Sunshine streaming server integration.",
        capabilities=[
            "Host Status",
            "Start Session",
            "Stop Session",
            "Session Status",
        ],
        config_defaults={
            "base_url": "",
            "api_key_env": "SUNSHINE_API_KEY",
            "timeout_s": 30,
            "endpoint_map": {},
        },
        config_types={
            "base_url": "string",
            "api_key_env": "string",
            "timeout_s": "integer",
            "endpoint_map": "object",
        },
    ),
    "transformers": PluginTuning(
        plugin_type=PluginType.INTEGRATION,
        description="Transformers inference integration.",
        capabilities=[
            "Load Model",
            "Run Inference",
            "List Models",
        ],
        config_defaults={
            "model_id": "",
            "device": "cpu",
            "timeout_s": 30,
            "endpoint_map": {},
        },
        config_types={
            "model_id": "string",
            "device": "string",
            "timeout_s": "integer",
            "endpoint_map": "object",
        },
    ),
    "plane": PluginTuning(
        plugin_type=PluginType.INTEGRATION,
        description="Plane project management integration.",
        capabilities=[
            "List Projects",
            "Create Issue",
            "Update Issue",
        ],
        config_defaults={
            "base_url": "",
            "api_key_env": "PLANE_API_KEY",
            "workspace_id": "",
            "timeout_s": 30,
            "endpoint_map": {},
        },
        config_types={
            "base_url": "string",
            "api_key_env": "string",
            "workspace_id": "string",
            "timeout_s": "integer",
            "endpoint_map": "object",
        },
    ),
    "rustdesk": PluginTuning(
        plugin_type=PluginType.INTEGRATION,
        description="RustDesk remote access integration.",
        capabilities=[
            "List Devices",
            "Start Session",
            "End Session",
            "Session Status",
        ],
        config_defaults={
            "base_url": "",
            "api_key_env": "RUSTDESK_API_KEY",
            "timeout_s": 30,
            "endpoint_map": {},
        },
        config_types={
            "base_url": "string",
            "api_key_env": "string",
            "timeout_s": "integer",
            "endpoint_map": "object",
        },
    ),
}


def _load_git_repo(plugin_dir: Path) -> Optional[str]:
    manifest_path = plugin_dir / "manifest.json"
    if not manifest_path.exists():
        return None
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    return data.get("git_repository")


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Tune plugin scaffolds.")
    parser.add_argument("--plugin", help="Tune a single plugin id.")
    args = parser.parse_args()

    generator = PluginTemplateGenerator()
    updated = 0

    items = PLUGIN_TUNING.items()
    if args.plugin:
        tuning = PLUGIN_TUNING.get(args.plugin)
        if not tuning:
            raise SystemExit(f"Unknown plugin id: {args.plugin}")
        items = [(args.plugin, tuning)]

    for plugin_id, tuning in items:
        plugin_dir = REPO_ROOT / "plugins" / plugin_id
        if not plugin_dir.exists():
            logger.warning(f"Missing plugin directory: {plugin_dir}")
            continue

        git_repo = _load_git_repo(plugin_dir)
        generator.generate_plugin_template(
            name=plugin_id,
            plugin_type=tuning.plugin_type,
            capabilities=tuning.capabilities,
            description=tuning.description,
            git_repository=git_repo,
        )

        manifest_path = plugin_dir / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["config_schema"] = _schema_for(tuning.config_types)
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

        config_path = plugin_dir / "config.json"
        config_payload = {
            "enabled": True,
            "log_level": "INFO",
            "settings": dict(tuning.config_defaults),
        }
        config_path.write_text(json.dumps(config_payload, indent=2), encoding="utf-8")

        updated += 1
        logger.info(f"Tuned {plugin_id}")

    logger.success(f"Tuned {updated} plugin scaffolds")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
