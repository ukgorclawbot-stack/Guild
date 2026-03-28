"""
Game Automation Plugin - Unified System Compliant

Game automation with Maelstrom integration.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
import time

from loguru import logger

from core.config import AASConfig, load_config
from core.game_automation import (
    AgentLifecycle,
    AgentLifecycleState,
    EnvironmentModel,
    GameAutomationOrchestrator,
    GameAutomationTelemetry,
    SafetyGuardrails,
)
from core.phase2 import get_phase2_registry
from core.unified_plugin_system import PluginManifest, PluginType, UnifiedPluginBase

from .actions import ActionClassifier, ActionLogger, build_default_action_catalog
from .adapters.wizard import Wizard101Adapter
from .capabilities import (
    Capability,
    CapabilityRegistry,
    InputCapabilities,
    InteractionCapabilities,
    TrainerCapabilities,
    ViewCapabilities,
)
from .capture.screenshot import ScreenshotCapture, ScreenshotCaptureConfig
from .capture.state_capture import GameStateCapture, GameStateCaptureConfig
from .control import LocomotionController, Route, Waypoint
from .orchestration import (
    build_adapter,
    build_locomotion,
    build_trainer_config,
    list_trainers,
    load_routes,
    register_game_ipc,
)
from .trainers import get_trainer

COMMAND_ALIASES = {
    "game.move_to": "game.move_to",
    "game.interaction.move_to": "game.move_to",
    "move_to": "game.move_to",
    "handle_move_to": "game.move_to",
    "movement.move_to": "game.move_to",
    "game.follow_route": "game.follow_route",
    "game.interaction.follow_route": "game.follow_route",
    "follow_route": "game.follow_route",
    "handle_follow_route": "game.follow_route",
    "game.send_key": "game.send_key",
    "game.input.send_key": "game.send_key",
    "send_key": "game.send_key",
    "handle_send_key": "game.send_key",
    "game.get_position": "game.get_position",
    "game.view.get_position": "game.get_position",
    "get_position": "game.get_position",
    "handle_get_position": "game.get_position",
    "game.list_routes": "game.list_routes",
    "list_routes": "game.list_routes",
    "game.trainer.start": "game.trainer.start",
    "trainer.start": "game.trainer.start",
    "trainer_start": "game.trainer.start",
    "start_trainer": "game.trainer.start",
    "game.trainer.stop": "game.trainer.stop",
    "trainer.stop": "game.trainer.stop",
    "trainer_stop": "game.trainer.stop",
    "stop_trainer": "game.trainer.stop",
    "game.trainer.status": "game.trainer.status",
    "trainer.status": "game.trainer.status",
    "trainer_status": "game.trainer.status",
    "game.trainer.calibrate": "game.trainer.calibrate",
    "trainer.calibrate": "game.trainer.calibrate",
    "trainer_calibrate": "game.trainer.calibrate",
    "game.trainer.list": "game.trainer.list",
    "trainer.list": "game.trainer.list",
    "trainer_list": "game.trainer.list",
    "game.action.classify": "game.action.classify",
    "action.classify": "game.action.classify",
    "action_classify": "game.action.classify",
    "game.action.execute": "game.action.execute",
    "action.execute": "game.action.execute",
    "action_execute": "game.action.execute",
    "game.action.list": "game.action.list",
    "action.list": "game.action.list",
    "action_list": "game.action.list",
    "game.state.capture": "game.state.capture",
    "state.capture": "game.state.capture",
    "state_capture": "game.state.capture",
    "game.state.record.start": "game.state.record.start",
    "state.record.start": "game.state.record.start",
    "state_record_start": "game.state.record.start",
    "game.state.record.stop": "game.state.record.stop",
    "state.record.stop": "game.state.record.stop",
    "state_record_stop": "game.state.record.stop",
    "game.state.record.status": "game.state.record.status",
    "state.record.status": "game.state.record.status",
    "state_record_status": "game.state.record.status",
    "game.imitation.start": "game.imitation.start",
    "imitation.start": "game.imitation.start",
    "imitation_start": "game.imitation.start",
    "game.imitation.stop": "game.imitation.stop",
    "imitation.stop": "game.imitation.stop",
    "imitation_stop": "game.imitation.stop",
    "game.imitation.status": "game.imitation.status",
    "imitation.status": "game.imitation.status",
    "imitation_status": "game.imitation.status",
    "game.template.capture": "game.template.capture",
    "template.capture": "game.template.capture",
    "capture_template": "game.template.capture",
    "game.template.capture_cursor": "game.template.capture_cursor",
    "template.capture_cursor": "game.template.capture_cursor",
    "capture_template_cursor": "game.template.capture_cursor",
    "game.function.list": "game.function.list",
    "function.list": "game.function.list",
    "game.function_list": "game.function.list",
    "function_list": "game.function.list",
    "game.telemetry": "game.telemetry",
    "telemetry": "game.telemetry",
    "game.metrics": "game.telemetry",
    "metrics": "game.telemetry",
}


def _build_manifest() -> PluginManifest:
    return PluginManifest(
        name="game_automation",
        version="0.2.0",
        description="Unified Wizard101 game automation via Project Maelstrom integration",
        plugin_type=PluginType.AUTOMATION,
        capabilities=[
            "game.movement",
            "game.trainer",
            "game.command",
            "game.action",
            "game.state",
            "game.imitation",
            "game.template",
            "game.telemetry",
        ],
        intelligence_enabled=True,
        mesh_integration=True,
    )


class Plugin(UnifiedPluginBase):
    """Game Automation plugin implementation."""

    def __init__(self, manifest: PluginManifest, hub=None):
        super().__init__(manifest, hub)
        self._aas_config: Optional[AASConfig] = None
        self._locomotion: Optional[LocomotionController] = None
        self._wizard_adapter: Optional[Wizard101Adapter] = None
        self._routes: Dict[str, List[Dict[str, Any]]] = {}
        self._current_position: Optional[Dict[str, Optional[float]]] = None
        self._trainers: Dict[str, Any] = {}
        self._capabilities: Optional[CapabilityRegistry] = None
        self._action_catalog = None
        self._action_classifier: Optional[ActionClassifier] = None
        self._action_logger: Optional[ActionLogger] = None
        self._screenshot_capture: Optional[ScreenshotCapture] = None
        self._state_capture: Optional[GameStateCapture] = None
        self._last_action_payload: Optional[Dict[str, Any]] = None
        self._last_action_classification: Optional[Dict[str, Any]] = None
        self._last_action_timestamp: Optional[float] = None
        self._environment_model: Optional[EnvironmentModel] = None
        self._orchestrator: Optional[GameAutomationOrchestrator] = None
        self._agent_lifecycle: Optional[AgentLifecycle] = None
        self._safety_guardrails: Optional[SafetyGuardrails] = None
        self._telemetry: Optional[GameAutomationTelemetry] = None
        self._phase2_registry = None
        self._ipc_registered = False
        self._initialized = False
        logger.info("🔌 Game Automation plugin created")

    def set_config(self, config: Optional[AASConfig]) -> None:
        self._aas_config = config

    def _resolve_config(self) -> AASConfig:
        if self._aas_config is not None:
            return self._aas_config
        hub_config = getattr(self.hub, "config", None)
        if hub_config is not None:
            return hub_config
        return load_config(use_db=False)

    def _resolve_routes_dir(self, config: AASConfig) -> str:
        candidate = getattr(config, "game_routes_dir", None) or getattr(
            config, "routes_dir", None
        )
        if candidate:
            return str(candidate)
        base_dir = Path(__file__).resolve().parents[2]
        return str(base_dir / "artifacts" / "routes")

    def _resolve_action_log_path(self, config: AASConfig) -> Path:
        candidate = getattr(config, "game_action_log_path", None) or getattr(
            config, "action_log_path", None
        )
        if candidate:
            return Path(candidate)
        base_dir = Path(__file__).resolve().parents[2]
        return base_dir / "artifacts" / "game_automation" / "action_log.jsonl"

    def _resolve_state_capture_dir(self, config: AASConfig) -> Path:
        candidate = getattr(config, "game_state_capture_dir", None) or getattr(
            config, "state_capture_dir", None
        )
        if candidate:
            return Path(candidate)
        base_dir = Path(__file__).resolve().parents[2]
        return base_dir / "artifacts" / "game_automation" / "state_capture"

    def _resolve_screenshot_config(self, config: AASConfig) -> ScreenshotCaptureConfig:
        output_dir = getattr(config, "game_screenshot_dir", None) or getattr(
            config, "screenshot_dir", None
        )
        image_format = getattr(config, "game_screenshot_format", None) or getattr(
            config, "screenshot_format", None
        )
        allow = getattr(config, "allow_screenshots", True)
        region = getattr(config, "game_screenshot_region", None)
        if isinstance(region, (list, tuple)) and len(region) == 4:
            region_tuple = (
                int(region[0]),
                int(region[1]),
                int(region[2]),
                int(region[3]),
            )
        else:
            region_tuple = None
        return ScreenshotCaptureConfig(
            output_dir=(
                Path(output_dir)
                if output_dir
                else Path("artifacts/game_automation/screenshots")
            ),
            region=region_tuple,
            image_format=str(image_format) if image_format else "png",
            allow_screenshots=bool(allow),
        )

    def _build_state_capture(self, config: AASConfig) -> GameStateCapture:
        fps = getattr(config, "game_state_capture_fps", None) or getattr(
            config, "state_capture_fps", None
        )
        allow = getattr(config, "allow_screenshots", True)
        capture_config = GameStateCaptureConfig(
            output_dir=self._resolve_state_capture_dir(config),
            target_fps=float(fps) if fps else 2.0,
            capture_screenshots=bool(allow),
            allow_screenshots=bool(allow),
        )
        return GameStateCapture(
            adapter=self._wizard_adapter,
            config=capture_config,
            input_state_provider=self._get_input_state_snapshot,
            performance_provider=self._get_performance_snapshot,
        )

    def _get_input_state_snapshot(self) -> Dict[str, Any]:
        return {
            "last_action": self._last_action_payload,
            "last_classification": self._last_action_classification,
            "timestamp": self._last_action_timestamp,
        }

    def _get_performance_snapshot(self) -> Dict[str, Any]:
        if self._telemetry:
            snapshot = self._telemetry.snapshot()
            return snapshot.to_dict()
        return {}


    def _build_capability_registry(self) -> CapabilityRegistry:
        registry = CapabilityRegistry()
        input_caps = InputCapabilities(self)
        view_caps = ViewCapabilities(self)
        interaction_caps = InteractionCapabilities(self)
        trainer_caps = TrainerCapabilities(self)

        registry.register(
            Capability(
                name="game.input.send_key",
                description="Send a keypress to the game client",
                args={"key": "string", "duration": "float"},
                handler=input_caps.send_key,
            )
        )
        registry.register(
            Capability(
                name="game.view.get_position",
                description="Get the current player position",
                args={},
                handler=view_caps.get_position,
            )
        )
        registry.register(
            Capability(
                name="game.interaction.move_to",
                description="Move to a coordinate",
                args={"x": "float", "y": "float", "z": "float?"},
                handler=interaction_caps.move_to,
            )
        )
        registry.register(
            Capability(
                name="game.interaction.follow_route",
                description="Follow a named route",
                args={"route_name": "string", "forward": "bool"},
                handler=interaction_caps.follow_route,
            )
        )
        registry.register(
            Capability(
                name="game.trainer.start",
                description="Start a trainer",
                args={"name": "string", "difficulty": "string"},
                handler=trainer_caps.start,
            )
        )
        registry.register(
            Capability(
                name="game.trainer.stop",
                description="Stop a trainer",
                args={"name": "string"},
                handler=trainer_caps.stop,
            )
        )
        registry.register(
            Capability(
                name="game.trainer.status",
                description="Get trainer status",
                args={"name": "string?"},
                handler=trainer_caps.status,
            )
        )
        registry.register(
            Capability(
                name="game.action.classify",
                description="Classify an action into the game taxonomy",
                args={"action": "string?", "payload": "object?"},
                handler=self.handle_action_classify,
            )
        )
        registry.register(
            Capability(
                name="game.action.execute",
                description="Execute a classified action",
                args={"action": "string?", "payload": "object?"},
                handler=self.handle_action_execute,
            )
        )
        registry.register(
            Capability(
                name="game.action.list",
                description="List known actions and categories",
                args={},
                handler=self.handle_action_list,
            )
        )
        registry.register(
            Capability(
                name="game.state.capture",
                description="Capture current game state and optional screenshot",
                args={"include_screenshot": "bool?", "region": "object?"},
                handler=self.handle_state_capture,
            )
        )
        registry.register(
            Capability(
                name="game.state.record.start",
                description="Start state recording session",
                args={
                    "session_id": "string?",
                    "fps": "float?",
                    "include_screenshots": "bool?",
                    "metadata": "object?",
                },
                handler=self.handle_state_record_start,
            )
        )
        registry.register(
            Capability(
                name="game.state.record.stop",
                description="Stop state recording session",
                args={},
                handler=self.handle_state_record_stop,
            )
        )
        registry.register(
            Capability(
                name="game.state.record.status",
                description="Get state recording status",
                args={},
                handler=self.handle_state_record_status,
            )
        )
        registry.register(
            Capability(
                name="game.imitation.start",
                description="Start imitation data capture",
                args={
                    "interval_ms": "int?",
                    "session_name": "string?",
                    "fps": "int?",
                    "profile": "string?",
                    "config_path": "string?",
                },
                handler=self.handle_imitation_start,
            )
        )
        registry.register(
            Capability(
                name="game.imitation.stop",
                description="Stop imitation data capture",
                args={},
                handler=self.handle_imitation_stop,
            )
        )
        registry.register(
            Capability(
                name="game.imitation.status",
                description="Get imitation capture status",
                args={},
                handler=self.handle_imitation_status,
            )
        )
        registry.register(
            Capability(
                name="game.template.capture",
                description="Capture a template image from the game window or screen",
                args={
                    "template": "string",
                    "x": "int",
                    "y": "int",
                    "width": "int",
                    "height": "int",
                    "padding": "int?",
                    "source": "string?",
                    "overwrite": "bool?",
                    "reload": "bool?",
                    "ensure_foreground": "bool?",
                },
                handler=self.handle_template_capture,
            )
        )
        registry.register(
            Capability(
                name="game.template.capture_cursor",
                description="Capture a template image centered on the cursor",
                args={
                    "template": "string",
                    "size": "int?",
                    "width": "int?",
                    "height": "int?",
                    "padding": "int?",
                    "overwrite": "bool?",
                    "reload": "bool?",
                },
                handler=self.handle_template_capture_cursor,
            )
        )
        registry.register(
            Capability(
                name="game.function.list",
                description="List available game automation functions",
                args={},
                handler=self.handle_function_list,
            )
        )
        registry.register(
            Capability(
                name="game.telemetry",
                description="Get game automation telemetry snapshot",
                args={},
                handler=self.handle_telemetry,
            )
        )
        return registry

    async def broadcast_event(self, event_type: str, payload: Dict[str, Any]):
        if hasattr(self.hub, "events") and self.hub.events:
            await self.hub.events.publish(
                event_type,
                payload,
                source_component="plugin",
                source_plugin=self.name,
            )
            return
        if hasattr(self.hub, "ws") and self.hub.ws:
            full_payload = {
                "plugin": self.name,
                "event_type": event_type,
                "data": payload,
                "timestamp": getattr(self.hub, "get_timestamp", lambda: None)(),
            }
            await self.hub.ws.broadcast(full_payload)

    async def _ensure_initialized(self) -> None:
        if self._initialized:
            return
        await self.initialize()

    def _canonical_key(self, value: Optional[str]) -> str:
        if not value:
            return ""
        return str(value).strip().lower().replace(" ", "_")

    def _resolve_command(self, value: Optional[str]) -> Optional[str]:
        key = self._canonical_key(value)
        return COMMAND_ALIASES.get(key)

    def _coerce_float(self, value: Any, default: float = 0.0) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return float(default)

    def _coerce_bool(self, value: Any, default: bool = True) -> bool:
        if value is None:
            return default
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            lowered = value.strip().lower()
            if lowered in {"true", "1", "yes", "y", "on"}:
                return True
            if lowered in {"false", "0", "no", "n", "off"}:
                return False
        return bool(value)

    def _register_ipc_handlers(self) -> None:
        if self._ipc_registered:
            return
        ipc_bridge = getattr(self.hub, "ipc_bridge", None)
        if not ipc_bridge:
            ipc_bridge = getattr(self.hub, "ipc", None)
        if not ipc_bridge:
            return
        handlers = {
            "game.move_to": self.handle_move_to,
            "game.follow_route": self.handle_follow_route,
            "game.send_key": self.handle_send_key,
            "game.get_position": self.handle_get_position,
            "game.interaction.move_to": self.handle_move_to,
            "game.interaction.follow_route": self.handle_follow_route,
            "game.input.send_key": self.handle_send_key,
            "game.view.get_position": self.handle_get_position,
            "game.list_routes": self.handle_list_routes,
            "game.trainer.start": self.handle_trainer_start,
            "game.trainer.stop": self.handle_trainer_stop,
            "game.trainer.status": self.handle_trainer_status,
            "game.trainer.calibrate": self.handle_trainer_calibrate,
            "game.trainer.list": self.handle_trainer_list,
            "game.action.classify": self.handle_action_classify,
            "game.action.execute": self.handle_action_execute,
            "game.action.list": self.handle_action_list,
            "game.state.capture": self.handle_state_capture,
            "game.state.record.start": self.handle_state_record_start,
            "game.state.record.stop": self.handle_state_record_stop,
            "game.state.record.status": self.handle_state_record_status,
            "game.imitation.start": self.handle_imitation_start,
            "game.imitation.stop": self.handle_imitation_stop,
            "game.imitation.status": self.handle_imitation_status,
            "game.function.list": self.handle_function_list,
            "game.telemetry": self.handle_telemetry,
        }
        register_game_ipc(ipc_bridge, handlers)
        self._ipc_registered = True

    async def _plugin_initialize(self) -> None:
        logger.info("🚀 Initializing Game Automation plugin")
        config = self._resolve_config()
        self._locomotion = build_locomotion(config)
        self._wizard_adapter = build_adapter(self.hub)
        self._routes = load_routes(self._resolve_routes_dir(config))
        self._capabilities = self._build_capability_registry()
        self._action_catalog = build_default_action_catalog()
        self._action_classifier = ActionClassifier(self._action_catalog)
        self._action_logger = ActionLogger(self._resolve_action_log_path(config))
        self._screenshot_capture = ScreenshotCapture(
            self._resolve_screenshot_config(config)
        )
        self._state_capture = self._build_state_capture(config)
        self._environment_model = self._environment_model or EnvironmentModel()
        self._orchestrator = self._orchestrator or GameAutomationOrchestrator(
            self._environment_model
        )
        self._agent_lifecycle = self._agent_lifecycle or AgentLifecycle(
            agent_id=self.name
        )
        self._safety_guardrails = self._safety_guardrails or SafetyGuardrails()
        self._telemetry = self._telemetry or GameAutomationTelemetry()
        if self._phase2_registry is None:
            try:
                self._phase2_registry = get_phase2_registry()
            except Exception as exc:
                logger.warning(f"Phase2 registry unavailable: {exc}")
        try:
            self._agent_lifecycle.transition(
                AgentLifecycleState.READY, reason="plugin_initialized"
            )
        except ValueError as exc:
            logger.warning(f"Lifecycle transition skipped: {exc}")
        self._register_ipc_handlers()
        self._initialized = True
        logger.success("✅ Game Automation plugin initialized")

    async def _plugin_start(self) -> None:
        logger.info("▶️ Starting Game Automation plugin")
        self._register_ipc_handlers()
        if self._orchestrator and not self._orchestrator.active_episode:
            self._orchestrator.start_episode(metadata={"source": "plugin_start"})
        if self._agent_lifecycle:
            try:
                self._agent_lifecycle.transition(
                    AgentLifecycleState.RUNNING, reason="plugin_started"
                )
            except ValueError as exc:
                logger.warning(f"Lifecycle transition skipped: {exc}")
        if self._telemetry:
            self._telemetry.start_session()
        logger.success("🚀 Game Automation plugin started")

    async def _plugin_stop(self) -> None:
        logger.info("⏹️ Stopping Game Automation plugin")
        for trainer in list(self._trainers.values()):
            if getattr(trainer, "is_running", False):
                try:
                    await trainer.stop()
                except Exception as exc:
                    logger.warning(f"Failed to stop trainer cleanly: {exc}")
        self._trainers.clear()
        if self._orchestrator and self._orchestrator.active_episode:
            self._orchestrator.stop_episode()
        if self._agent_lifecycle:
            try:
                self._agent_lifecycle.transition(
                    AgentLifecycleState.READY, reason="plugin_stopped"
                )
            except ValueError as exc:
                logger.warning(f"Lifecycle transition skipped: {exc}")
        if self._telemetry:
            self._telemetry.end_session()
        if self._state_capture and self._state_capture.is_recording:
            await self._state_capture.stop_recording()
        logger.success("✅ Game Automation plugin stopped")

    async def _goto_wrapper(self, x: float, y: float) -> bool:
        if not self._wizard_adapter:
            return False
        result = await self._wizard_adapter.goto(x, y)
        return bool(result.get("success"))

    async def _send_key_wrapper(self, key: str, duration: float) -> bool:
        if not self._wizard_adapter:
            return False
        result = await self._wizard_adapter.send_key(key, duration)
        return bool(result.get("success"))

    def _build_route(self, route_name: str) -> Optional[Route]:
        raw_route = self._routes.get(route_name)
        if not raw_route:
            return None
        waypoints = [
            Waypoint.from_dict(item) for item in raw_route if isinstance(item, dict)
        ]
        return Route(name=route_name, location=route_name, waypoints=waypoints)

    async def _follow_route_manual(self, route: Route, forward: bool) -> Dict[str, Any]:
        points = list(route.waypoints if forward else reversed(route.waypoints))
        visited = 0
        for index, waypoint in enumerate(points):
            result = await self.handle_move_to(waypoint.x, waypoint.y, waypoint.z)
            if not result.get("success"):
                return {
                    "success": False,
                    "error": f"Failed at waypoint {index}",
                    "visited": visited,
                    "total": len(points),
                }
            if waypoint.action:
                await self.handle_send_key(waypoint.action, 0.3)
            visited += 1
        return {
            "success": True,
            "visited": visited,
            "total": len(points),
            "route": route.name,
        }

    async def handle_move_to(
        self, x: float, y: float, z: Optional[float] = None
    ) -> Dict[str, Any]:
        await self._ensure_initialized()
        if not self._wizard_adapter:
            return {"success": False, "error": "Wizard adapter not initialized"}

        z_value = None if z is None else self._coerce_float(z, 0.0)
        result = await self._wizard_adapter.goto(
            self._coerce_float(x, 0.0), self._coerce_float(y, 0.0), z_value
        )
        if result.get("success"):
            position = {"x": x, "y": y, "z": z}
            self._current_position = position
            await self.broadcast_event("position_updated", position)
        return result

    async def handle_follow_route(
        self, route_name: str, forward: bool = True
    ) -> Dict[str, Any]:
        await self._ensure_initialized()
        forward = self._coerce_bool(forward, True)
        if not self._wizard_adapter:
            return {"success": False, "error": "Wizard adapter not initialized"}
        route = self._build_route(route_name)
        if not route:
            return {"success": False, "error": f"Route '{route_name}' not found"}

        await self.broadcast_event(
            "route_started", {"route": route_name, "forward": forward}
        )

        if self._locomotion:
            result = await self._locomotion.follow_route(
                route, self._goto_wrapper, self._send_key_wrapper, forward
            )
        else:
            result = await self._follow_route_manual(route, forward)

        if result.get("success"):
            await self.broadcast_event("route_completed", {"route": route_name})
        else:
            await self.broadcast_event("route_error", {"route": route_name})
        return result

    async def handle_send_key(self, key: str, duration: float = 0.1) -> Dict[str, Any]:
        await self._ensure_initialized()
        if not self._wizard_adapter:
            return {"success": False, "error": "Wizard adapter not initialized"}
        if self._safety_guardrails:
            allowed, reason = self._safety_guardrails.validate_action(
                "press", {"key": key}
            )
            if not allowed:
                if self._telemetry:
                    self._telemetry.record_error()
                return {"success": False, "error": reason}
        result = await self._wizard_adapter.send_key(
            key, self._coerce_float(duration, 0.1)
        )
        if self._telemetry:
            self._telemetry.record_action(bool(result.get("success", False)))
        return result

    async def handle_get_position(self) -> Dict[str, Any]:
        await self._ensure_initialized()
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
        await self._ensure_initialized()
        return {
            "success": True,
            "routes": list(self._routes.keys()),
            "count": len(self._routes),
        }

    async def handle_trainer_start(
        self, name: str, difficulty: str = "easy", **kwargs
    ) -> Dict[str, Any]:
        await self._ensure_initialized()
        if not name:
            return {"success": False, "error": "Trainer name is required"}
        try:
            if name in self._trainers and self._trainers[name].is_running:
                return {
                    "success": False,
                    "error": f"Trainer '{name}' already running",
                }

            TrainerClass = get_trainer(name)
            config = build_trainer_config(difficulty, kwargs, name=name)
            trainer = TrainerClass(config, self._wizard_adapter)
            result = await trainer.start()

            if result.get("success"):
                self._trainers[name] = trainer
                await self.broadcast_event(
                    "trainer_started", {"name": name, "difficulty": difficulty}
                )

            return result
        except ValueError as exc:
            return {"success": False, "error": str(exc)}
        except Exception as exc:
            logger.error(f"Failed to start trainer '{name}': {exc}")
            return {"success": False, "error": str(exc)}

    async def handle_trainer_stop(self, name: str) -> Dict[str, Any]:
        await self._ensure_initialized()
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
        await self._ensure_initialized()
        if name:
            if name not in self._trainers:
                return {"success": False, "error": f"Trainer '{name}' not found"}
            return {"success": True, **self._trainers[name].get_status()}
        statuses = {n: t.get_status() for n, t in self._trainers.items()}
        return {"success": True, "trainers": statuses}

    async def handle_trainer_calibrate(self, name: str) -> Dict[str, Any]:
        await self._ensure_initialized()
        if name not in self._trainers:
            try:
                TrainerClass = get_trainer(name)
                trainer = TrainerClass(
                    build_trainer_config("easy", {}, name=name), self._wizard_adapter
                )
                return await trainer.calibrate()
            except ValueError as exc:
                return {"success": False, "error": str(exc)}
        return await self._trainers[name].calibrate()

    async def handle_trainer_list(self) -> Dict[str, Any]:
        await self._ensure_initialized()
        registry = list_trainers()
        return {
            "success": True,
            "available": registry["available"],
            "active": [n for n, t in self._trainers.items() if t.is_running],
        }

    def _merge_action_payload(
        self,
        action: Optional[str],
        payload: Optional[Dict[str, Any]],
        extra: Dict[str, Any],
    ) -> Dict[str, Any]:
        merged: Dict[str, Any] = {}
        if isinstance(payload, dict):
            merged.update(payload)
        merged.update({k: v for k, v in extra.items() if v is not None})
        if action and "action" not in merged:
            merged["action"] = action
        return merged

    def _build_action_context(self) -> Dict[str, Any]:
        return {
            "position": self._current_position,
            "active_trainers": [n for n, t in self._trainers.items() if t.is_running],
        }

    async def handle_action_list(self) -> Dict[str, Any]:
        await self._ensure_initialized()
        if not self._action_catalog:
            return {"success": False, "error": "Action catalog not initialized"}
        return {
            "success": True,
            "actions": [entry.__dict__ for entry in self._action_catalog.list()],
        }

    async def handle_action_classify(
        self,
        action: Optional[str] = None,
        payload: Optional[Dict[str, Any]] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        await self._ensure_initialized()
        if not self._action_classifier:
            return {"success": False, "error": "Action classifier not initialized"}
        merged = self._merge_action_payload(action, payload, kwargs)
        classification = self._action_classifier.classify(merged)
        self._last_action_payload = merged
        self._last_action_classification = classification.as_dict()
        self._last_action_timestamp = time.time()
        if self._action_logger:
            entry = self._action_logger.build_entry(
                action=classification.action,
                category=classification.category,
                payload=merged,
                result={"classification": classification.as_dict()},
                context=self._build_action_context(),
            )
            self._action_logger.log(entry)
        return {
            "success": True,
            "classification": classification.as_dict(),
        }

    async def handle_action_execute(
        self,
        action: Optional[str] = None,
        payload: Optional[Dict[str, Any]] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        await self._ensure_initialized()
        if not self._action_classifier:
            return {"success": False, "error": "Action classifier not initialized"}
        if not self._wizard_adapter:
            return {"success": False, "error": "Wizard adapter not initialized"}

        merged = self._merge_action_payload(action, payload, kwargs)
        classification = self._action_classifier.classify(merged)
        self._last_action_payload = merged
        self._last_action_classification = classification.as_dict()
        self._last_action_timestamp = time.time()
        if classification.action == "unknown":
            response = {
                "success": False,
                "error": "Unknown action",
                "classification": classification.as_dict(),
            }
            if self._action_logger:
                entry = self._action_logger.build_entry(
                    action=classification.action,
                    category=classification.category,
                    payload=merged,
                    result=response,
                    context=self._build_action_context(),
                )
                self._action_logger.log(entry)
            return response
        if self._safety_guardrails:
            allowed, reason = self._safety_guardrails.validate_action(
                classification.action, merged
            )
            if not allowed:
                if self._telemetry:
                    self._telemetry.record_error()
                response = {
                    "success": False,
                    "error": reason,
                    "classification": classification.as_dict(),
                }
                if self._action_logger:
                    entry = self._action_logger.build_entry(
                        action=classification.action,
                        category=classification.category,
                        payload=merged,
                        result=response,
                        context=self._build_action_context(),
                    )
                    self._action_logger.log(entry)
                return response

        result: Dict[str, Any]
        if classification.action == "move":
            x = merged.get("x")
            y = merged.get("y")
            if x is None or y is None:
                return {
                    "success": False,
                    "error": "x and y required for move action",
                    "classification": classification.as_dict(),
                }
            result = await self.handle_move_to(
                self._coerce_float(x, 0.0),
                self._coerce_float(y, 0.0),
                merged.get("z"),
            )
        elif classification.action == "follow_route":
            route_name = (
                merged.get("route_name") or merged.get("route") or merged.get("name")
            )
            if not route_name:
                return {
                    "success": False,
                    "error": "route_name required for follow_route",
                    "classification": classification.as_dict(),
                }
            forward = self._coerce_bool(merged.get("forward", True), True)
            result = await self.handle_follow_route(str(route_name), forward)
        elif classification.action == "press":
            key = merged.get("key") or merged.get("direction")
            if not key:
                return {
                    "success": False,
                    "error": "key required for press action",
                    "classification": classification.as_dict(),
                }
            duration = self._coerce_float(merged.get("duration"), 0.1)
            result = await self.handle_send_key(str(key), duration)
        elif classification.action == "click":
            x = merged.get("x")
            y = merged.get("y")
            element = merged.get("element") or merged.get("target")
            selector = merged.get("selector")
            element_id = merged.get("element_id")
            if (x is None or y is None) and not any(
                value not in (None, "") for value in (element, selector, element_id)
            ):
                return {
                    "success": False,
                    "error": "x/y coordinates or element/selector required for click action",
                    "classification": classification.as_dict(),
                }
            button = merged.get("button", "left")
            duration = self._coerce_float(merged.get("duration"), 0.1)
            result = await self._wizard_adapter.click(
                self._coerce_float(x, 0.0) if x is not None else None,
                self._coerce_float(y, 0.0) if y is not None else None,
                str(button),
                duration,
                element=str(element) if element is not None else None,
                selector=str(selector) if selector is not None else None,
                element_id=str(element_id) if element_id is not None else None,
            )
        elif classification.action == "open_menu":
            menu = merged.get("menu") or merged.get("name")
            if not menu:
                return {
                    "success": False,
                    "error": "menu required for open_menu action",
                    "classification": classification.as_dict(),
                }
            result = await self._wizard_adapter.open_menu(str(menu))
        elif classification.action == "close_menu":
            menu = merged.get("menu") or merged.get("name")
            result = await self._wizard_adapter.close_menu(str(menu) if menu else None)
        elif classification.action == "toggle_menu":
            menu = merged.get("menu") or merged.get("name")
            key = merged.get("key")
            if key:
                result = await self.handle_send_key(str(key), 0.1)
            elif menu:
                result = await self._wizard_adapter.open_menu(str(menu))
                if isinstance(result, dict) and not result.get("success", True):
                    result = await self._wizard_adapter.close_menu(str(menu))
            else:
                result = await self._wizard_adapter.close_menu(None)
        elif classification.action == "navigate_menu":
            direction = merged.get("direction") or merged.get("key")
            if not direction:
                return {
                    "success": False,
                    "error": "direction or key required for navigate_menu action",
                    "classification": classification.as_dict(),
                }
            count = int(self._coerce_float(merged.get("count"), 1))
            duration = self._coerce_float(merged.get("duration"), 0.1)
            result = {"success": True, "steps": 0}
            for _ in range(max(1, count)):
                step_result = await self.handle_send_key(str(direction), duration)
                result = step_result
                if not step_result.get("success", True):
                    break
                result["steps"] = result.get("steps", 0) + 1
        elif classification.action == "scroll":
            direction = str(merged.get("direction", "down")).lower()
            amount = int(self._coerce_float(merged.get("amount"), 1))
            duration = self._coerce_float(merged.get("duration"), 0.1)
            if direction in {"up", "page_up", "pageup"}:
                key = "PAGEUP"
            elif direction in {"down", "page_down", "pagedown"}:
                key = "PAGEDOWN"
            elif direction in {"left", "right"}:
                key = direction.upper()
            else:
                key = "DOWN"
            result = {"success": True, "steps": 0, "direction": direction}
            for _ in range(max(1, amount)):
                step_result = await self.handle_send_key(key, duration)
                result = step_result
                if not step_result.get("success", True):
                    break
                result["steps"] = result.get("steps", 0) + 1
        elif classification.action == "select_menu":
            element = merged.get("element") or merged.get("target")
            selector = merged.get("selector")
            element_id = merged.get("element_id")
            x = merged.get("x")
            y = merged.get("y")
            index = merged.get("index")
            if element or selector or element_id or (x is not None and y is not None):
                result = await self._wizard_adapter.click(
                    self._coerce_float(x, 0.0) if x is not None else None,
                    self._coerce_float(y, 0.0) if y is not None else None,
                    "left",
                    self._coerce_float(merged.get("duration"), 0.1),
                    element=str(element) if element is not None else None,
                    selector=str(selector) if selector is not None else None,
                    element_id=str(element_id) if element_id is not None else None,
                )
            elif index is not None:
                steps = max(0, int(self._coerce_float(index, 0)))
                result = {"success": True, "steps": 0}
                for _ in range(steps):
                    step_result = await self.handle_send_key("DOWN", 0.1)
                    result = step_result
                    if not step_result.get("success", True):
                        break
                    result["steps"] = result.get("steps", 0) + 1
                if result.get("success", True):
                    result = await self.handle_send_key("ENTER", 0.1)
            else:
                return {
                    "success": False,
                    "error": "select_menu requires index or element/selector/coords",
                    "classification": classification.as_dict(),
                }
        elif classification.action == "confirm":
            key = merged.get("key") or "ENTER"
            result = await self.handle_send_key(str(key), 0.1)
        elif classification.action == "cancel":
            key = merged.get("key") or "ESC"
            result = await self.handle_send_key(str(key), 0.1)
        elif classification.action == "open_settings":
            menu = merged.get("menu") or merged.get("name") or "settings"
            result = await self._wizard_adapter.open_menu(str(menu))
        elif classification.action == "close_settings":
            menu = merged.get("menu") or merged.get("name") or "settings"
            result = await self._wizard_adapter.close_menu(str(menu))
        elif classification.action == "cast_spell":
            spell = merged.get("spell")
            if not spell:
                return {
                    "success": False,
                    "error": "spell required for cast_spell action",
                    "classification": classification.as_dict(),
                }
            target = merged.get("target")
            slot = merged.get("slot")
            result = await self._wizard_adapter.cast_spell(
                str(spell),
                target=str(target) if target is not None else None,
                slot=int(slot) if slot is not None else None,
            )
        elif classification.action == "attack":
            target = merged.get("target")
            if target is None:
                return {
                    "success": False,
                    "error": "target required for attack action",
                    "classification": classification.as_dict(),
                }
            spell = merged.get("spell")
            result = await self._wizard_adapter.attack(
                target,
                spell=str(spell) if spell is not None else None,
            )
        elif classification.action == "interact":
            result = await self._wizard_adapter.interact()
        elif classification.action == "wait":
            duration = self._coerce_float(merged.get("duration"), 0.5)
            await asyncio.sleep(duration)
            result = {"success": True, "duration": duration}
        else:
            return {
                "success": False,
                "error": f"Action '{classification.action}' not implemented",
                "classification": classification.as_dict(),
            }

        if self._action_logger:
            entry = self._action_logger.build_entry(
                action=classification.action,
                category=classification.category,
                payload=merged,
                result={
                    "classification": classification.as_dict(),
                    "result": result if isinstance(result, dict) else {"result": result},
                },
                context=self._build_action_context(),
            )
            self._action_logger.log(entry)
        if self._orchestrator:
            self._orchestrator.record_action(classification.action, merged)
        success = (
            bool(result.get("success", True)) if isinstance(result, dict) else True
        )
        if self._telemetry:
            self._telemetry.record_action(success)
        if self._phase2_registry:
            try:
                self._phase2_registry.input_replay.record_event(
                    {
                        "action": classification.action,
                        "payload": merged,
                        "success": success,
                    }
                )
            except Exception as exc:
                logger.debug(f"Phase2 input replay record failed: {exc}")

        return {
            "success": success,
            "classification": classification.as_dict(),
            "result": result,
        }

    def _parse_region(self, region: Any) -> Optional[tuple[int, int, int, int]]:
        if isinstance(region, (list, tuple)) and len(region) == 4:
            try:
                return (int(region[0]), int(region[1]), int(region[2]), int(region[3]))
            except (TypeError, ValueError):
                return None
        if isinstance(region, dict):
            try:
                return (
                    int(region.get("x", 0)),
                    int(region.get("y", 0)),
                    int(region.get("width", 0)),
                    int(region.get("height", 0)),
                )
            except (TypeError, ValueError):
                return None
        return None

    async def handle_state_capture(
        self,
        include_screenshot: bool = False,
        region: Optional[Any] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        await self._ensure_initialized()
        if not self._wizard_adapter:
            return {"success": False, "error": "Wizard adapter not initialized"}

        state_response = await self._wizard_adapter.get_game_state()
        if not isinstance(state_response, dict):
            state_response = {"success": True, "data": state_response}

        if not state_response.get("success", True):
            return state_response

        state = (
            state_response.get("data") if "data" in state_response else state_response
        )
        screenshot_meta = None
        if include_screenshot and self._screenshot_capture:
            screenshot_meta = self._screenshot_capture.capture_metadata(
                region=self._parse_region(region)
            )
        observation = None
        if self._orchestrator and isinstance(state, dict):
            observation = self._orchestrator.record_observation(state)
            if self._telemetry:
                self._telemetry.record_observation()
            if self._phase2_registry:
                try:
                    self._phase2_registry.feature_store.write_features({"state": state})
                    if screenshot_meta:
                        self._phase2_registry.window_capture.capture_frame(
                            {"screenshot": screenshot_meta}
                        )
                except Exception as exc:
                    logger.debug(f"Phase2 capture record failed: {exc}")

        return {
            "success": True,
            "state": state,
            "screenshot": screenshot_meta,
            "observation": observation.to_dict() if observation else None,
        }

    async def handle_state_record_start(
        self,
        session_id: Optional[str] = None,
        fps: Optional[float] = None,
        include_screenshots: Optional[bool] = None,
        metadata: Optional[Dict[str, Any]] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        await self._ensure_initialized()
        if not self._wizard_adapter:
            return {"success": False, "error": "Wizard adapter not initialized"}
        if not self._state_capture:
            self._state_capture = self._build_state_capture(self._resolve_config())
        if fps:
            self._state_capture.config.target_fps = self._coerce_float(fps, 2.0)
        if include_screenshots is not None:
            self._state_capture.config.capture_screenshots = self._coerce_bool(
                include_screenshots, True
            )
        session_id = session_id or f"session_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
        return await self._state_capture.start_recording(
            session_id, metadata=metadata or {}
        )

    async def handle_state_record_stop(self, **kwargs) -> Dict[str, Any]:
        await self._ensure_initialized()
        if not self._state_capture:
            return {"success": False, "error": "State capture not initialized"}
        return await self._state_capture.stop_recording()

    async def handle_state_record_status(self, **kwargs) -> Dict[str, Any]:
        await self._ensure_initialized()
        if not self._state_capture:
            return {"success": False, "error": "State capture not initialized"}
        return {"success": True, "status": self._state_capture.status()}

    async def handle_imitation_start(
        self,
        interval_ms: int = 100,
        session_name: Optional[str] = None,
        fps: Optional[int] = None,
        profile: Optional[str] = None,
        config_path: Optional[str] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        await self._ensure_initialized()
        if not self._wizard_adapter:
            return {"success": False, "error": "Wizard adapter not initialized"}
        result = await self._wizard_adapter.start_imitation_capture(
            interval_ms=interval_ms,
            session_name=session_name,
            fps=fps,
            profile=profile,
            config_path=config_path,
        )
        if self._phase2_registry:
            try:
                self._phase2_registry.demo_capture.record_event(
                    {
                        "event": "imitation_start",
                        "interval_ms": interval_ms,
                        "session_name": session_name,
                        "fps": fps,
                        "profile": profile,
                        "config_path": config_path,
                        "success": bool(result.get("success", True)),
                    }
                )
            except Exception as exc:
                logger.debug(f"Phase2 demo capture record failed: {exc}")
        return result

    async def handle_imitation_stop(self, **kwargs) -> Dict[str, Any]:
        await self._ensure_initialized()
        if not self._wizard_adapter:
            return {"success": False, "error": "Wizard adapter not initialized"}
        result = await self._wizard_adapter.stop_imitation_capture()
        if self._phase2_registry:
            try:
                self._phase2_registry.demo_capture.record_event(
                    {
                        "event": "imitation_stop",
                        "success": bool(result.get("success", True)),
                        "summary": result,
                    }
                )
            except Exception as exc:
                logger.debug(f"Phase2 demo capture record failed: {exc}")
        return result

    async def handle_imitation_status(self, **kwargs) -> Dict[str, Any]:
        await self._ensure_initialized()
        if not self._wizard_adapter:
            return {"success": False, "error": "Wizard adapter not initialized"}
        return await self._wizard_adapter.imitation_status()

    async def handle_template_capture(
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
        **kwargs,
    ) -> Dict[str, Any]:
        await self._ensure_initialized()
        if not self._wizard_adapter:
            return {"success": False, "error": "Wizard adapter not initialized"}
        return await self._wizard_adapter.capture_template(
            template=template,
            x=int(x),
            y=int(y),
            width=int(width),
            height=int(height),
            padding=int(padding or 0),
            source=source,
            overwrite=bool(overwrite),
            reload=bool(reload),
            ensure_foreground=bool(ensure_foreground),
        )

    async def handle_template_capture_cursor(
        self,
        template: str,
        size: Optional[int] = None,
        width: Optional[int] = None,
        height: Optional[int] = None,
        padding: int = 0,
        overwrite: bool = False,
        reload: bool = True,
        **kwargs,
    ) -> Dict[str, Any]:
        await self._ensure_initialized()
        if not self._wizard_adapter:
            return {"success": False, "error": "Wizard adapter not initialized"}
        return await self._wizard_adapter.capture_template_cursor(
            template=template,
            size=int(size) if size is not None else None,
            width=int(width) if width is not None else None,
            height=int(height) if height is not None else None,
            padding=int(padding or 0),
            overwrite=bool(overwrite),
            reload=bool(reload),
        )

    async def handle_function_list(self) -> Dict[str, Any]:
        await self._ensure_initialized()
        if not self._capabilities:
            return {"success": False, "error": "Capabilities not initialized"}
        return {"success": True, "functions": self._capabilities.list()}

    async def handle_telemetry(self) -> Dict[str, Any]:
        await self._ensure_initialized()
        if not self._telemetry:
            return {"success": False, "error": "Telemetry not initialized"}
        snapshot = self._telemetry.snapshot()
        return {"success": True, "telemetry": snapshot.to_dict()}

    async def _execute_capability_impl(
        self,
        capability_name: str,
        data: Any,
        context: Dict[str, Any],
        workflow_id: Optional[str] = None,
    ) -> Any:
        await self.initialize()
        payload = data if isinstance(data, dict) else {}
        action = payload.get("command") or payload.get("action")
        command = self._resolve_command(action) if action else None
        if command is None:
            command = self._resolve_command(capability_name)

        if command == "game.move_to":
            return await self.handle_move_to(
                self._coerce_float(payload.get("x"), 0.0),
                self._coerce_float(payload.get("y"), 0.0),
                payload.get("z"),
            )
        if command == "game.follow_route":
            route_name = (
                payload.get("route_name") or payload.get("route") or payload.get("name")
            )
            if not route_name:
                return {"success": False, "error": "route_name required"}
            forward = self._coerce_bool(payload.get("forward", True), True)
            return await self.handle_follow_route(str(route_name), forward)
        if command == "game.send_key":
            key = payload.get("key")
            if not key:
                return {"success": False, "error": "key required"}
            duration = self._coerce_float(payload.get("duration"), 0.1)
            return await self.handle_send_key(str(key), duration)
        if command == "game.get_position":
            return await self.handle_get_position()
        if command == "game.list_routes":
            return await self.handle_list_routes()
        if command == "game.action.list":
            return await self.handle_action_list()
        if command == "game.action.classify":
            action_name = payload.get("action") or payload.get("name")
            return await self.handle_action_classify(action_name, payload)
        if command == "game.action.execute":
            action_name = payload.get("action") or payload.get("name")
            return await self.handle_action_execute(action_name, payload)
        if command == "game.state.capture":
            include = self._coerce_bool(payload.get("include_screenshot", False), False)
            region = payload.get("region")
            return await self.handle_state_capture(
                include_screenshot=include, region=region
            )
        if command == "game.state.record.start":
            session_id = payload.get("session_id") or payload.get("session")
            fps = payload.get("fps")
            include_screenshots = payload.get("include_screenshots")
            metadata = payload.get("metadata")
            return await self.handle_state_record_start(
                session_id=str(session_id) if session_id else None,
                fps=float(fps) if fps is not None else None,
                include_screenshots=include_screenshots,
                metadata=metadata if isinstance(metadata, dict) else None,
            )
        if command == "game.state.record.stop":
            return await self.handle_state_record_stop()
        if command == "game.state.record.status":
            return await self.handle_state_record_status()
        if command == "game.telemetry":
            return await self.handle_telemetry()
        if command == "game.imitation.start":
            interval_ms = int(payload.get("interval_ms", 100) or 100)
            session_name = payload.get("session_name") or payload.get("session")
            fps = payload.get("fps")
            fps_val = int(fps) if fps is not None else None
            profile = payload.get("profile")
            config_path = payload.get("config_path") or payload.get("config")
            return await self.handle_imitation_start(
                interval_ms=interval_ms,
                session_name=str(session_name) if session_name else None,
                fps=fps_val,
                profile=str(profile) if profile else None,
                config_path=str(config_path) if config_path else None,
            )
        if command == "game.imitation.stop":
            return await self.handle_imitation_stop()
        if command == "game.imitation.status":
            return await self.handle_imitation_status()
        if command == "game.template.capture":
            template = payload.get("template") or payload.get("name")
            if not template:
                return {"success": False, "error": "template required"}
            x = payload.get("x")
            y = payload.get("y")
            width = payload.get("width")
            height = payload.get("height")
            if x is None or y is None or width is None or height is None:
                return {"success": False, "error": "x, y, width, height required"}
            return await self.handle_template_capture(
                template=str(template),
                x=int(x),
                y=int(y),
                width=int(width),
                height=int(height),
                padding=int(payload.get("padding") or 0),
                source=payload.get("source"),
                overwrite=self._coerce_bool(payload.get("overwrite", False), False),
                reload=self._coerce_bool(payload.get("reload", True), True),
                ensure_foreground=self._coerce_bool(
                    payload.get("ensure_foreground", True), True
                ),
            )
        if command == "game.template.capture_cursor":
            template = payload.get("template") or payload.get("name")
            if not template:
                return {"success": False, "error": "template required"}
            return await self.handle_template_capture_cursor(
                template=str(template),
                size=payload.get("size"),
                width=payload.get("width"),
                height=payload.get("height"),
                padding=int(payload.get("padding") or 0),
                overwrite=self._coerce_bool(payload.get("overwrite", False), False),
                reload=self._coerce_bool(payload.get("reload", True), True),
            )
        if command == "game.trainer.start":
            name = (
                payload.get("name")
                or payload.get("trainer")
                or payload.get("trainer_name")
            )
            if not name:
                return {"success": False, "error": "trainer name required"}
            difficulty = payload.get("difficulty", "easy")
            extra = {
                k: v
                for k, v in payload.items()
                if k
                not in {
                    "name",
                    "trainer",
                    "trainer_name",
                    "difficulty",
                    "command",
                    "action",
                }
            }
            return await self.handle_trainer_start(str(name), str(difficulty), **extra)
        if command == "game.trainer.stop":
            name = (
                payload.get("name")
                or payload.get("trainer")
                or payload.get("trainer_name")
            )
            if not name:
                return {"success": False, "error": "trainer name required"}
            return await self.handle_trainer_stop(str(name))
        if command == "game.trainer.status":
            name = (
                payload.get("name")
                or payload.get("trainer")
                or payload.get("trainer_name")
            )
            return await self.handle_trainer_status(str(name) if name else None)
        if command == "game.trainer.calibrate":
            name = (
                payload.get("name")
                or payload.get("trainer")
                or payload.get("trainer_name")
            )
            if not name:
                return {"success": False, "error": "trainer name required"}
            return await self.handle_trainer_calibrate(str(name))
        if command == "game.trainer.list":
            return await self.handle_trainer_list()
        if command == "game.function.list":
            return await self.handle_function_list()

        return {
            "capability": capability_name,
            "input_data": data,
            "processed": True,
            "timestamp": datetime.now().isoformat(),
            "message": f"No matching command for {capability_name}",
        }

    def get_info(self) -> Dict[str, Any]:
        registry = list_trainers()
        return {
            "name": self.name,
            "type": self.manifest.plugin_type.value,
            "version": self.manifest.version,
            "routes_loaded": len(self._routes),
            "current_position": self._current_position,
            "wizard_adapter_ready": self._wizard_adapter is not None,
            "available_trainers": registry["available"],
            "active_trainers": [n for n, t in self._trainers.items() if t.is_running],
        }

    async def setup(self) -> bool:
        try:
            return await self.initialize()
        except Exception as exc:
            logger.error(f"Game automation setup failed: {exc}")
            return False

    async def shutdown(self) -> bool:
        try:
            await self.stop()
            return True
        except Exception as exc:
            logger.error(f"Game automation shutdown failed: {exc}")
            return False


class GameAutomationPlugin(Plugin):
    """Legacy-compatible entry point for Game Automation."""

    def __init__(self, config: Optional[AASConfig] = None, hub: Any = None):
        super().__init__(_build_manifest(), hub)
        self._aas_config = config


def create_plugin(hub=None) -> Plugin:
    """Create plugin instance."""
    return Plugin(_build_manifest(), hub)


def get_plugin():
    """Legacy plugin entry point."""
    return create_plugin()


def register(hub):
    """Plugin registration entry point."""
    return create_plugin(hub)
