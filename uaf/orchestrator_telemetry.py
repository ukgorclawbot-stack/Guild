"""Telemetry emitter for policy orchestration signals (Phase 4)."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any, Dict, List, Optional

from uaf.logging import logger


@dataclass
class TelemetryEvent:
    """Simple telemetry envelope."""

    event_type: str
    payload: Dict[str, Any]

    def to_record(self) -> Dict[str, Any]:
        return {
            "event_type": self.event_type,
            "ts_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            **self.payload,
        }


class OrchestratorTelemetry:
    """Emit policy orchestration telemetry to structured logs + jsonl sink."""

    def __init__(self, sink_path: Optional[Path] = None):
        raw_path = os.getenv("AAS_ORCHESTRATOR_TELEMETRY_PATH")
        if sink_path is not None:
            self.sink_path = sink_path
        elif raw_path:
            self.sink_path = Path(raw_path)
        else:
            self.sink_path = Path(".opencode") / "runs" / "telemetry" / "orchestrator_events.jsonl"
        self._lock = Lock()

    def _emit(self, event: TelemetryEvent) -> None:
        record = event.to_record()

        # Structured log for Chimera V2 ingestion path.
        try:
            logger.info(json.dumps(record, sort_keys=True))
        except Exception:
            pass

        # Durable local jsonl sink for KPI rollups.
        try:
            with self._lock:
                self.sink_path.parent.mkdir(parents=True, exist_ok=True)
                with self.sink_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(record, sort_keys=True) + "\n")
        except Exception:
            # Telemetry must never block orchestration.
            pass

    def emit_routing_decision(
        self,
        *,
        task_id: str,
        policy_profile: str,
        selected_model: str,
        fallback_chain: List[str],
        estimated_cost: Optional[float] = None,
        repo_type: Optional[str] = None,
        result: str = "selected",
    ) -> None:
        self._emit(
            TelemetryEvent(
                event_type="routing_decision",
                payload={
                    "task_id": task_id,
                    "policy_profile": policy_profile,
                    "selected_model": selected_model,
                    "fallback_chain": fallback_chain,
                    "estimated_cost": estimated_cost,
                    "repo_type": repo_type,
                    "result": result,
                },
            )
        )

    def emit_budget_allocation(
        self,
        *,
        task_id: str,
        tenant_id: str,
        estimated_cost: float,
        actual_spend: Optional[float],
        result: str,
        allocation_id: Optional[str] = None,
    ) -> None:
        self._emit(
            TelemetryEvent(
                event_type="budget_allocation",
                payload={
                    "task_id": task_id,
                    "tenant_id": tenant_id,
                    "estimated_cost": estimated_cost,
                    "actual_spend": actual_spend,
                    "result": result,
                    "allocation_id": allocation_id,
                },
            )
        )

    def emit_gate_result(
        self,
        *,
        task_id: str,
        gate_name: str,
        passed: bool,
        duration_ms: int,
        failure_reason: Optional[str] = None,
    ) -> None:
        self._emit(
            TelemetryEvent(
                event_type="gate_result",
                payload={
                    "task_id": task_id,
                    "gate_name": gate_name,
                    "passed": passed,
                    "duration_ms": duration_ms,
                    "failure_reason": failure_reason,
                },
            )
        )


_TELEMETRY_SINGLETON: Optional[OrchestratorTelemetry] = None


def get_orchestrator_telemetry() -> OrchestratorTelemetry:
    """Singleton accessor to avoid repeated sink initialization."""
    global _TELEMETRY_SINGLETON
    if _TELEMETRY_SINGLETON is None:
        _TELEMETRY_SINGLETON = OrchestratorTelemetry()
    return _TELEMETRY_SINGLETON
