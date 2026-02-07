"""Multi-Modal Research Agent.

Deprecated import location.

This module remains as a compatibility shim. The canonical implementation lives
in `core/multimodal_research_agent.py` so `core/` does not import from `plugins/`.
"""

from __future__ import annotations

from core.multimodal_research_agent import (  # noqa: F401
    MultiModalResearchAgent,
    ResearchReport,
    ResearchSource,
)
