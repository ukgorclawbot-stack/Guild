#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve(root: Path, maybe_rel: Path) -> Path:
    if maybe_rel.is_absolute():
        return maybe_rel
    return root / maybe_rel


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return payload if isinstance(payload, dict) else {}


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines: list[str] = []
    lines.append("# Composition + Maelstrom CP6 Wave Status (Latest)")
    lines.append("")
    lines.append(f"Generated UTC: {payload['generatedUtc']}")
    lines.append(f"Iterations: {payload['iterations']}")
    lines.append("")
    lines.append(
        "| Repo | Lane | Dispatch | Collector | Quality | Packet state | Verify failed |"
    )
    lines.append("|---|---|---|---|---|---|---|")
    for row in payload["repos"]:
        lines.append(
            "| "
            f"{row['repo']} | {row['lane']} | `{row['dispatchStatus']}` | "
            f"`{row['collectorStatus']}` | `{row['qualityVerdict']}` | "
            f"`{row.get('packetState', 'unknown')}` | `{row.get('verifyFailed', 0)}` |"
        )
    lines.append("")
    lines.append(
        f"CP6 close recommendation: **{payload['recommendations'].get('cp6_close', 'UNKNOWN')}**"
    )
    lines.append(
        f"CP6 removal-window recommendation: **{payload['recommendations'].get('cp6_removal_window', 'UNKNOWN')}**"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Watch CP6 wave progression and update status board."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root path.",
    )
    parser.add_argument(
        "--manifest-json",
        type=Path,
        default=Path("artifacts/orchestration/cp6_dispatch_manifest.json"),
        help="Dispatch manifest JSON path.",
    )
    parser.add_argument(
        "--collector-json",
        type=Path,
        default=Path(
            "artifacts/diagnostics/composition_maelstrom_cp6_collector_status.json"
        ),
        help="CP6 collector JSON path.",
    )
    parser.add_argument(
        "--status-json",
        type=Path,
        default=Path("artifacts/orchestration/cp6_wave_status_latest.json"),
        help="Wave status JSON output path.",
    )
    parser.add_argument(
        "--status-md",
        type=Path,
        default=Path("docs/planning/COMPOSITION_MAELSTROM_CP6_WAVE_STATUS_LATEST.md"),
        help="Wave status markdown output path.",
    )
    parser.add_argument(
        "--iterations",
        type=int,
        default=1,
        help="Number of watch iterations.",
    )
    parser.add_argument(
        "--sleep-sec",
        type=int,
        default=0,
        help="Seconds between iterations.",
    )
    parser.add_argument(
        "--no-run-collector",
        action="store_true",
        help="Do not invoke collector command during iterations.",
    )
    parser.add_argument(
        "--strict-before-collector",
        dest="strict_before_collector",
        action="store_true",
        help="Run strict governance refresh before each collector run.",
    )
    parser.add_argument(
        "--no-strict-before-collector",
        dest="strict_before_collector",
        action="store_false",
        help="Skip strict governance refresh before collector runs.",
    )
    parser.set_defaults(strict_before_collector=True)
    parser.add_argument(
        "--with-packet-status",
        action="store_true",
        help="Query local host packet statuses when packet IDs are present.",
    )
    parser.add_argument(
        "--host",
        default=os.getenv("AAS_LOCAL_AGENT_HOST", "127.0.0.1"),
        help="Local host for packet status checks.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.getenv("AAS_LOCAL_AGENT_PORT", "8031")),
        help="Local host port for packet status checks.",
    )
    parser.add_argument(
        "--token",
        default=os.getenv("AAS_LOCAL_AGENT_TOKEN", ""),
        help="Optional token for packet status checks.",
    )
    return parser.parse_args()


def _packet_status(
    repo_root: Path, packet_id: str, host: str, port: int, token: str
) -> dict[str, Any]:
    cmd = [
        "python3",
        "-m",
        "plugins.local_agent_host.cli",
        "work-packet-status",
        packet_id,
        "--host",
        host,
        "--port",
        str(port),
    ]
    if token:
        cmd.extend(["--token", token])
    proc = subprocess.run(
        cmd, cwd=repo_root, text=True, capture_output=True, check=False
    )
    if proc.returncode != 0:
        return {
            "ok": False,
            "packetState": "unknown",
            "verifyFailed": 0,
        }
    try:
        payload = json.loads(proc.stdout)
    except Exception:
        return {
            "ok": False,
            "packetState": "unknown",
            "verifyFailed": 0,
        }
    if not isinstance(payload, dict):
        return {
            "ok": False,
            "packetState": "unknown",
            "verifyFailed": 0,
        }

    packet_any = payload.get("packet")
    packet: dict[str, Any] = packet_any if isinstance(packet_any, dict) else {}
    delegations_any = payload.get("delegations")
    delegations: list[Any] = (
        delegations_any if isinstance(delegations_any, list) else []
    )
    verify_failed = 0
    for d in delegations:
        if not isinstance(d, dict):
            continue
        unit_status_any = d.get("unitStatus")
        unit_status: dict[str, Any] = (
            unit_status_any if isinstance(unit_status_any, dict) else {}
        )
        state = str(unit_status.get("state") or "")
        exit_code = unit_status.get("exitCode")
        if state == "exited" and isinstance(exit_code, int) and exit_code != 0:
            verify_failed += 1
    return {
        "ok": True,
        "packetState": str(packet.get("state") or "unknown"),
        "verifyFailed": int(verify_failed),
    }


def main() -> int:
    args = parse_args()
    root = args.repo_root.resolve()
    manifest_path = _resolve(root, args.manifest_json)
    collector_path = _resolve(root, args.collector_json)

    last_payload: dict[str, Any] = {}
    for idx in range(max(1, int(args.iterations))):
        if not args.no_run_collector:
            if args.strict_before_collector:
                subprocess.run(
                    [
                        "bash",
                        "scripts/check_governance_guardrails.sh",
                        "--enforce-single-writer",
                        "--single-writer-capability",
                        "game.command",
                        "--emit-json",
                        "artifacts/diagnostics/governance_guardrails_status.json",
                    ],
                    cwd=root,
                    check=False,
                )
            subprocess.run(
                [
                    "python3",
                    "scripts/governance/collect_composition_maelstrom_cp6_status.py",
                ],
                cwd=root,
                check=False,
            )

        manifest = _read_json(manifest_path)
        collector = _read_json(collector_path)
        manifest_rows_any = manifest.get("repos")
        manifest_rows: list[Any] = (
            manifest_rows_any if isinstance(manifest_rows_any, list) else []
        )
        collector_rows_any = collector.get("lanes")
        collector_rows: list[Any] = (
            collector_rows_any if isinstance(collector_rows_any, list) else []
        )
        collector_by_lane = {
            str(row.get("lane") or ""): row
            for row in collector_rows
            if isinstance(row, dict)
        }

        repos: list[dict[str, Any]] = []
        for row in manifest_rows:
            if not isinstance(row, dict):
                continue
            lane = str(row.get("lane") or "")
            collector_row_any = collector_by_lane.get(lane, {})
            collector_row: dict[str, Any] = (
                collector_row_any if isinstance(collector_row_any, dict) else {}
            )
            packet_state = "unknown"
            verify_failed = 0
            packet_id = str(row.get("packetId") or "")
            if args.with_packet_status and packet_id:
                packet_meta = _packet_status(
                    root,
                    packet_id,
                    host=str(args.host),
                    port=int(args.port),
                    token=str(args.token or ""),
                )
                packet_state = str(packet_meta.get("packetState") or "unknown")
                verify_failed = int(packet_meta.get("verifyFailed") or 0)
            repos.append(
                {
                    "repo": str(row.get("repo") or ""),
                    "lane": lane,
                    "dispatchStatus": str(row.get("status") or "unknown"),
                    "collectorStatus": str(collector_row.get("status") or "unknown"),
                    "qualityVerdict": str(
                        collector_row.get("qualityVerdict") or "unknown"
                    ),
                    "packetState": packet_state,
                    "verifyFailed": verify_failed,
                }
            )

        recommendations_any = collector.get("recommendations")
        recommendations: dict[str, Any] = (
            recommendations_any if isinstance(recommendations_any, dict) else {}
        )
        last_payload = {
            "schemaName": "CompositionMaelstromCP6WaveStatus",
            "schemaVersion": "1.0.0",
            "generatedUtc": _now_utc(),
            "iterations": idx + 1,
            "recommendations": {
                "cp6_execute": str(recommendations.get("cp6_execute") or "UNKNOWN"),
                "cp6_close": str(recommendations.get("cp6_close") or "UNKNOWN"),
                "cp6_removal_window": str(
                    recommendations.get("cp6_removal_window") or "UNKNOWN"
                ),
            },
            "repos": repos,
        }

        if idx < max(1, int(args.iterations)) - 1 and int(args.sleep_sec) > 0:
            time.sleep(int(args.sleep_sec))

    status_json = _resolve(root, args.status_json)
    status_md = _resolve(root, args.status_md)
    _write_json(status_json, last_payload)
    _write_markdown(status_md, last_payload)

    print("cp6-wave-status-watch")
    print(f"status_json: {status_json}")
    print(f"status_markdown: {status_md}")
    print(f"cp6_close: {last_payload['recommendations']['cp6_close']}")
    print(
        f"cp6_removal_window: {last_payload['recommendations']['cp6_removal_window']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
