"""gRPC client for Project Maelstrom.

This is a shared client library (kernel-safe) used by plugins and tools.
It uses the canonical protos shipped under `core/ipc/protos/`.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Any, Dict, Optional

from loguru import logger

try:
    import grpc as _grpc
    from core.ipc.protos import bridge_pb2 as _bridge_pb2
    from core.ipc.protos import bridge_pb2_grpc as _bridge_pb2_grpc
except Exception:
    _grpc = None
    _bridge_pb2 = None
    _bridge_pb2_grpc = None


grpc: Optional[Any] = _grpc
bridge_pb2: Optional[Any] = _bridge_pb2
bridge_pb2_grpc: Optional[Any] = _bridge_pb2_grpc


GRPC_AVAILABLE = bool(grpc and bridge_pb2 and bridge_pb2_grpc)
if not GRPC_AVAILABLE:
    logger.warning(
        "gRPC not available. Install grpcio and generate protos for full Maelstrom support."
    )


@dataclass
class CommandResult:
    """Result of a Maelstrom command execution."""

    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None


class MaelstromClient:
    """Async gRPC client for communicating with Project Maelstrom."""

    def __init__(self, address: str = "localhost:50052"):
        self._address = address
        self._channel: Optional[Any] = None
        self._stub: Optional[Any] = None
        self._connected = False

    @classmethod
    async def connect(cls, address: str = "localhost:50052") -> "MaelstromClient":
        client = cls(address)
        await client._connect()
        return client

    async def _connect(self) -> bool:
        if not GRPC_AVAILABLE:
            logger.error("gRPC not available. Cannot connect to Maelstrom.")
            return False
        if grpc is None or bridge_pb2 is None or bridge_pb2_grpc is None:
            logger.error("gRPC modules not available. Cannot connect to Maelstrom.")
            return False

        config_request = getattr(bridge_pb2, "ConfigRequest", None)
        if config_request is None:
            logger.error("gRPC protos missing ConfigRequest. Regenerate protos.")
            return False

        try:
            logger.info(f"Connecting to Maelstrom at {self._address}...")

            self._channel = grpc.aio.insecure_channel(self._address)
            self._stub = bridge_pb2_grpc.BridgeStub(self._channel)
            if not self._stub:
                logger.error("gRPC stub unavailable.")
                return False
            if not hasattr(self._stub, "GetConfig"):
                logger.error("gRPC stub missing GetConfig.")
                return False

            await asyncio.wait_for(
                self._stub.GetConfig(config_request(key="version")),
                timeout=5.0,
            )

            self._connected = True
            logger.success(f"Connected to Maelstrom at {self._address}")
            return True
        except asyncio.TimeoutError:
            logger.error(f"Connection to Maelstrom timed out: {self._address}")
            return False
        except Exception as e:
            logger.error(f"Failed to connect to Maelstrom: {e}")
            return False

    async def close(self) -> None:
        if self._channel:
            await self._channel.close()
            self._connected = False
            logger.info("Disconnected from Maelstrom")

    @property
    def is_connected(self) -> bool:
        return self._connected and self._channel is not None

    async def execute_command(
        self, command_type: str, payload: Optional[Dict[str, Any]] = None
    ) -> CommandResult:
        if not self.is_connected or not self._stub:
            return CommandResult(False, "Not connected to Maelstrom")
        if bridge_pb2 is None:
            return CommandResult(False, "gRPC protos unavailable")

        command_request = getattr(bridge_pb2, "CommandRequest", None)
        if command_request is None:
            return CommandResult(False, "CommandRequest proto unavailable")

        try:
            params = {
                k: json.dumps(v) if isinstance(v, (dict, list)) else str(v)
                for k, v in (payload or {}).items()
            }
            request = command_request(command=command_type, parameters=params)
            if not hasattr(self._stub, "ExecuteCommand"):
                return CommandResult(False, "ExecuteCommand not supported by stub")
            response = await self._stub.ExecuteCommand(request)

            data = None
            output = getattr(response, "output", "")
            if output:
                try:
                    data = json.loads(output)
                except json.JSONDecodeError:
                    data = {"raw": output}

            return CommandResult(
                success=bool(getattr(response, "success", False)),
                message=output or getattr(response, "error", ""),
                data=data,
            )
        except Exception as e:
            logger.error(f"Command execution failed: {e}")
            return CommandResult(False, str(e))
