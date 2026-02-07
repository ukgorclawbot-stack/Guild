#!/usr/bin/env python3
"""Record a navigation route from Maelstrom snapshots.

Usage:
  python scripts/game/record_route.py --name my_route
  python scripts/game/record_route.py --name my_route --demo
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import asyncio

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.integrations.maelstrom_ipc import MaelstromIpcClient

DEFAULT_SNAPSHOT_CANDIDATES = [
    os.getenv("MAELSTROM_SNAPSHOT_PATH"),
    "Maelstrom/src/ProjectMaelstrom/Scripts/.cache/snapshot.json",
    "Maelstrom/src/Scripts/.cache/snapshot.json",
]


def _load_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _parse_position(value: Any) -> Optional[Tuple[float, float, float]]:
    if value is None:
        return None
    if isinstance(value, dict):
        if "x" in value and "y" in value:
            return (
                float(value.get("x", 0.0)),
                float(value.get("y", 0.0)),
                float(value.get("z", 0.0)),
            )
    if isinstance(value, (list, tuple)) and len(value) >= 2:
        x = float(value[0])
        y = float(value[1])
        z = float(value[2]) if len(value) > 2 else 0.0
        return x, y, z
    if isinstance(value, str):
        parts = [p for p in value.replace(";", ",").split(",") if p.strip()]
        if len(parts) >= 2:
            try:
                x = float(parts[0])
                y = float(parts[1])
                z = float(parts[2]) if len(parts) > 2 else 0.0
                return x, y, z
            except ValueError:
                return None
    return None


def extract_position(snapshot: Dict[str, Any]) -> Optional[Tuple[float, float, float]]:
    keys = [
        "player_position",
        "PlayerPosition",
        "position",
        "Position",
    ]
    for key in keys:
        if key in snapshot:
            parsed = _parse_position(snapshot.get(key))
            if parsed:
                return parsed
    if "x" in snapshot and "y" in snapshot:
        return (
            float(snapshot.get("x", 0.0)),
            float(snapshot.get("y", 0.0)),
            float(snapshot.get("z", 0.0)),
        )
    for container_key in ("player", "Player", "state", "State"):
        container = snapshot.get(container_key)
        if isinstance(container, dict):
            for key in keys:
                if key in container:
                    parsed = _parse_position(container.get(key))
                    if parsed:
                        return parsed
            if "x" in container and "y" in container:
                return (
                    float(container.get("x", 0.0)),
                    float(container.get("y", 0.0)),
                    float(container.get("z", 0.0)),
                )
    return None


def _distance(a: Tuple[float, float, float], b: Tuple[float, float, float]) -> float:
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


def _load_latest_snapshot(ipc_root: Path) -> Optional[Dict[str, Any]]:
    client = MaelstromIpcClient(ipc_root)
    return client.latest_snapshot()


def _resolve_snapshot_source(
    path_arg: Optional[str],
) -> Tuple[Optional[Path], Optional[Path]]:
    if path_arg:
        candidate = Path(path_arg)
        if candidate.exists():
            return candidate, None
    for candidate in DEFAULT_SNAPSHOT_CANDIDATES:
        if candidate:
            path = Path(candidate)
            if path.exists():
                return path, None
    ipc_root = Path("artifacts/ipc")
    if ipc_root.exists():
        return None, ipc_root
    return None, None


def _build_demo_route() -> List[Dict[str, float]]:
    return [
        {"x": 0.0, "y": 0.0, "z": 0.0},
        {"x": 10.0, "y": 0.0, "z": 0.0},
        {"x": 10.0, "y": 10.0, "z": 0.0},
        {"x": 0.0, "y": 10.0, "z": 0.0},
        {"x": 0.0, "y": 0.0, "z": 0.0},
    ]


def record_route(
    name: str,
    interval: float,
    min_distance: float,
    duration: Optional[float],
    max_samples: Optional[int],
    snapshot_path: Optional[str],
    ipc_root: Optional[str],
    grpc_address: Optional[str],
    grpc_interval_ms: int,
    demo: bool,
) -> Path:
    routes_dir = Path("artifacts/routes")
    routes_dir.mkdir(parents=True, exist_ok=True)
    route_path = routes_dir / f"{name}.json"

    if demo:
        route_path.write_text(
            json.dumps(_build_demo_route(), indent=2), encoding="utf-8"
        )
        return route_path

    if grpc_address:
        return asyncio.run(
            _record_route_grpc(
                route_path=route_path,
                address=grpc_address,
                interval_ms=grpc_interval_ms,
                min_distance=min_distance,
                duration=duration,
                max_samples=max_samples,
            )
        )

    resolved_snapshot_path: Optional[Path] = None
    resolved_ipc_root: Optional[Path] = None

    if ipc_root:
        resolved_ipc_root = Path(ipc_root)
    else:
        resolved_snapshot_path, resolved_ipc_root = _resolve_snapshot_source(
            snapshot_path
        )

    if snapshot_path:
        resolved_snapshot_path = Path(snapshot_path)

    if not resolved_snapshot_path and not resolved_ipc_root:
        raise RuntimeError(
            "No snapshot source found. Provide --snapshot-path, set MAELSTROM_SNAPSHOT_PATH, "
            "or ensure artifacts/ipc/snapshots/outbox exists."
        )

    points: List[Dict[str, float]] = []
    last_point: Optional[Tuple[float, float, float]] = None
    start_time = time.time()

    while True:
        snapshot = None
        if resolved_snapshot_path and resolved_snapshot_path.exists():
            snapshot = _load_json(resolved_snapshot_path)
        elif resolved_ipc_root:
            snapshot = _load_latest_snapshot(resolved_ipc_root)

        if snapshot:
            pos = extract_position(snapshot)
            if pos:
                if last_point is None or _distance(pos, last_point) >= min_distance:
                    last_point = pos
                    points.append({"x": pos[0], "y": pos[1], "z": pos[2]})

        if duration and (time.time() - start_time) >= duration:
            break
        if max_samples and len(points) >= max_samples:
            break
        time.sleep(interval)

    route_path.write_text(json.dumps(points, indent=2), encoding="utf-8")
    return route_path


def _snapshot_to_dict(snapshot: Any) -> Dict[str, Any]:
    if snapshot is None:
        return {}
    if isinstance(snapshot, dict):
        return snapshot
    data = {}
    if hasattr(snapshot, "data"):
        raw = getattr(snapshot, "data")
        if raw:
            try:
                return json.loads(raw)
            except Exception:
                return {"raw": raw}
    if hasattr(snapshot, "ListFields"):
        for descriptor, value in snapshot.ListFields():
            data[descriptor.name] = value
    return data


async def _record_route_grpc(
    route_path: Path,
    address: str,
    interval_ms: int,
    min_distance: float,
    duration: Optional[float],
    max_samples: Optional[int],
) -> Path:
    try:
        import grpc
        from core.ipc.protos import bridge_pb2, bridge_pb2_grpc
    except Exception as exc:
        raise RuntimeError(f"gRPC/protos unavailable: {exc}") from exc

    points: List[Dict[str, float]] = []
    last_point: Optional[Tuple[float, float, float]] = None
    start_time = time.time()

    async with grpc.aio.insecure_channel(address) as channel:
        stub = bridge_pb2_grpc.BridgeStub(channel)
        request = bridge_pb2.SnapshotRequest(interval_ms=interval_ms)
        try:
            async for snapshot in stub.StreamSnapshots(request):
                payload = _snapshot_to_dict(snapshot)
                pos = extract_position(payload)
                if pos:
                    if last_point is None or _distance(pos, last_point) >= min_distance:
                        last_point = pos
                        points.append({"x": pos[0], "y": pos[1], "z": pos[2]})

                if duration and (time.time() - start_time) >= duration:
                    break
                if max_samples and len(points) >= max_samples:
                    break
        except grpc.aio.AioRpcError as exc:
            raise RuntimeError(f"gRPC stream error: {exc.details()}") from exc

    route_path.write_text(json.dumps(points, indent=2), encoding="utf-8")
    return route_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Record route from Maelstrom snapshots"
    )
    parser.add_argument("--name", required=True, help="Route name (filename)")
    parser.add_argument(
        "--interval", type=float, default=0.5, help="Sample interval seconds"
    )
    parser.add_argument(
        "--min-distance", type=float, default=0.5, help="Min distance between samples"
    )
    parser.add_argument(
        "--duration", type=float, default=None, help="Max duration seconds"
    )
    parser.add_argument(
        "--max-samples", type=int, default=None, help="Max samples to collect"
    )
    parser.add_argument("--snapshot-path", help="Explicit snapshot.json path")
    parser.add_argument("--ipc-root", help="Artifacts IPC root for snapshots")
    parser.add_argument(
        "--grpc-address", help="gRPC address for BridgeService snapshots"
    )
    parser.add_argument(
        "--grpc-interval-ms", type=int, default=500, help="gRPC snapshot interval (ms)"
    )
    parser.add_argument(
        "--demo", action="store_true", help="Write a demo route without snapshots"
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    route_path = record_route(
        name=args.name,
        interval=args.interval,
        min_distance=args.min_distance,
        duration=args.duration,
        max_samples=args.max_samples,
        snapshot_path=args.snapshot_path,
        ipc_root=args.ipc_root,
        grpc_address=args.grpc_address,
        grpc_interval_ms=args.grpc_interval_ms,
        demo=args.demo,
    )
    print(f"Saved route to {route_path}")


if __name__ == "__main__":
    main()
