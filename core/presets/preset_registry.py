"""
Preset registry for shared AI function bundles.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional

from core.presets import (
    batch_bundle,
    coordination_bundle,
    home_automation_bundle,
    knowledge_bundle,
    mcp_bundle,
    merlin_bundle,
    monitoring_bundle,
    remote_access_bundle,
    research_bundle,
)


@dataclass
class PresetEntry:
    name: str
    description: str
    bundle: object


def get_presets() -> Dict[str, PresetEntry]:
    return {
        "research": PresetEntry(
            name="research",
            description="Multi-modal research helpers (web search, vision, code, summaries)",
            bundle=research_bundle,
        ),
        "batch": PresetEntry(
            name="batch",
            description="Batch processing helpers for OpenAI batch operations",
            bundle=batch_bundle,
        ),
        "monitoring": PresetEntry(
            name="monitoring",
            description="Observability helpers for EventBus, Datadog, and OTEL",
            bundle=monitoring_bundle,
        ),
        "home_automation": PresetEntry(
            name="home_automation",
            description="MyFortress/HomeGateway control helpers",
            bundle=home_automation_bundle,
        ),
        "coordination": PresetEntry(
            name="coordination",
            description="Agent coordination helpers (locks, help requests, roster)",
            bundle=coordination_bundle,
        ),
        "knowledge": PresetEntry(
            name="knowledge",
            description="Knowledge graph helpers (patterns, solutions, thoughts)",
            bundle=knowledge_bundle,
        ),
        "merlin": PresetEntry(
            name="merlin",
            description="Merlin service helpers (chat, plugin runs)",
            bundle=merlin_bundle,
        ),
        "mcp": PresetEntry(
            name="mcp",
            description="MCP server ping helpers",
            bundle=mcp_bundle,
        ),
        "remote_access": PresetEntry(
            name="remote_access",
            description="Remote access audit and planning helpers",
            bundle=remote_access_bundle,
        ),
    }


def get_preset(name: str) -> Optional[PresetEntry]:
    return get_presets().get(name)
