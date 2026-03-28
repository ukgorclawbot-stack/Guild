"""Fallback strategies for knowledge_ingest plugin."""

from typing import Any, Dict, List, Optional


class FallbackStrategies:
    """Fallback strategies for knowledge_ingest."""

    @staticmethod
    def handle_ingest_failure() -> Dict[str, Any]:
        """Return safe default on ingest failure."""
        return {
            "status": "fallback",
            "ingested": False,
            "documents": [],
            "error_handled": True,
        }

    @staticmethod
    def handle_parse_failure(source: str) -> Dict[str, Any]:
        """Return partial result on parse failure."""
        return {
            "status": "partial",
            "source": source,
            "content": None,
            "metadata": {"parse_failed": True},
        }

    @staticmethod
    def handle_extraction_failure() -> Dict[str, Any]:
        """Return empty extraction result on failure."""
        return {
            "status": "fallback",
            "extracted_text": "",
            "entities": [],
            "chunks": [],
        }

    @staticmethod
    def get_default_document_metadata() -> Dict[str, Any]:
        """Return default document metadata."""
        return {
            "source": "unknown",
            "format": "unknown",
            "size": 0,
            "processed": False,
            "fallback": True,
        }

    @staticmethod
    def handle_batch_ingest_failure(
        successful: List[str], failed: List[str]
    ) -> Dict[str, Any]:
        """Handle partial batch ingest failure."""
        return {
            "status": "partial_success",
            "successful_count": len(successful),
            "failed_count": len(failed),
            "successful_sources": successful,
            "failed_sources": failed,
        }
