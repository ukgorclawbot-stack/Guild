"""
Game Automation Plugin - Project Maelstrom Integration

This plugin provides a unified interface for Wizard101 game automation,
bridging the AAS Hub with Project Maelstrom's C# client via gRPC IPC.

Features:
- Locomotion control (pathfinding, movement)
- Command execution via IPC bridge to Maelstrom
- Route management for automated navigation
- Minigame trainers library (dance, fishing, gardening, etc.)

Migrated Libraries:
- Automatus-v2: Bot framework with locomotion and pathfinding
- Arcane: Game data parser
- Deimos: Wizard101 scripting language port

Task References:
- AAS-012: AutoWizard101 Migration
- AAS-013: Deimos-Wizard101 Port
- AAS-014: DanceBot Integration (now trainers.dance_game)
"""

from typing import Dict, Any, Optional, List
from loguru import logger
import json

from core.plugin_base import PluginBase
from core.config import AASConfig


class GameAutomationPlugin(PluginBase):
    """
    Main plugin class for Wizard101 game automation.

    Provides:
    - Locomotion control (pathfinding, movement)
    - Command execution via IPC bridge to Maelstrom
    - Route management for automated navigation
    - Minigame trainers (dance, fishing, gardening)
    """

    version = "0.2.0"

    def __init__(self, config: AASConfig, hub: Any):
        super().__init__("game_automation", config, hub)
        self._locomotion = None
        self._wizard_adapter = None
        self._routes: Dict[str, List[Dict[str, float]]] = {}
        self._current_position: Optional[Dict[str, Optional[float]]] = None
        self._trainers: Dict[str, Any] = {}  # Active trainer instances
        self._trainer_configs: Dict[str, Any] = {}  # Saved trainer configs
        self._capabilities = None

    async def setup(self) -> bool:
        """Initialize game automation components."""
        try:
            logger.info("Initializing Game Automation Plugin...")

            # Initialize locomotion controller
            from .orchestration import build_locomotion, build_adapter

            self._locomotion = build_locomotion(self.config)

            # Initialize Wizard101 adapter for IPC commands
            self._wizard_adapter = build_adapter(self.hub)

            # Load routes from artifacts
            await self._load_routes()

            # Register IPC command handlers
            await self._register_ipc_handlers()

            logger.success("Game Automation Plugin initialized successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to initialize Game Automation Plugin: {e}")
            return False

    async def shutdown(self) -> bool:
        """Clean up resources."""
        try:
            logger.info("Shutting down Game Automation Plugin...")
            self._locomotion = None
            self._wizard_adapter = None
            return True
        except Exception as e:
            logger.error(f"Error during shutdown: {e}")
            return False

    async def _load_routes(self):
        """Load predefined routes from artifacts/routes/"""
        from .orchestration import load_routes

        self._routes = load_routes()

    async def _register_ipc_handlers(self):
        """Register command handlers with the IPC bridge."""
        from .orchestration.ipc import register_game_ipc
        from .capabilities import (
            Capability,
            CapabilityRegistry,
            InputCapabilities,
            ViewCapabilities,
            InteractionCapabilities,
            TrainerCapabilities,
        )

        if hasattr(self.hub, "ipc_bridge"):
            self._capabilities = CapabilityRegistry()

            input_caps = InputCapabilities(self)
            view_caps = ViewCapabilities(self)
            interaction_caps = InteractionCapabilities(self)
            trainer_caps = TrainerCapabilities(self)

            self._capabilities.register(
                Capability(
                    name="game.input.send_key",
                    description="Send a keypress to the game client",
                    args={"key": "string", "duration": "float"},
                    handler=input_caps.send_key,
                )
            )
            self._capabilities.register(
                Capability(
                    name="game.view.get_position",
                    description="Get the current player position",
                    args={},
                    handler=view_caps.get_position,
                )
            )
            self._capabilities.register(
                Capability(
                    name="game.interaction.move_to",
                    description="Move to a coordinate",
                    args={"x": "float", "y": "float", "z": "float?"},
                    handler=interaction_caps.move_to,
                )
            )
            self._capabilities.register(
                Capability(
                    name="game.interaction.follow_route",
                    description="Follow a named route",
                    args={"route_name": "string", "forward": "bool"},
                    handler=interaction_caps.follow_route,
                )
            )
            self._capabilities.register(
                Capability(
                    name="game.trainer.start",
                    description="Start a trainer",
                    args={"name": "string", "difficulty": "string"},
                    handler=trainer_caps.start,
                )
            )
            self._capabilities.register(
                Capability(
                    name="game.trainer.stop",
                    description="Stop a trainer",
                    args={"name": "string"},
                    handler=trainer_caps.stop,
                )
            )
            self._capabilities.register(
                Capability(
                    name="game.trainer.status",
                    description="Get trainer status",
                    args={"name": "string?"},
                    handler=trainer_caps.status,
                )
            )
            self._capabilities.register(
                Capability(
                    name="game.function.list",
                    description="List available game automation functions",
                    args={},
                    handler=self.handle_function_list,
                )
            )

            handlers = {
                # Movement commands
                "game.move_to": self.handle_move_to,
                "game.follow_route": self.handle_follow_route,
                "game.send_key": self.handle_send_key,
                "game.get_position": self.handle_get_position,
                "game.list_routes": self.handle_list_routes,
                # Trainer commands (minigames)
                "game.trainer.start": self.handle_trainer_start,
                "game.trainer.stop": self.handle_trainer_stop,
                "game.trainer.status": self.handle_trainer_status,
                "game.trainer.calibrate": self.handle_trainer_calibrate,
                "game.trainer.list": self.handle_trainer_list,
                "game.function.list": self.handle_function_list,
            }
            register_game_ipc(self.hub.ipc_bridge, handlers)

    # === IPC Command Handlers ===

    async def handle_move_to(
        self, x: float, y: float, z: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Move the character to specified coordinates.

        Args:
            x: Target X coordinate
            y: Target Y coordinate
            z: Optional Z coordinate (height)
        """
        if not self._wizard_adapter:
            return {"success": False, "error": "Wizard adapter not initialized"}

        result = await self._wizard_adapter.goto(x, y, z)
        if result.get("success"):
            position = {"x": x, "y": y, "z": z}
            self._current_position = position
            await self.broadcast_event("position_updated", position)
        return result

    async def handle_follow_route(
        self, route_name: str, forward: bool = True
    ) -> Dict[str, Any]:
        """
        Follow a predefined route.

        Args:
            route_name: Name of the route to follow
            forward: True for start->end, False for end->start
        """
        if route_name not in self._routes:
            return {"success": False, "error": f"Route '{route_name}' not found"}

        route = self._routes[route_name]
        points = route if forward else list(reversed(route))

        await self.broadcast_event(
            "route_started", {"route": route_name, "forward": forward}
        )

        for i, point in enumerate(points):
            result = await self.handle_move_to(point["x"], point["y"], point.get("z"))
            if not result.get("success"):
                await self.broadcast_event(
                    "route_error", {"route": route_name, "point": i}
                )
                return result

            # Handle special actions (keypresses)
            action = point.get("action")
            if action is not None:
                duration = float(point.get("duration", 0.2))
                await self.handle_send_key(str(action), duration)

        await self.broadcast_event("route_completed", {"route": route_name})
        return {"success": True, "route": route_name, "points_visited": len(points)}

    async def handle_send_key(self, key: str, duration: float = 0.1) -> Dict[str, Any]:
        """
        Send a keypress to the game client.

        Args:
            key: Key name (W, A, S, D, X, etc.)
            duration: How long to hold the key
        """
        if not self._wizard_adapter:
            return {"success": False, "error": "Wizard adapter not initialized"}

        return await self._wizard_adapter.send_key(key, duration)

    async def handle_get_position(self) -> Dict[str, Any]:
        """Get the current character position."""
        if not self._wizard_adapter:
            return {"success": False, "error": "Wizard adapter not initialized"}

        position = await self._wizard_adapter.get_position()
        if position.get("success"):
            data = position.get("data")
            if isinstance(data, dict):
                self._current_position = {
                    "x": data.get("x"),
                    "y": data.get("y"),
                    "z": data.get("z"),
                }
        return position

    async def handle_list_routes(self) -> Dict[str, Any]:
        """List all available routes."""
        return {
            "success": True,
            "routes": list(self._routes.keys()),
            "count": len(self._routes),
        }

    # === Trainer (Minigame) Command Handlers ===

    async def handle_trainer_start(
        self, name: str, difficulty: str = "easy", **kwargs
    ) -> Dict[str, Any]:
        """
        Start a minigame trainer.

        Args:
            name: Trainer name (dance, fishing, gardening)
            difficulty: easy, medium, hard
            **kwargs: Trainer-specific config
        """
        try:
            from .trainers import get_trainer
            from .orchestration.registry import build_trainer_config

            # Check if already running
            if name in self._trainers and self._trainers[name].is_running:
                return {"success": False, "error": f"Trainer '{name}' already running"}

            # Get trainer class
            TrainerClass = get_trainer(name)

            # Build config
            config = build_trainer_config(difficulty, kwargs)

            # Create and start trainer
            trainer = TrainerClass(config, self._wizard_adapter)
            result = await trainer.start()

            if result.get("success"):
                self._trainers[name] = trainer
                await self.broadcast_event(
                    "trainer_started", {"name": name, "difficulty": difficulty}
                )

            return result

        except ValueError as e:
            return {"success": False, "error": str(e)}
        except Exception as e:
            logger.error(f"Failed to start trainer '{name}': {e}")
            return {"success": False, "error": str(e)}

    async def handle_trainer_stop(self, name: str) -> Dict[str, Any]:
        """Stop a running trainer."""
        if name not in self._trainers:
            return {"success": False, "error": f"Trainer '{name}' not found"}

        trainer = self._trainers[name]
        result = await trainer.stop()

        if result.get("success"):
            await self.broadcast_event(
                "trainer_stopped",
                {"name": name, "final_score": result.get("final_score", 0)},
            )

        return result

    async def handle_trainer_status(self, name: Optional[str] = None) -> Dict[str, Any]:
        """Get trainer status (one or all)."""
        if name:
            if name not in self._trainers:
                return {"success": False, "error": f"Trainer '{name}' not found"}
            return {"success": True, **self._trainers[name].get_status()}

        # Return all trainers
        statuses = {n: t.get_status() for n, t in self._trainers.items()}
        return {"success": True, "trainers": statuses}

    async def handle_trainer_calibrate(self, name: str) -> Dict[str, Any]:
        """Calibrate a trainer's timing."""
        if name not in self._trainers:
            # Create temporary trainer for calibration
            try:
                from .trainers import get_trainer
                from .orchestration.registry import build_trainer_config

                TrainerClass = get_trainer(name)
                trainer = TrainerClass(
                    build_trainer_config("easy", {}), self._wizard_adapter
                )
                return await trainer.calibrate()
            except ValueError as e:
                return {"success": False, "error": str(e)}

        return await self._trainers[name].calibrate()

    async def handle_trainer_list(self) -> Dict[str, Any]:
        """List available trainers."""
        from .orchestration.registry import list_trainers

        registry = list_trainers()
        return {
            "success": True,
            "available": registry["available"],
            "active": [n for n, t in self._trainers.items() if t.is_running],
        }

    async def handle_function_list(self) -> Dict[str, Any]:
        """List available function-level capabilities."""
        if not self._capabilities:
            return {"success": False, "error": "Capabilities not initialized"}
        return {"success": True, "functions": self._capabilities.list()}

    # === Public API ===

    def get_info(self) -> Dict[str, Any]:
        """Return plugin metadata."""
        from .orchestration.registry import list_trainers

        return {
            **super().get_info(),
            "routes_loaded": len(self._routes),
            "current_position": self._current_position,
            "wizard_adapter_ready": self._wizard_adapter is not None,
            "available_trainers": list_trainers()["available"],
            "active_trainers": [n for n, t in self._trainers.items() if t.is_running],
        }


def register(hub: Any) -> GameAutomationPlugin:
    """
    Factory function for plugin registration.
    Called by the Hub's plugin loader.
    """
    config = hub.config if hasattr(hub, "config") else AASConfig()
    plugin = GameAutomationPlugin(config, hub)
    return plugin
