#!/usr/bin/env python3
"""Start/stop imitation capture via Maelstrom gRPC."""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from plugins.maelstrom.grpc_client import MaelstromClient


async def main() -> None:
    parser = argparse.ArgumentParser(
        description="Record imitation session via Maelstrom gRPC"
    )
    parser.add_argument(
        "--address", default=os.getenv("MAELSTROM_GRPC_ADDRESS", "localhost:50052")
    )
    parser.add_argument("--interval-ms", type=int, default=100)
    parser.add_argument("--fps", type=int, default=None)
    parser.add_argument("--session", type=str, default=None)
    parser.add_argument("--profile", type=str, default=None)
    parser.add_argument("--config-path", type=str, default=None)
    parser.add_argument(
        "--duration", type=float, default=None, help="Seconds to record"
    )
    args = parser.parse_args()

    client = await MaelstromClient.connect(args.address)
    if not client.is_connected:
        print("Maelstrom gRPC not reachable.")
        return

    payload = {"interval_ms": args.interval_ms}
    if args.session:
        payload["session_name"] = args.session
    if args.fps:
        payload["fps"] = args.fps
    if args.profile:
        payload["profile"] = args.profile
    if args.config_path:
        payload["config_path"] = args.config_path

    start = await client.execute_command("start_imitation_capture", payload)
    print(f"Start capture: {start}")

    if args.duration is None:
        input("Recording... press Enter to stop.\n")
    else:
        await asyncio.sleep(args.duration)

    stop = await client.execute_command("stop_imitation_capture", {})
    print(f"Stop capture: {stop}")

    await client.close()


if __name__ == "__main__":
    asyncio.run(main())
