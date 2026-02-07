"""
Knowledge Ingest - wraps core.knowledge_manager for ingestion/search.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class KnowledgeState:
    initialized: bool = False


class KnowledgeIngestPlugin:
    id = "knowledge_ingest"
    version = "0.1.0"
    capabilities = [
        "knowledge.ingest",
        "knowledge.search",
        "knowledge.health",
    ]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub
        self.state = KnowledgeState()
        self._manager = _get_knowledge_manager()

    def commands(self) -> Dict[str, Any]:
        return {
            "knowledge.ingest": self.ingest,
            "knowledge.search": self.search,
            "knowledge.health": self.health,
        }

    def health(self) -> Dict[str, Any]:
        return {
            "ok": self._manager is not None,
            "plugin": self.id,
            "initialized": self.state.initialized,
        }

    def ingest(
        self,
        content: str,
        doc_id: str,
        doc_type: str = "document",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if self._manager is None:
            return {"ok": False, "error": "knowledge manager unavailable"}
        if not content or not doc_id:
            return {"ok": False, "error": "content and doc_id are required"}
        nodes = self._manager.ingest_document(
            content=content,
            doc_id=doc_id,
            doc_type=doc_type,
            metadata=metadata or {},
        )
        self.state.initialized = True
        return {"ok": True, "nodes": [n.id for n in nodes], "count": len(nodes)}

    def search(
        self,
        query: str,
        limit: int = 5,
        node_type: Optional[str] = None,
        min_similarity: float = 0.1,
    ) -> Dict[str, Any]:
        if self._manager is None:
            return {"ok": False, "error": "knowledge manager unavailable"}
        if not query:
            return {"ok": False, "error": "query is required"}
        results = self._manager.semantic_search(
            query=query, limit=limit, node_type=node_type, min_similarity=min_similarity
        )
        self.state.initialized = True
        return {"ok": True, "results": results, "count": len(results)}


def _get_knowledge_manager():
    try:
        from core.knowledge_manager import KnowledgeManager

        return KnowledgeManager()
    except Exception:
        return None


def register(hub: Optional[Any] = None) -> KnowledgeIngestPlugin:
    return KnowledgeIngestPlugin(hub)
