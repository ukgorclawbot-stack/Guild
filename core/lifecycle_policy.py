from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.paths import repo_root

VALID_CHANNELS = {"stable", "rc", "dev"}
CHANNEL_RANK = {"stable": 0, "rc": 1, "dev": 2}


def _normalize_channel(value: Any, *, fallback: str = "dev") -> str:
    text = str(value or "").strip().lower()
    if text in VALID_CHANNELS:
        return text
    state_rank_map = {
        "stable": "stable",
        "versioned": "rc",
        "verified": "rc",
        "tested": "rc",
        "in_development": "dev",
        "none": "dev",
    }
    if text in state_rank_map:
        return state_rank_map[text]
    return fallback


def _resolve_index_path(path: Path | str) -> Path:
    candidate = Path(path)
    if candidate.is_absolute():
        return candidate
    return (repo_root() / candidate).resolve()


@dataclass
class LifecyclePolicy:
    required_channel: str = "stable"
    allow_unlisted: bool = False
    channels_by_provider: Dict[str, str] = field(default_factory=dict)

    def allows_channel(self, channel: str) -> bool:
        required_rank = CHANNEL_RANK.get(self.required_channel, CHANNEL_RANK["stable"])
        channel_rank = CHANNEL_RANK.get(channel, CHANNEL_RANK["dev"])
        return channel_rank <= required_rank

    def channel_for_provider(self, provider: str) -> Optional[str]:
        return self.channels_by_provider.get(provider.strip())


@dataclass
class FilterResult:
    allowed: List[Any]
    blocked: Dict[str, str]


class LifecyclePolicyLoader:
    def __init__(self) -> None:
        self._cached_path: Optional[Path] = None
        self._cached_mtime_ns: Optional[int] = None
        self._cached_policy: Optional[LifecyclePolicy] = None

    def load(
        self,
        *,
        index_path: Path | str,
        required_channel: str,
        allow_unlisted: bool,
    ) -> LifecyclePolicy:
        resolved = _resolve_index_path(index_path)
        if not resolved.exists():
            raise RuntimeError(f"Lifecycle index not found: {resolved}")

        stat = resolved.stat()
        normalized_required = _normalize_channel(required_channel, fallback="stable")

        if (
            self._cached_policy is not None
            and self._cached_path == resolved
            and self._cached_mtime_ns == stat.st_mtime_ns
            and self._cached_policy.required_channel == normalized_required
            and self._cached_policy.allow_unlisted == allow_unlisted
        ):
            return self._cached_policy

        try:
            payload = json.loads(resolved.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(
                f"Failed to load lifecycle index {resolved}: {exc}"
            ) from exc

        if not isinstance(payload, dict):
            raise RuntimeError("Lifecycle index payload must be a JSON object")

        components = payload.get("components")
        if not isinstance(components, list):
            raise RuntimeError("Lifecycle index missing 'components' array")

        channels_by_provider: Dict[str, str] = {}
        for component in components:
            if not isinstance(component, dict):
                continue
            component_id = str(component.get("id") or "").strip()
            local_name = str(component.get("local_name") or "").strip()
            provider_name = str(component.get("provider") or "").strip()
            aliases = component.get("aliases") or []
            if not isinstance(aliases, list):
                aliases = [aliases]

            channel = _normalize_channel(
                component.get("channel")
                or component.get("release_channel")
                or component.get("lifecycle_state"),
                fallback="dev",
            )

            candidates: List[str] = []
            for value in (component_id, provider_name, local_name):
                if value:
                    candidates.append(value)
            for alias in aliases:
                alias_text = str(alias).strip()
                if alias_text:
                    candidates.append(alias_text)
            if component_id.startswith("aas."):
                short_name = component_id.split(".", 1)[1]
                if short_name:
                    candidates.append(short_name)

            for name in candidates:
                channels_by_provider[name] = channel

        if not channels_by_provider:
            raise RuntimeError("Lifecycle index contains no provider channel mappings")

        policy = LifecyclePolicy(
            required_channel=normalized_required,
            allow_unlisted=allow_unlisted,
            channels_by_provider=channels_by_provider,
        )
        self._cached_path = resolved
        self._cached_mtime_ns = stat.st_mtime_ns
        self._cached_policy = policy
        return policy


def filter_providers_by_lifecycle(
    providers: List[Any], policy: LifecyclePolicy
) -> FilterResult:
    allowed: List[Any] = []
    blocked: Dict[str, str] = {}

    for provider in providers:
        provider_name = str(getattr(provider, "plugin", "")).strip()
        if not provider_name:
            blocked["<unknown>"] = "missing provider name"
            continue
        channel = policy.channel_for_provider(provider_name)
        if channel is None:
            if policy.allow_unlisted:
                allowed.append(provider)
                continue
            blocked[provider_name] = "provider missing lifecycle channel mapping"
            continue
        if not policy.allows_channel(channel):
            blocked[provider_name] = (
                f"provider channel '{channel}' exceeds required '{policy.required_channel}'"
            )
            continue
        allowed.append(provider)

    return FilterResult(allowed=allowed, blocked=blocked)
