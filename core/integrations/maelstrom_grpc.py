from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional

from loguru import logger

try:
    import grpc
    from core.ipc.protos import bridge_pb2, bridge_pb2_grpc

    _grpc_ready = True
except Exception:
    grpc = None
    bridge_pb2 = None
    bridge_pb2_grpc = None
    _grpc_ready = False


class MaelstromGrpcClient:
    """gRPC client shim for Maelstrom -> AAS Hub communication."""

    def __init__(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        token: Optional[str] = None,
        channel: Optional[Any] = None,
    ) -> None:
        self.host = host or os.getenv("AAS_IPC_HOST", "127.0.0.1")
        self.port = port or int(os.getenv("AAS_IPC_PORT", "50051"))
        self.token = token or os.getenv("AAS_API_TOKEN")
        self._channel = channel
        self._stub = None

        if _grpc_ready and grpc is not None and bridge_pb2_grpc is not None:
            if self._channel is None:
                self._channel = grpc.aio.insecure_channel(f"{self.host}:{self.port}")
            self._stub = bridge_pb2_grpc.BridgeStub(self._channel)

    def is_available(self) -> bool:
        return self._stub is not None

    async def execute_command(
        self, command_type: str, payload: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        if self._stub is None or bridge_pb2 is None:
            return {"success": False, "error": "gRPC unavailable"}

        payload_raw = json.dumps(payload) if payload else ""
        request = bridge_pb2.CommandRequest(
            command_type=command_type, payload=payload_raw
        )
        metadata = []
        if self.token:
            metadata.append(("authorization", f"Bearer {self.token}"))

        try:
            response = await self._stub.ExecuteCommand(request, metadata=metadata)
        except Exception as exc:
            logger.error(f"gRPC ExecuteCommand failed: {exc}")
            return {"success": False, "error": str(exc)}

        return {"success": response.success, "message": response.message}

    async def close(self) -> None:
        if self._channel is not None:
            await self._channel.close()
