"""Fallback strategies for vector_store plugin."""

from typing import Any, Dict, List, Optional


class FallbackStrategies:
    """Fallback strategies for vector_store."""

    @staticmethod
    def handle_search_failure() -> Dict[str, Any]:
        """Return empty search results on failure."""
        return {
            "status": "fallback",
            "results": [],
            "total": 0,
            "error_handled": True,
        }

    @staticmethod
    def handle_insert_failure(vectors: List[Any]) -> Dict[str, Any]:
        """Return insertion failure result."""
        return {
            "status": "fallback",
            "inserted": 0,
            "failed": len(vectors),
            "ids": [],
        }

    @staticmethod
    def handle_connection_failure() -> Dict[str, Any]:
        """Return connection failure status."""
        return {
            "status": "disconnected",
            "connected": False,
            "fallback_mode": True,
            "message": "Using cached results if available",
        }

    @staticmethod
    def get_cached_results(query_hash: str) -> Dict[str, Any]:
        """Return cached results placeholder."""
        return {
            "status": "cached",
            "query_hash": query_hash,
            "results": [],
            "stale": True,
        }

    @staticmethod
    def handle_dimension_mismatch(expected: int, received: int) -> Dict[str, Any]:
        """Handle dimension mismatch error."""
        return {
            "status": "error",
            "error_type": "dimension_mismatch",
            "expected_dimension": expected,
            "received_dimension": received,
            "message": f"Expected {expected} dimensions, got {received}",
        }
