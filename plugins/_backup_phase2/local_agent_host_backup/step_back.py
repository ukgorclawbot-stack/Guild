"""Step-back classification and telemetry helpers."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class HardBlockQualification:
    retries_exhausted: bool
    alternative_path_attempted: bool
    external_unblock_required: bool
    unblock_inputs_provided: bool

    def as_dict(self) -> dict[str, bool]:
        return {
            "retriesExhausted": bool(self.retries_exhausted),
            "alternativePathAttempted": bool(self.alternative_path_attempted),
            "externalUnblockRequired": bool(self.external_unblock_required),
            "unblockInputsProvided": bool(self.unblock_inputs_provided),
        }

    def is_hard_block(self) -> bool:
        return (
            self.retries_exhausted
            and self.alternative_path_attempted
            and self.external_unblock_required
            and self.unblock_inputs_provided
        )


DEFAULT_FALLBACK_PLAYBOOKS_PATH = Path(
    "config/governance/step_back_fallback_playbooks.json"
)
REQUIRED_FALLBACK_PLAYBOOK_IDS = (
    "network_absence",
    "tool_absence",
    "dependency_absence",
)


def _clean_commands(values: list[Any] | None) -> list[str]:
    out: list[str] = []
    for item in values or []:
        cmd = str(item or "").strip()
        if cmd:
            out.append(cmd)
    return out


def load_fallback_playbooks(path: str | Path | None = None) -> dict[str, dict[str, Any]]:
    """Load fallback playbooks keyed by playbook id."""

    resolved = (
        Path(path).expanduser().resolve()
        if path is not None
        else DEFAULT_FALLBACK_PLAYBOOKS_PATH.resolve()
    )
    if not resolved.exists():
        return {}

    try:
        payload = json.loads(resolved.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if not isinstance(payload, dict):
        return {}

    out: dict[str, dict[str, Any]] = {}
    for item in payload.get("playbooks") or []:
        if not isinstance(item, dict):
            continue
        playbook_id = str(item.get("playbookId") or "").strip()
        if not playbook_id:
            continue
        out[playbook_id] = {
            "playbookId": playbook_id,
            "title": str(item.get("title") or "").strip(),
            "summary": str(item.get("summary") or "").strip(),
            "commands": _clean_commands(item.get("commands") if isinstance(item.get("commands"), list) else []),
            "manualActions": [
                str(x).strip()
                for x in (item.get("manualActions") or [])
                if str(x).strip()
            ],
        }
    return out


def infer_fallback_playbook_id(
    unblock_inputs: list[str] | None,
    *,
    external_unblock_required: bool,
) -> str | None:
    """Infer fallback playbook id from unblock hints."""

    values = [str(x).strip().lower() for x in (unblock_inputs or []) if str(x).strip()]
    if not values:
        return None

    blob = " ".join(values)
    network_patterns = (
        r"\bnetwork\b",
        r"\bdns\b",
        r"\bproxy\b",
        r"\btimeout\b",
        r"\bunreachable\b",
        r"\bconnection\b",
        r"\binternet\b",
    )
    tool_patterns = (
        r"\btool\b",
        r"\bbinary\b",
        r"\bcommand not found\b",
        r"\bexecutable\b",
        r"\brg\.exe\b",
        r"\bdocker\b",
        r"\blm studio\b",
    )
    dependency_patterns = (
        r"\bdependency\b",
        r"\bpackage\b",
        r"\bmodule\b",
        r"\bimport\b",
        r"\bpip\b",
        r"\bnpm\b",
        r"\bnuget\b",
        r"\blibrary\b",
    )

    if any(re.search(pattern, blob) for pattern in network_patterns):
        return "network_absence"
    if any(re.search(pattern, blob) for pattern in tool_patterns):
        return "tool_absence"
    if any(re.search(pattern, blob) for pattern in dependency_patterns):
        return "dependency_absence"
    if external_unblock_required:
        return "dependency_absence"
    return None


def resolve_step_back_command_plan(
    *,
    explicit_commands: list[str] | None,
    playbook_id: str | None,
    playbook_path: str | Path | None,
    unblock_inputs: list[str] | None,
    external_unblock_required: bool,
) -> dict[str, Any]:
    """Resolve step-back commands from explicit list or fallback playbook."""

    explicit = _clean_commands(explicit_commands)
    if explicit:
        return {
            "source": "explicit",
            "planId": None,
            "inferred": False,
            "commands": explicit,
            "title": "",
            "summary": "",
            "playbookPath": None,
            "availablePlans": [],
        }

    selected_id = str(playbook_id or "").strip() or None
    inferred = False
    if selected_id is None:
        selected_id = infer_fallback_playbook_id(
            unblock_inputs,
            external_unblock_required=external_unblock_required,
        )
        inferred = selected_id is not None

    playbooks_path = (
        Path(playbook_path).expanduser().resolve()
        if playbook_path is not None
        else DEFAULT_FALLBACK_PLAYBOOKS_PATH.resolve()
    )
    playbooks = load_fallback_playbooks(playbooks_path)
    available = sorted(playbooks.keys())

    if not selected_id:
        return {
            "source": "none",
            "planId": None,
            "inferred": False,
            "commands": [],
            "title": "",
            "summary": "",
            "playbookPath": str(playbooks_path),
            "availablePlans": available,
        }

    playbook = playbooks.get(selected_id)
    if not playbook:
        return {
            "source": "missing_playbook",
            "planId": selected_id,
            "inferred": inferred,
            "commands": [],
            "title": "",
            "summary": "",
            "playbookPath": str(playbooks_path),
            "availablePlans": available,
        }

    return {
        "source": "playbook",
        "planId": selected_id,
        "inferred": inferred,
        "commands": _clean_commands(playbook.get("commands")),
        "title": str(playbook.get("title") or ""),
        "summary": str(playbook.get("summary") or ""),
        "playbookPath": str(playbooks_path),
        "availablePlans": available,
    }


def classify_outcome(
    *,
    verify_overall: str,
    packet_state: str,
    qualification: HardBlockQualification,
) -> dict[str, Any]:
    """Classify current status into terminal/non-terminal orchestration states."""

    verify = (verify_overall or "unknown").strip().lower()
    state = (packet_state or "open").strip().lower()

    outcome = "in_progress"
    terminal = False
    recommendation = "continue"

    if state == "cancelled":
        return {"outcome": "cancelled", "terminal": True, "recommendation": "stop"}

    if verify == "passed":
        return {"outcome": "complete", "terminal": True, "recommendation": "stop"}

    if verify == "failed":
        if qualification.is_hard_block():
            return {
                "outcome": "hard_block",
                "terminal": True,
                "recommendation": "requires_external_unblock",
            }
        return {
            "outcome": "soft_block",
            "terminal": False,
            "recommendation": "step_back_retry",
        }

    if verify == "running":
        return {"outcome": "in_progress", "terminal": False, "recommendation": "continue"}

    if verify == "empty":
        if state == "done":
            return {"outcome": "complete", "terminal": True, "recommendation": "stop"}
        if state == "blocked":
            return {
                "outcome": "soft_block",
                "terminal": False,
                "recommendation": "step_back_retry",
            }
        return {"outcome": "in_progress", "terminal": False, "recommendation": "continue"}

    if state == "blocked":
        outcome = "soft_block"
        terminal = False
        recommendation = "step_back_retry"

    return {
        "outcome": outcome,
        "terminal": terminal,
        "recommendation": recommendation,
    }


def summarize_step_back_telemetry(trace_payloads: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate step-back outcomes from trace payloads."""

    traces_scanned = 0
    soft_block_cycles_total = 0
    traces_with_soft_block = 0
    recovered_after_soft_block = 0
    hard_block_total = 0
    complete_total = 0
    cancelled_total = 0
    in_progress_total = 0
    false_hard_block_signals = 0

    for trace in trace_payloads:
        if not isinstance(trace, dict):
            continue
        traces_scanned += 1

        history = trace.get("history") or []
        if not isinstance(history, list):
            history = []
        soft_count = 0
        for item in history:
            if not isinstance(item, dict):
                continue
            if str(item.get("outcome") or "").strip().lower() == "soft_block":
                soft_count += 1

        if soft_count > 0:
            traces_with_soft_block += 1
            soft_block_cycles_total += soft_count

        result = trace.get("result") or {}
        if not isinstance(result, dict):
            result = {}

        outcome = str(result.get("outcome") or "unknown").strip().lower()
        if outcome == "hard_block":
            hard_block_total += 1
            qual = result.get("hardBlockQualification") or {}
            if isinstance(qual, dict):
                values = [
                    bool(qual.get("retriesExhausted")),
                    bool(qual.get("alternativePathAttempted")),
                    bool(qual.get("externalUnblockRequired")),
                    bool(qual.get("unblockInputsProvided")),
                ]
                if not all(values):
                    false_hard_block_signals += 1
        elif outcome == "complete":
            complete_total += 1
            if soft_count > 0:
                recovered_after_soft_block += 1
        elif outcome == "cancelled":
            cancelled_total += 1
        elif outcome == "in_progress":
            in_progress_total += 1

    recovery_success_rate = 0.0
    if traces_with_soft_block > 0:
        recovery_success_rate = recovered_after_soft_block / traces_with_soft_block

    avg_soft_block_cycles = 0.0
    if traces_with_soft_block > 0:
        avg_soft_block_cycles = soft_block_cycles_total / traces_with_soft_block

    return {
        "tracesScanned": int(traces_scanned),
        "softBlockCyclesTotal": int(soft_block_cycles_total),
        "tracesWithSoftBlock": int(traces_with_soft_block),
        "recoveredAfterSoftBlock": int(recovered_after_soft_block),
        "recoverySuccessRate": float(recovery_success_rate),
        "avgSoftBlockCycles": float(avg_soft_block_cycles),
        "hardBlockTotal": int(hard_block_total),
        "completeTotal": int(complete_total),
        "cancelledTotal": int(cancelled_total),
        "inProgressTotal": int(in_progress_total),
        "falseHardBlockSignals": int(false_hard_block_signals),
    }
