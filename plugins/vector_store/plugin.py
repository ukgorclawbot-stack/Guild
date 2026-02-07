"""
Vector Store Plugin - minimal wrapper over KnowledgeManager vector storage.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class VectorState:
    initialized: bool = False


class VectorStorePlugin:
    id = "vector_store"
    version = "0.1.0"
    capabilities = [
        "vector.upsert",
        "vector.query",
        "vector.health",
    ]

    def __init__(self, hub: Optional[Any] = None) -> None:
        self.hub = hub
        self.state = VectorState()
        self._manager = _get_knowledge_manager()

    def commands(self) -> Dict[str, Any]:
        return {
            "vector.upsert": self.upsert,
            "vector.query": self.query,
            "vector.health": self.health,
        }

    def health(self) -> Dict[str, Any]:
        return {
            "ok": self._manager is not None,
            "plugin": self.id,
            "initialized": self.state.initialized,
        }

    def upsert(
        self,
        content: str,
        doc_id: str,
        doc_type: str = "vector",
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

    def query(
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


def register(hub: Optional[Any] = None) -> VectorStorePlugin:
    return VectorStorePlugin(hub)
