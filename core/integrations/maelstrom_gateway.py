from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional

from core.integrations.maelstrom_grpc import MaelstromGrpcClient
from core.integrations.maelstrom_ipc import MaelstromIpcClient


class MaelstromTransport(Enum):
    GRPC = "grpc"
    FILE = "file"


@dataclass
class MaelstromGateway:
    """Select the best transport for Maelstrom <-> AAS communication."""

    grpc_client: Optional[MaelstromGrpcClient] = None
    file_client: Optional[MaelstromIpcClient] = None
    prefer_grpc: bool = True

    def select_transport(self) -> Optional[MaelstromTransport]:
        if (
            self.prefer_grpc
            and self.grpc_client is not None
            and self.grpc_client.is_available()
        ):
            return MaelstromTransport.GRPC
        if self.file_client is not None:
            return MaelstromTransport.FILE
        if self.grpc_client is not None and self.grpc_client.is_available():
            return MaelstromTransport.GRPC
        return None

    async def send_command_batch(
        self, commands: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        transport = self.select_transport()
        if transport == MaelstromTransport.GRPC and self.grpc_client is not None:
            return await self.grpc_client.execute_command(
                command_type="command.batch",
                payload={"commands": commands},
            )
        if transport == MaelstromTransport.FILE and self.file_client is not None:
            path = self.file_client.send_command_batch(commands)
            return {"success": True, "path": str(path), "transport": "file"}
        return {"success": False, "error": "No transport available"}

    def latest_snapshot(self) -> Optional[Dict[str, Any]]:
        if self.file_client is None:
            return None
        return self.file_client.latest_snapshot()
