"""Intent router plugin."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from loguru import logger

from core.plugin_manifest import load_manifest


class PluginIntentRouter:
    id = "plugin_intent_router"
    version = "0.1.0"
    capabilities = ["intent.classify", "intent.route", "intent.explain"]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub

    def commands(self) -> Dict[str, Any]:
        return {
            "intent.classify": self.classify,
            "intent.route": self.route,
            "intent.explain": self.explain,
        }

    def classify(self, intent: str) -> Dict[str, Any]:
        tokens = _tokenize(intent)
        return {"ok": True, "tokens": tokens}

    def route(self, intent: str) -> Dict[str, Any]:
        tokens = _tokenize(intent)
        catalog = _collect_capabilities(self.hub)
        match = _match_intent(tokens, catalog)
        if not match:
            return {"ok": False, "error": "no match"}
        plugin_id, capability, score = match
        return {
            "ok": True,
            "plugin": plugin_id,
            "capability": capability,
            "confidence": round(score, 2),
        }

    def explain(self, intent: str) -> Dict[str, Any]:
        tokens = _tokenize(intent)
        catalog = _collect_capabilities(self.hub)
        match = _match_intent(tokens, catalog)
        if not match:
            return {"ok": False, "error": "no match"}
        plugin_id, capability, score = match
        return {
            "ok": True,
            "plugin": plugin_id,
            "capability": capability,
            "confidence": round(score, 2),
            "tokens": tokens,
        }


def _tokenize(intent: str) -> List[str]:
    if not intent:
        return []
    tokens = [token.strip().lower() for token in intent.split()]
    return [token for token in tokens if token]


def _collect_capabilities(hub: Optional[Any]) -> List[Tuple[str, str]]:
    if hub and hasattr(hub, "plugin_inventory"):
        try:
            inventory = hub.plugin_inventory.list_nodes()
            pairs = []
            for node in inventory:
                for cap in node.get("capabilities", []) or []:
                    pairs.append((node.get("id"), cap))
            return pairs
        except Exception as exc:
            logger.debug(f"Intent router inventory failed: {exc}")
    return _scan_manifests()


def _scan_manifests() -> List[Tuple[str, str]]:
    pairs: List[Tuple[str, str]] = []
    root = Path("plugins")
    if not root.exists():
        return pairs
    for plugin_dir in root.iterdir():
        if not plugin_dir.is_dir():
            continue
        manifest = load_manifest(plugin_dir)
        if not manifest:
            continue
        plugin_id = manifest.get("name") or plugin_dir.name
        for cap in manifest.get("capabilities", []) or []:
            name = cap.get("name") if isinstance(cap, dict) else str(cap)
            if name:
                pairs.append((plugin_id, name))
    return pairs


def _match_intent(
    tokens: List[str],
    catalog: List[Tuple[str, str]],
) -> Optional[Tuple[str, str, float]]:
    if not tokens or not catalog:
        return None
    best: Optional[Tuple[str, str, float]] = None
    for plugin_id, capability in catalog:
        score = _score_match(tokens, plugin_id, capability)
        if best is None or score > best[2]:
            best = (plugin_id, capability, score)
    if best and best[2] <= 0:
        return None
    return best


def _score_match(tokens: List[str], plugin_id: str, capability: str) -> float:
    score = 0.0
    cap_lower = capability.lower()
    plugin_lower = (plugin_id or "").lower()
    for token in tokens:
        if token in cap_lower:
            score += 1.0
        if token in plugin_lower:
            score += 0.6
    return score / max(1, len(tokens))


def register(hub: Optional[Any] = None) -> PluginIntentRouter:
    logger.debug("Intent router loaded")
    return PluginIntentRouter(hub)
