#!/usr/bin/env python3
"""Build step-back telemetry summary from local-agent trace artifacts."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from plugins.local_agent_host.step_back import summarize_step_back_telemetry


DEFAULT_TRACE_DIR = Path("artifacts/local_agent/work_packet_traces")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Aggregate step-back telemetry from work packet trace artifacts."
    )
    parser.add_argument(
        "--trace-dir",
        type=Path,
        default=DEFAULT_TRACE_DIR,
        help=f"Trace directory path (default: {DEFAULT_TRACE_DIR}).",
    )
    parser.add_argument(
        "--glob",
        default="*.json",
        help="Glob pattern inside trace-dir (default: *.json).",
    )
    parser.add_argument(
        "--require-files",
        action="store_true",
        help="Fail if no trace files are found.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=Path("artifacts/diagnostics/step_back_telemetry.json"),
        help="Output JSON report path.",
    )
    return parser.parse_args()


def load_trace(path: Path) -> dict[str, Any] | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(payload, dict):
        return None
    payload["_path"] = str(path)
    return payload


def main() -> int:
    args = parse_args()
    trace_dir = args.trace_dir
    files = sorted(trace_dir.glob(args.glob)) if trace_dir.exists() else []

    errors: list[str] = []
    traces: list[dict[str, Any]] = []

    if len(files) == 0 and args.require_files:
        errors.append("no trace artifacts matched")

    for f in files:
        if not f.is_file():
            continue
        payload = load_trace(f)
        if payload is None:
            errors.append(f"invalid json trace: {f}")
            continue
        traces.append(payload)

    telemetry = summarize_step_back_telemetry(traces)
    report = {
        "schemaName": "StepBackTelemetryReport",
        "schemaVersion": "1.0.0",
        "generatedUtc": datetime.now(timezone.utc).isoformat(),
        "traceDir": str(trace_dir),
        "glob": str(args.glob),
        "filesFound": len(files),
        "validTraces": len(traces),
        "errors": errors,
        "telemetry": telemetry,
        "ok": len(errors) == 0,
    }

    out = args.json_out if args.json_out.is_absolute() else (Path.cwd() / args.json_out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print("step-back-telemetry")
    print(f"files_found: {report['filesFound']}")
    print(f"valid_traces: {report['validTraces']}")
    print(f"errors: {len(errors)}")
    print(f"recovery_success_rate: {telemetry['recoverySuccessRate']:.3f}")
    print(f"hard_block_total: {telemetry['hardBlockTotal']}")
    print(f"false_hard_block_signals: {telemetry['falseHardBlockSignals']}")
    print(f"wrote: {out}")

    if len(errors) > 0:
        print("status: failed")
        return 2
    print("status: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
