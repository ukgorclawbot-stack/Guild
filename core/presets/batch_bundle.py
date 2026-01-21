"""
Batch preset bundle.

Shared helpers for OpenAI batch operations used by scripts and tools.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from loguru import logger

from core.batch_manager import BatchManager
from core.config import AASConfig, load_config


@dataclass
class BatchBundleContext:
    config: AASConfig
    batch_manager: BatchManager


def create_context(
    config: Optional[AASConfig] = None,
    batch_manager: Optional[BatchManager] = None,
) -> BatchBundleContext:
    resolved_config = config or load_config(use_db=False)
    resolved_manager = batch_manager or BatchManager(resolved_config)
    return BatchBundleContext(config=resolved_config, batch_manager=resolved_manager)


def get_batch_status(context: BatchBundleContext, batch_id: str) -> Dict[str, Any]:
    return context.batch_manager.get_batch_status(batch_id)


def get_batch_details(context: BatchBundleContext, batch_id: str) -> Dict[str, Any]:
    batch = context.batch_manager.client.batches.retrieve(batch_id)
    request_counts = _request_counts(getattr(batch, "request_counts", None))
    return {
        "id": batch.id,
        "status": batch.status,
        "created_at": batch.created_at,
        "completed_at": getattr(batch, "completed_at", None),
        "request_counts": request_counts,
        "output_file_id": getattr(batch, "output_file_id", None),
        "metadata": getattr(batch, "metadata", None),
    }


def download_batch_results(
    context: BatchBundleContext,
    output_file_id: str,
) -> List[Dict[str, Any]]:
    output_file_id = str(output_file_id)
    result_content = context.batch_manager.client.files.content(output_file_id)
    return parse_batch_results(result_content.text)


def retrieve_batch_results(
    context: BatchBundleContext,
    batch_id: str,
) -> Dict[str, Any]:
    details = get_batch_details(context, batch_id)
    if details["status"] != "completed":
        return {"batch": details, "results": []}
    output_file_id = details.get("output_file_id")
    if not output_file_id:
        raise ValueError("Batch has no output file ID")
    results = download_batch_results(context, output_file_id)
    return {"batch": details, "results": results}


def parse_batch_results(result_text: str) -> List[Dict[str, Any]]:
    results = []
    for line in result_text.strip().split("\n"):
        line = line.strip()
        if not line:
            continue
        try:
            results.append(json.loads(line))
        except Exception as e:
            logger.warning(f"Failed to parse batch result line: {e}")
    return results


def build_results_payload(
    batch_details: Dict[str, Any],
    results: List[Dict[str, Any]],
    task_id: Optional[str] = None,
) -> Dict[str, Any]:
    payload = {
        "batch_id": batch_details.get("id"),
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "request_counts": batch_details.get("request_counts", {}),
        "metadata": batch_details.get("metadata"),
        "results": results,
    }
    if task_id:
        payload["task_id"] = task_id
    return payload


def _request_counts(request_counts: Any) -> Dict[str, int]:
    return {
        "total": getattr(request_counts, "total", 0) if request_counts else 0,
        "completed": getattr(request_counts, "completed", 0) if request_counts else 0,
        "failed": getattr(request_counts, "failed", 0) if request_counts else 0,
    }
