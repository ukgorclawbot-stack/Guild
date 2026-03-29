"""Shared step-back telemetry summarization helpers."""

from __future__ import annotations

from typing import Any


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
            qualification = result.get("hardBlockQualification") or {}
            if isinstance(qualification, dict):
                values = [
                    bool(qualification.get("retriesExhausted")),
                    bool(qualification.get("alternativePathAttempted")),
                    bool(qualification.get("externalUnblockRequired")),
                    bool(qualification.get("unblockInputsProvided")),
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
