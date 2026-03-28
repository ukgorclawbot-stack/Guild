"""
Wizard101 Adapter - IPC Bridge Interface for Game Client

This adapter provides the communication layer between the AAS Hub
and Project Maelstrom's C# game client via gRPC.

Commands are sent through the IPC bridge and executed by Maelstrom,
which has direct access to the Wizard101 process.
"""

from typing import Dict, Any, Optional
from loguru import logger
import asyncio
import os

try:
    from core.maelstrom_grpc_client import MaelstromClient

    MAELSTROM_CLIENT_AVAILABLE = True
except Exception:
    MaelstromClient = None  # type: ignore
    MAELSTROM_CLIENT_AVAILABLE = False


class Wizard101Adapter:
    """
    Adapter for Wizard101 game client interaction.

    Communicates with Project Maelstrom (C#) via gRPC IPC to execute
    game commands like movement, keypresses, and state queries.

    All commands are routed through the Hub's IPC bridge, which
    handles the actual gRPC communication.
    """

    # Command type constants (must match bridge.proto)
    CMD_MOVE_TO = "MOVE_TO"
    CMD_SEND_KEY = "SEND_KEY"
    CMD_GET_POSITION = "GET_POSITION"
    CMD_GET_STATE = "GET_STATE"
    CMD_INTERACT = "INTERACT"
    CMD_CLICK = "CLICK"
    CMD_OPEN_MENU = "OPEN_MENU"
    CMD_CLOSE_MENU = "CLOSE_MENU"
    CMD_CAST_SPELL = "CAST_SPELL"
    CMD_ATTACK = "ATTACK"
    CMD_START_IMITATION_CAPTURE = "START_IMITATION_CAPTURE"
    CMD_STOP_IMITATION_CAPTURE = "STOP_IMITATION_CAPTURE"
    CMD_IMITATION_STATUS = "IMITATION_STATUS"
    CMD_CAPTURE_TEMPLATE = "CAPTURE_TEMPLATE"
    CMD_CAPTURE_TEMPLATE_CURSOR = "CAPTURE_TEMPLATE_CURSOR"

    # Key code mappings
    KEYCODES = {
        "W": 0x57,
        "A": 0x41,
        "S": 0x53,
        "D": 0x44,
        "UP": 0x26,
        "DOWN": 0x28,
        "LEFT": 0x25,
        "RIGHT": 0x27,
        "PAGEUP": 0x21,
        "PAGEDOWN": 0x22,
        "HOME": 0x24,
        "END": 0x23,
        "TAB": 0x09,
        "BACKSPACE": 0x08,
        "DELETE": 0x2E,
        "X": 0x58,
        "Z": 0x5A,
        "B": 0x42,
        "E": 0x45,
        "Q": 0x51,
        "R": 0x52,
        "": 0x46,
        "C": 0x43,
        "SPACE": 0x20,
        "ENTER": 0x0D,
        "ESC": 0x1B,
    }

    def __init__(self, hub: Any = None):
        """
        Initialize the Wizard101 adapter.

        Args:
            hub: Reference to the AAS Hub for IPC access
        """
        self.hub = hub
        self._connected = False
        self._last_position = None
        self._grpc_client = None
        self._grpc_address = None
        self._grpc_attempted = False

        if hub is not None:
            config = getattr(hub, "config", None)
            if config is not None:
                self._grpc_address = getattr(
                    config, "maelstrom_grpc_address", None
                ) or getattr(config, "maelstrom_address", None)
        if not self._grpc_address:
            self._grpc_address = os.getenv("MAELSTROM_GRPC_ADDRESS")

    async def _ensure_grpc_client(self) -> Optional["MaelstromClient"]:
        if not MAELSTROM_CLIENT_AVAILABLE:
            return None
        if self._grpc_client is not None and getattr(
            self._grpc_client, "is_connected", False
        ):
            return self._grpc_client
        if self._grpc_attempted:
            return None
        if not self._grpc_address:
            self._grpc_attempted = True
            return None
        try:
            self._grpc_client = await MaelstromClient.connect(self._grpc_address)
            if getattr(self._grpc_client, "is_connected", False):
                return self._grpc_client
        except Exception as exc:
            logger.warning(f"Failed to connect Maelstrom gRPC client: {exc}")
        self._grpc_attempted = True
        return None

    async def _send_command(
        self, command_type: str, payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Send a command to Maelstrom via IPC bridge.

        Args:
            command_type: Type of command (MOVE_TO, SEND_KEY, etc.)
            payload: Command-specific data

        Returns:
            Response from Maelstrom with success status
        """
        try:
            # Prefer an injected IPC bridge if it can execute commands
            if self.hub and hasattr(self.hub, "ipc_bridge"):
                ipc_bridge = self.hub.ipc_bridge
                if hasattr(ipc_bridge, "execute_command"):
                    message = {
                        "command_type": command_type,
                        "payload": payload,
                    }
                    response = await ipc_bridge.execute_command(message)
                    return response

            # Fall back to Maelstrom gRPC client if available
            grpc_client = await self._ensure_grpc_client()
            if grpc_client is not None:
                result = await grpc_client.execute_command(
                    command_type.lower(), payload
                )
                return {
                    "success": result.success,
                    "message": result.message,
                    "data": result.data,
                }

            logger.warning(
                "No IPC bridge or Maelstrom gRPC client available - using mock response"
            )
            return await self._mock_command(command_type, payload)

        except Exception as e:
            logger.error(f"Command failed: {command_type} - {e}")
            return {"success": False, "error": str(e)}

    async def _mock_command(
        self, command_type: str, payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Mock command execution for testing without Maelstrom.
        """
        logger.debug(f"[MOCK] Executing {command_type}: {payload}")
        await asyncio.sleep(0.1)  # Simulate latency

        if command_type == self.CMD_GET_POSITION:
            return {"success": True, "data": {"x": 0.0, "y": 0.0, "z": 0.0}}
        if command_type in {
            self.CMD_CLICK,
            self.CMD_OPEN_MENU,
            self.CMD_CLOSE_MENU,
            self.CMD_CAST_SPELL,
            self.CMD_ATTACK,
            self.CMD_INTERACT,
            self.CMD_MOVE_TO,
            self.CMD_SEND_KEY,
            self.CMD_GET_STATE,
            self.CMD_CAPTURE_TEMPLATE,
            self.CMD_CAPTURE_TEMPLATE_CURSOR,
        }:
            return {"success": True, "mock": True, "data": payload}

        return {"success": True, "mock": True}

    # === Public API ===

    async def goto(
        self, x: float, y: float, z: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Move character to target coordinates.

        Uses Maelstrom's pathfinding to navigate to the target.

        Args:
            x: Target X coordinate
            y: Target Y coordinate
            z: Optional Z coordinate (height)

        Returns:
            Success status and final position
        """
        payload = {"x": x, "y": y}
        if z is not None:
            payload["z"] = z

        result = await self._send_command(self.CMD_MOVE_TO, payload)

        if result.get("success"):
            self._last_position = {"x": x, "y": y, "z": z}
            logger.debug(f"Moved to ({x}, {y}, {z})")

        return result

    async def send_key(self, key: str, duration: float = 0.1) -> Dict[str, Any]:
        """
        Send a keypress to the game client.

        Args:
            key: Key name (W, A, S, D, X, etc.)
            duration: How long to hold the key (seconds)

        Returns:
            Success status
        """
        key_upper = key.upper()
        keycode = self.KEYCODES.get(key_upper, ord(key_upper) if len(key) == 1 else 0)

        payload = {"key": key_upper, "keycode": keycode, "duration": duration}

        result = await self._send_command(self.CMD_SEND_KEY, payload)

        if result.get("success"):
            logger.debug(f"Sent key '{key}' for {duration}s")

        return result

    async def get_position(self) -> Dict[str, Any]:
        """
        Get current character position from game state.

        Returns:
            Current position {x, y, z} or error
        """
        result = await self._send_command(self.CMD_GET_POSITION, {})

        if result.get("success") and result.get("data"):
            self._last_position = result["data"]

        return result

    async def interact(self) -> Dict[str, Any]:
        """
        Press interact key (X) at current location.

        Used for:
        - Entering dungeons/areas
        - Talking to NPCs
        - Collecting items
        """
        return await self.send_key("X", 0.2)

    async def click(
        self,
        x: Optional[float] = None,
        y: Optional[float] = None,
        button: str = "left",
        duration: float = 0.1,
        element: Optional[str] = None,
        selector: Optional[str] = None,
        element_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Click at a screen coordinate via Maelstrom.
        """
        payload: Dict[str, Any] = {
            "button": button,
            "duration": duration,
        }
        if x is not None:
            payload["x"] = x
        if y is not None:
            payload["y"] = y
        if element is not None:
            payload["element"] = element
        if selector is not None:
            payload["selector"] = selector
        if element_id is not None:
            payload["element_id"] = element_id
        return await self._send_command(self.CMD_CLICK, payload)

    async def open_menu(self, menu: str) -> Dict[str, Any]:
        """
        Open a named menu via Maelstrom.
        """
        payload = {"menu": menu}
        return await self._send_command(self.CMD_OPEN_MENU, payload)

    async def close_menu(self, menu: Optional[str] = None) -> Dict[str, Any]:
        """
        Close a named menu via Maelstrom.
        """
        payload = {"menu": menu} if menu else {}
        return await self._send_command(self.CMD_CLOSE_MENU, payload)

    async def cast_spell(
        self,
        spell: str,
        target: Optional[str] = None,
        slot: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Cast a spell by name (and optional target) via Maelstrom.
        """
        payload: Dict[str, Any] = {"spell": spell}
        if target is not None:
            payload["target"] = target
        if slot is not None:
            payload["slot"] = slot
        return await self._send_command(self.CMD_CAST_SPELL, payload)

    async def attack(
        self,
        target: str | int,
        spell: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Attack a target, optionally using a named spell.
        """
        payload: Dict[str, Any] = {"target": target}
        if spell is not None:
            payload["spell"] = spell
        return await self._send_command(self.CMD_ATTACK, payload)

    async def start_imitation_capture(
        self,
        interval_ms: int = 100,
        session_name: Optional[str] = None,
        fps: Optional[int] = None,
        profile: Optional[str] = None,
        config_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Start imitation data capture in Project Maelstrom.
        """
        payload: Dict[str, Any] = {"interval_ms": interval_ms}
        if session_name:
            payload["session_name"] = session_name
        if fps:
            payload["fps"] = fps
        if profile:
            payload["profile"] = profile
        if config_path:
            payload["config_path"] = config_path
        return await self._send_command(self.CMD_START_IMITATION_CAPTURE, payload)

    async def stop_imitation_capture(self) -> Dict[str, Any]:
        """
        Stop imitation data capture and return summary.
        """
        return await self._send_command(self.CMD_STOP_IMITATION_CAPTURE, {})

    async def imitation_status(self) -> Dict[str, Any]:
        """
        Check imitation capture status.
        """
        return await self._send_command(self.CMD_IMITATION_STATUS, {})

    async def get_game_state(
        self,
        profile: Optional[str] = None,
        config_path: Optional[str] = None,
        expected_resolution: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Get full game state snapshot from Maelstrom.

        Returns comprehensive state including:
        - Player position
        - Health/Mana
        - Combat state
        - Zone information
        """
        payload: Dict[str, Any] = {}
        if profile:
            payload["profile"] = profile
        if config_path:
            payload["config_path"] = config_path
        if expected_resolution:
            payload["expected_resolution"] = expected_resolution
        return await self._send_command(self.CMD_GET_STATE, payload)

    async def capture_template(
        self,
        template: str,
        x: int,
        y: int,
        width: int,
        height: int,
        padding: int = 0,
        source: Optional[str] = None,
        overwrite: bool = False,
        reload: bool = True,
        ensure_foreground: bool = True,
    ) -> Dict[str, Any]:
        """
        Capture a template image from the game window or screen.
        """
        payload: Dict[str, Any] = {
            "template": template,
            "x": x,
            "y": y,
            "width": width,
            "height": height,
        }
        if padding:
            payload["padding"] = padding
        if source:
            payload["source"] = source
        if overwrite:
            payload["overwrite"] = True
        if not reload:
            payload["reload"] = False
        if not ensure_foreground:
            payload["ensure_foreground"] = False
        return await self._send_command(self.CMD_CAPTURE_TEMPLATE, payload)

    async def capture_template_cursor(
        self,
        template: str,
        size: Optional[int] = None,
        width: Optional[int] = None,
        height: Optional[int] = None,
        padding: int = 0,
        overwrite: bool = False,
        reload: bool = True,
    ) -> Dict[str, Any]:
        """
        Capture a template image centered on the cursor.
        """
        payload: Dict[str, Any] = {"template": template}
        if size:
            payload["size"] = size
        if width:
            payload["width"] = width
        if height:
            payload["height"] = height
        if padding:
            payload["padding"] = padding
        if overwrite:
            payload["overwrite"] = True
        if not reload:
            payload["reload"] = False
        return await self._send_command(self.CMD_CAPTURE_TEMPLATE_CURSOR, payload)

    def get_last_position(self) -> Optional[Dict[str, float]]:
        """Get cached last known position."""
        return self._last_position

    @property
    def is_connected(self) -> bool:
        """Check if adapter has active connection to Maelstrom."""
        return self._connected
