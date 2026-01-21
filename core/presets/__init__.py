"""Preset bundles for shared AI functions."""

try:
    from core.presets import batch_bundle
except Exception:  # pragma: no cover
    batch_bundle = None

try:
    from core.presets import coordination_bundle
except Exception:  # pragma: no cover
    coordination_bundle = None

try:
    from core.presets import home_automation_bundle
except Exception:  # pragma: no cover
    home_automation_bundle = None

try:
    from core.presets import knowledge_bundle
except Exception:  # pragma: no cover
    knowledge_bundle = None

try:
    from core.presets import mcp_bundle
except Exception:  # pragma: no cover
    mcp_bundle = None

try:
    from core.presets import merlin_bundle
except Exception:  # pragma: no cover
    merlin_bundle = None

try:
    from core.presets import monitoring_bundle
except Exception:  # pragma: no cover
    monitoring_bundle = None

try:
    from core.presets import remote_access_bundle
except Exception:  # pragma: no cover
    remote_access_bundle = None

try:
    from core.presets import research_bundle
except Exception:  # pragma: no cover
    research_bundle = None

__all__ = [
    "batch_bundle",
    "coordination_bundle",
    "home_automation_bundle",
    "knowledge_bundle",
    "mcp_bundle",
    "merlin_bundle",
    "monitoring_bundle",
    "remote_access_bundle",
    "research_bundle",
]
