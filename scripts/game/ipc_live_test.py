#!/usr/bin/env python3
"""Live IPC gRPC connectivity test for the BridgeService."""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


async def main() -> int:
    try:
        import grpc
        from core.ipc.protos import bridge_pb2, bridge_pb2_grpc
    except Exception as exc:
        print(f"gRPC/protos unavailable: {exc}")
        return 2

    host = os.getenv("AAS_IPC_HOST", "127.0.0.1")
    port = int(os.getenv("AAS_IPC_PORT", "50051"))
    address = f"{host}:{port}"

    try:
        async with grpc.aio.insecure_channel(address) as channel:
            stub = bridge_pb2_grpc.BridgeStub(channel)
            config_resp = await stub.GetConfig(
                bridge_pb2.ConfigRequest(key="openai_model")
            )
            print(
                f"GetConfig success={config_resp.success} message={config_resp.message}"
            )
            if config_resp.configs:
                print(f"Configs: {dict(config_resp.configs)}")
            command_payload = '{"command":"game.function.list"}'
            cmd_resp = await stub.ExecuteCommand(
                bridge_pb2.CommandRequest(
                    command_type="game.function.list", payload=command_payload
                )
            )
            print(
                f"ExecuteCommand success={cmd_resp.success} message={cmd_resp.message}"
            )
        return 0
    except grpc.aio.AioRpcError as exc:
        print(f"gRPC error: {exc.details()}")
        return 1
    except Exception as exc:
        print(f"Connection error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
