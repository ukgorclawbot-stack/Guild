"""Compatibility shim for MaelstromClient.

The canonical gRPC client lives in `core/maelstrom_grpc_client.py`.
"""

from __future__ import annotations

from core.maelstrom_grpc_client import *  # noqa: F403

    async def get_snapshot_once(
        self, interval_ms: int = 1000, timeout: float = 5.0
    ) -> Optional[Dict[str, Any]]:
        """Fetch a single snapshot from the StreamSnapshots API."""
        if not self.is_connected or not self._stub:
            return None

        bridge_module = bridge_pb2
        if bridge_module is None:
            return None

        snapshot_request = getattr(bridge_module, "SnapshotRequest", None)
        if snapshot_request is None or not hasattr(self._stub, "StreamSnapshots"):
            return None

        call = None
        try:
            call = self._stub.StreamSnapshots(snapshot_request(interval_ms=interval_ms))
            snapshot = await asyncio.wait_for(call.__anext__(), timeout=timeout)
        except (StopAsyncIteration, asyncio.TimeoutError):
            return None
        except Exception as exc:
            logger.error(f"Snapshot fetch failed: {exc}")
            return None
        finally:
            if call is not None:
                call.cancel()

        return {
            "health": getattr(snapshot, "health", None),
            "mana": getattr(snapshot, "mana", None),
            "gold": getattr(snapshot, "gold", None),
            "sync_indicator": getattr(snapshot, "sync_indicator", None),
            "timestamp": getattr(snapshot, "timestamp", None),
        }

    async def get_config(self, key: str) -> Optional[str]:
        """
        Get a configuration value from Maelstrom.

        Args:
            key: Configuration key

        Returns:
            Configuration value or None if not found
        """
        if not self.is_connected or not self._stub:
            return None

        bridge_module = bridge_pb2
        if bridge_module is None:
            return None

        try:
            config_request = getattr(bridge_module, "ConfigRequest", None)
            if config_request is None:
                return None
            if not hasattr(self._stub, "GetConfig"):
                return None
            response = await self._stub.GetConfig(config_request(key=key))
            return response.configs.get(key)

        except Exception as e:
            logger.error(f"Failed to get config '{key}': {e}")
            return None

    async def set_config(
        self, key: str, value: str, value_type: str = "string", is_secret: bool = False
    ) -> bool:
        """
        Set a configuration value on Maelstrom.

        Args:
            key: Configuration key
            value: Configuration value
            value_type: Type hint (string, int, bool, json)
            is_secret: Whether this is a secret value

        Returns:
            True if successful
        """
        if not self.is_connected or not self._stub:
            return False

        bridge_module = bridge_pb2
        if bridge_module is None:
            return False

        try:
            set_config_request = getattr(bridge_module, "SetConfigRequest", None)
            if set_config_request is None:
                return False
            if not hasattr(self._stub, "SetConfig"):
                return False
            response = await self._stub.SetConfig(
                set_config_request(
                    key=key, value=value, value_type=value_type, is_secret=is_secret
                )
            )
            return response.success

        except Exception as e:
            logger.error(f"Failed to set config '{key}': {e}")
            return False

    async def stream_snapshots(
        self, interval_ms: int = 100
    ) -> AsyncIterator[Dict[str, Any]]:
        """
        Stream game state snapshots from Maelstrom.

        Args:
            interval_ms: Requested snapshot interval in milliseconds

        Yields:
            Game state snapshot dictionaries
        """
        if not self.is_connected or not self._stub:
            return

        bridge_module = bridge_pb2
        if bridge_module is None:
            return

        try:
            snapshot_request = getattr(bridge_module, "SnapshotRequest", None)
            if snapshot_request is None:
                return
            request = snapshot_request(interval_ms=interval_ms)

            if not hasattr(self._stub, "StreamSnapshots"):
                logger.error("StreamSnapshots not supported by stub.")
                return
            async for snapshot in self._stub.StreamSnapshots(request):
                try:
                    data = json.loads(snapshot.data)
                    data["_timestamp"] = snapshot.timestamp
                    yield data
                except json.JSONDecodeError:
                    yield {"raw": snapshot.data, "_timestamp": snapshot.timestamp}

        except Exception as e:
            logger.error(f"Snapshot stream error: {e}")


# === Convenience Functions ===


async def send_game_command(
    command: str,
    params: Optional[Dict[str, Any]] = None,
    address: str = "localhost:50052",
) -> CommandResult:
    """
    One-shot command execution to Maelstrom.

    Use this for simple commands that don't need persistent connection.

    Args:
        command: Command type
        params: Command parameters
        address: Maelstrom server address

    Returns:
        CommandResult
    """
    client = MaelstromClient(address)
    try:
        if await client._connect():
            return await client.execute_command(command, params)
        return CommandResult(False, "Failed to connect")
    finally:
        await client.close()


# === Game-Specific Command Helpers ===


class GameCommands:
    """High-level game command interface."""

    def __init__(self, client: MaelstromClient):
        self._client = client

    async def click(self, x: int, y: int, button: str = "left") -> CommandResult:
        """Click at screen coordinates."""
        return await self._client.execute_command(
            "CLICK", {"x": x, "y": y, "button": button}
        )

    async def move(self, x: float, y: float, z: float = 0) -> CommandResult:
        """Move character to world coordinates."""
        return await self._client.execute_command("MOVE", {"x": x, "y": y, "z": z})

    async def send_key(self, key: str, duration: float = 0.1) -> CommandResult:
        """Send a keypress."""
        return await self._client.execute_command(
            "SEND_KEY", {"key": key, "duration": duration}
        )

    async def send_text(self, text: str) -> CommandResult:
        """Type text string."""
        return await self._client.execute_command("SEND_TEXT", {"text": text})

    async def screenshot(self) -> CommandResult:
        """Capture game screenshot."""
        return await self._client.execute_command("SCREENSHOT", {})

    async def get_state(self) -> CommandResult:
        """Get current game state."""
        return await self._client.execute_command("GET_STATE", {})
