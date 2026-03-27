#!/usr/bin/env python3
"""Build rolling trend status for usurper transport diagnostics."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_DIAGNOSTICS_JSON = Path("artifacts/diagnostics/usurper_transport_diagnostics.json")
DEFAULT_HISTORY_JSON = Path(
    "artifacts/diagnostics/usurper_transport_diagnostics_history.json"
)
DEFAULT_JSON_OUT = Path(
    "artifacts/diagnostics/usurper_transport_diagnostics_trend.json"
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Build transport diagnostics trend artifact from rolling diagnostics snapshots."
        )
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root path.",
    )
    parser.add_argument(
        "--diagnostics-json",
        type=Path,
        default=DEFAULT_DIAGNOSTICS_JSON,
        help=f"Current diagnostics JSON path (default: {DEFAULT_DIAGNOSTICS_JSON}).",
    )
    parser.add_argument(
        "--history-json",
        type=Path,
        default=DEFAULT_HISTORY_JSON,
        help=f"History JSON path (default: {DEFAULT_HISTORY_JSON}).",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=DEFAULT_JSON_OUT,
        help=f"Trend output JSON path (default: {DEFAULT_JSON_OUT}).",
    )
    parser.add_argument(
        "--window",
        type=int,
        default=5,
        help="Rolling window size for averages (default: 5).",
    )
    parser.add_argument(
        "--max-snapshots",
        type=int,
        default=120,
        help="Maximum snapshots retained in history (default: 120).",
    )
    parser.add_argument(
        "--min-success-rate",
        type=float,
        default=0.9,
        help="Success-rate threshold for degradation (default: 0.9).",
    )
    parser.add_argument(
        "--max-latency-ms",
        type=float,
        default=350.0,
        help="Latency threshold for degradation in milliseconds (default: 350).",
    )
    return parser.parse_args()


def _resolve(root: Path, path: Path) -> Path:
    if path.is_absolute():
        return path
    return root / path


def _load_json(path: Path) -> tuple[Any | None, str | None]:
    if not path.exists():
        return None, "missing"
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except Exception:
        return None, "invalid_json"


def _to_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _safe_ratio(numerator: float | None, denominator: float | None) -> float | None:
    if numerator is None or denominator in (None, 0.0):
        return None
    return numerator / denominator


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _extract_diagnostics(raw: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(raw, dict):
        return {}
    scoped = raw.get("diagnostics")
    if isinstance(scoped, dict):
        return {
            str(name): dict(entry)
            for name, entry in scoped.items()
            if isinstance(entry, dict)
        }
    return {
        str(name): dict(entry)
        for name, entry in raw.items()
        if isinstance(entry, dict)
    }


def _coerce_history(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return {
            "schemaName": "UsurperTransportDiagnosticsHistory",
            "schemaVersion": "1.0.0",
            "snapshots": [],
        }

    snapshots = raw.get("snapshots")
    if not isinstance(snapshots, list):
        snapshots = []

    normalized = []
    for entry in snapshots:
        if not isinstance(entry, dict):
            continue
        diagnostics = _extract_diagnostics(entry.get("diagnostics"))
        captured_epoch = _to_float(entry.get("capturedEpoch"))
        captured_utc = str(entry.get("capturedUtc") or "")
        normalized.append(
            {
                "capturedUtc": captured_utc or _now_utc(),
                "capturedEpoch": captured_epoch
                if captured_epoch is not None
                else datetime.now(timezone.utc).timestamp(),
                "diagnostics": diagnostics,
            }
        )

    normalized.sort(key=lambda item: float(item.get("capturedEpoch", 0.0)))
    return {
        "schemaName": "UsurperTransportDiagnosticsHistory",
        "schemaVersion": "1.0.0",
        "snapshots": normalized,
    }


def _counter_delta(current: float | None, previous: float | None) -> float | None:
    if current is None:
        return None
    if previous is None:
        return None
    if current >= previous:
        return current - previous
    return current


def _is_degraded(
    success_rate: float | None,
    latency_ms: float | None,
    min_success_rate: float,
    max_latency_ms: float,
) -> bool:
    if success_rate is not None and success_rate < min_success_rate:
        return True
    if latency_ms is not None and latency_ms > max_latency_ms:
        return True
    return False


def _cluster_lengths(flags: list[bool]) -> tuple[int, int]:
    max_cluster = 0
    running = 0
    for flag in flags:
        if flag:
            running += 1
            max_cluster = max(max_cluster, running)
        else:
            running = 0

    current_cluster = 0
    for flag in reversed(flags):
        if not flag:
            break
        current_cluster += 1
    return current_cluster, max_cluster


def _rolling_average(values: list[float | None], window: int) -> float | None:
    filtered = [value for value in values if value is not None]
    if not filtered:
        return None
    window = max(1, window)
    selected = filtered[-window:]
    return sum(selected) / float(len(selected))


def _build_trend(
    snapshots: list[dict[str, Any]],
    *,
    window: int,
    min_success_rate: float,
    max_latency_ms: float,
) -> dict[str, Any]:
    transport_names: set[str] = set()
    for snapshot in snapshots:
        diagnostics = _extract_diagnostics(snapshot.get("diagnostics"))
        transport_names.update(diagnostics.keys())

    per_transport: dict[str, dict[str, Any]] = {}
    watch_count = 0
    investigate_count = 0

    for name in sorted(transport_names):
        history_points: list[dict[str, Any]] = []
        for snapshot in snapshots:
            diagnostics = _extract_diagnostics(snapshot.get("diagnostics"))
            entry = diagnostics.get(name)
            if not isinstance(entry, dict):
                continue

            attempts = _to_float(entry.get("attempts"))
            successes = _to_float(entry.get("successes"))
            failures = _to_float(entry.get("failures"))
            success_rate = _to_float(entry.get("success_rate"))
            if success_rate is None:
                success_rate = _safe_ratio(successes, attempts)
            latency_ms = _to_float(entry.get("avg_latency_ms"))
            rank_score = _to_float(entry.get("rank_score"))

            history_points.append(
                {
                    "capturedUtc": str(snapshot.get("capturedUtc") or ""),
                    "capturedEpoch": _to_float(snapshot.get("capturedEpoch")),
                    "attempts": attempts,
                    "successes": successes,
                    "failures": failures,
                    "success_rate": success_rate,
                    "avg_latency_ms": latency_ms,
                    "rank_score": rank_score,
                }
            )

        latest = history_points[-1]
        previous = history_points[-2] if len(history_points) > 1 else None

        attempts_delta = _counter_delta(
            latest.get("attempts"),
            previous.get("attempts") if previous else None,
        )
        successes_delta = _counter_delta(
            latest.get("successes"),
            previous.get("successes") if previous else None,
        )
        failures_delta = _counter_delta(
            latest.get("failures"),
            previous.get("failures") if previous else None,
        )

        degraded_flags = [
            _is_degraded(
                point.get("success_rate"),
                point.get("avg_latency_ms"),
                min_success_rate,
                max_latency_ms,
            )
            for point in history_points
        ]
        current_cluster, max_cluster = _cluster_lengths(degraded_flags)

        success_values = [point.get("success_rate") for point in history_points]
        latency_values = [point.get("avg_latency_ms") for point in history_points]
        rolling_success = _rolling_average(success_values, window)
        rolling_latency = _rolling_average(latency_values, window)

        status = "healthy"
        if current_cluster >= 2 or max_cluster >= 3:
            status = "investigate"
            investigate_count += 1
        elif (
            current_cluster == 1
            or (rolling_success is not None and rolling_success < (min_success_rate + 0.03))
            or ((failures_delta or 0.0) > 0.0)
        ):
            status = "watch"
            watch_count += 1

        per_transport[name] = {
            "status": status,
            "latest": latest,
            "latestDelta": {
                "attempts": attempts_delta,
                "successes": successes_delta,
                "failures": failures_delta,
            },
            "rollingWindow": {
                "size": max(1, int(window)),
                "success_rate": round(rolling_success, 4)
                if rolling_success is not None
                else None,
                "avg_latency_ms": round(rolling_latency, 3)
                if rolling_latency is not None
                else None,
            },
            "degradation": {
                "currentClusterLength": current_cluster,
                "maxClusterLength": max_cluster,
                "thresholds": {
                    "minSuccessRate": min_success_rate,
                    "maxLatencyMs": max_latency_ms,
                },
            },
            "samples": len(history_points),
        }

    if investigate_count > 0:
        overall_status = "RED"
        recommendation = "investigate"
    elif watch_count > 0:
        overall_status = "YELLOW"
        recommendation = "monitor"
    else:
        overall_status = "GREEN"
        recommendation = "steady"

    return {
        "overallStatus": overall_status,
        "recommendation": recommendation,
        "summary": {
            "transportCount": len(per_transport),
            "investigateCount": investigate_count,
            "watchCount": watch_count,
            "healthyCount": max(0, len(per_transport) - investigate_count - watch_count),
            "historySnapshots": len(snapshots),
        },
        "perTransport": per_transport,
    }


def main() -> int:
    args = parse_args()
    root = args.repo_root.resolve()

    diagnostics_path = _resolve(root, args.diagnostics_json)
    history_path = _resolve(root, args.history_json)
    out_path = _resolve(root, args.json_out)

    warnings: list[str] = []
    errors: list[str] = []

    diagnostics_raw, diagnostics_err = _load_json(diagnostics_path)
    if diagnostics_err:
        warnings.append(f"diagnostics:{diagnostics_err}")
    diagnostics = _extract_diagnostics(diagnostics_raw)

    generated_epoch = None
    if isinstance(diagnostics_raw, dict):
        generated_epoch = _to_float(diagnostics_raw.get("generated_at"))

    history_raw, history_err = _load_json(history_path)
    if history_err and history_err != "missing":
        warnings.append(f"history:{history_err}")
    history_payload = _coerce_history(history_raw)
    snapshots = list(history_payload.get("snapshots", []))

    if diagnostics:
        snapshot_epoch = (
            generated_epoch if generated_epoch is not None else datetime.now(timezone.utc).timestamp()
        )
        snapshot = {
            "capturedUtc": datetime.fromtimestamp(
                snapshot_epoch, tz=timezone.utc
            ).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "capturedEpoch": snapshot_epoch,
            "diagnostics": diagnostics,
        }
        if snapshots:
            last_epoch = _to_float(snapshots[-1].get("capturedEpoch"))
            if last_epoch is not None and abs(last_epoch - snapshot_epoch) < 1e-9:
                snapshots[-1] = snapshot
            else:
                snapshots.append(snapshot)
        else:
            snapshots.append(snapshot)
    else:
        warnings.append("diagnostics:empty")

    max_snapshots = max(1, int(args.max_snapshots))
    snapshots = snapshots[-max_snapshots:]
    history_payload["snapshots"] = snapshots

    history_path.parent.mkdir(parents=True, exist_ok=True)
    history_path.write_text(json.dumps(history_payload, indent=2) + "\n", encoding="utf-8")

    min_success_rate = max(0.0, min(1.0, float(args.min_success_rate)))
    max_latency_ms = max(1.0, float(args.max_latency_ms))
    trend = _build_trend(
        snapshots,
        window=max(1, int(args.window)),
        min_success_rate=min_success_rate,
        max_latency_ms=max_latency_ms,
    )

    payload: dict[str, Any] = {
        "schemaName": "UsurperTransportDiagnosticsTrend",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "repoRoot": str(root),
        "inputs": {
            "diagnosticsJson": str(diagnostics_path),
            "historyJson": str(history_path),
        },
        "trend": trend,
        "warnings": warnings,
        "errors": errors,
        "ok": len(errors) == 0,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    summary = trend["summary"]
    print("usurper-transport-diagnostics-trend")
    print(f"overall_status: {trend['overallStatus']}")
    print(f"recommendation: {trend['recommendation']}")
    print(f"transport_count: {summary['transportCount']}")
    print(f"history_snapshots: {summary['historySnapshots']}")
    print(f"investigate_count: {summary['investigateCount']}")
    print(f"watch_count: {summary['watchCount']}")
    print(f"warnings: {len(warnings)}")
    print(f"errors: {len(errors)}")
    print(f"wrote_history: {history_path}")
    print(f"wrote: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
