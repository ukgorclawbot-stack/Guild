"""
Home Assistant WebSocket Manager

Real-time state update streaming from Home Assistant via WebSocket.
Integrates with AAS WebSocket infrastructure for live home automation.

Features:
1. WebSocket connection pooling with reconnection logic
2. Real-time entity state updates subscription
3. Event streaming (state changes, automations, etc.)
4. Bi-directional service call execution
5. Connection health monitoring
6. Automatic message filtering and routing
7. Integration with vision analysis for reactive automation
"""

import asyncio
import json
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
import hashlib

from loguru import logger

# WebSocket and networking
from websockets.asyncio.client import connect
from websockets.client import ClientConnection

# Config
from core.config import load_config
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)

# Event bus
try:
    EVENT_BUS_AVAILABLE = True
except ImportError:
    EVENT_BUS_AVAILABLE = False
    logger.warning("EventBus not available for Home Assistant WebSocket integration")


class HAEventType(Enum):
    """Home Assistant event types"""

    STATE_CHANGED = "state_changed"
    SERVICE_CALLED = "service_called"
    AUTOMATION_TRIGGERED = "automation_triggered"
    SCRIPT_STARTED = "script_started"
    TIMER_FINISHED = "timer_finished"
    SCENE_ACTIVATED = "scene_activated"
    COMPONENT_LOADED = "component_loaded"
    SHUTDOWN_REQUEST = "shutdown_request"


class EntityChangeType(Enum):
    """Entity change classification"""

    STATE_CHANGE = "state_change"
    ATTRIBUTE_CHANGE = "attribute_change"
    CREATION = "creation"
    DELETION = "deletion"


@dataclass
class EntityState:
    """Snapshot of entity state"""

    entity_id: str
    state: str
    attributes: Dict[str, Any] = field(default_factory=dict)
    last_updated: str = ""
    last_changed: str = ""

    def __post_init__(self):
        if not self.last_updated:
            self.last_updated = datetime.now().isoformat()
        if not self.last_changed:
            self.last_changed = datetime.now().isoformat()

    def fingerprint(self) -> str:
        """Get hash of current state for change detection."""
        data = f"{self.entity_id}:{self.state}:{json.dumps(self.attributes, sort_keys=True)}"
        return hashlib.sha256(data.encode()).hexdigest()


@dataclass
class StateChangeEvent:
    """State change event from Home Assistant"""

    entity_id: str
    old_state: Optional[EntityState]
    new_state: EntityState
    change_type: EntityChangeType
    timestamp: datetime = field(default_factory=datetime.now)
    triggered_automation: Optional[str] = None


@dataclass
class HAMessage:
    """Home Assistant WebSocket message"""

    type: str
    msg_id: Optional[int] = None
    result: Optional[Dict[str, Any]] = None
    event: Optional[Dict[str, Any]] = None
    success: bool = True
    error: Optional[Dict[str, str]] = None


class HomeAssistantWebSocketManager(LifecycleStateMixin):
    """
    Manages WebSocket connection to Home Assistant.

    Provides:
    - Real-time entity state subscriptions
    - Event streaming
    - Service call invocation
    - Automatic reconnection
    - Message routing
    """

    def __init__(self):
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        try:
            self.config = load_config(use_db=False)
            self.ha_url = (
                getattr(self.config, "home_assistant_url", "http://localhost:8123")
                or "http://localhost:8123"
            )
            self.ha_token = getattr(self.config, "home_assistant_token", "") or ""
        except Exception:
            self.config = None
            self.ha_url = "http://localhost:8123"
            self.ha_token = ""

        # Convert HTTP to WebSocket URL
        if self.ha_url.startswith("http://"):
            self.ws_url = self.ha_url.replace("http://", "ws://")
        elif self.ha_url.startswith("https://"):
            self.ws_url = self.ha_url.replace("https://", "wss://")
        else:
            self.ws_url = self.ha_url

        if not self.ws_url.endswith("/api/websocket"):
            self.ws_url = self.ws_url.rstrip("/") + "/api/websocket"

        # Connection state
        self.ws: Optional[ClientConnection] = None
        self.connected = False
        self.authenticated = False
        self.connection_task: Optional[asyncio.Task] = None

        # Message handling
        self.message_id = 0
        self.pending_messages: Dict[int, asyncio.Future] = {}
        self.subscriptions: Dict[int, Callable] = {}  # msg_id -> callback

        # State tracking
        self.entity_states: Dict[str, EntityState] = {}
        self.state_fingerprints: Dict[str, str] = {}  # Track changes

        # Listeners and callbacks
        self.state_change_listeners: List[Callable[[StateChangeEvent], None]] = []
        self.event_listeners: Dict[HAEventType, List[Callable]] = {}

        # Metrics
        self.messages_sent = 0
        self.messages_received = 0
        self.reconnection_attempts = 0
        self.last_heartbeat = datetime.now()

        logger.info(
            f"🌐 Home Assistant WebSocket Manager initialized (URL: {self.ws_url})"
        )
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        health_status = (
            HealthStatus.HEALTHY
            if self.connected and self.authenticated
            else HealthStatus.DEGRADED
        )
        payload = (
            StatusPayloadBuilder(service_name="HomeAssistantWebSocketManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_metric("connected", self.connected)
            .with_metric("authenticated", self.authenticated)
            .with_metric("messages_sent", self.messages_sent)
            .with_metric("messages_received", self.messages_received)
            .with_metric("entities_tracked", len(self.entity_states))
            .build()
        )
        payload["type"] = "HomeAssistantWebSocketManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        checks = {
            "ws_url_configured": bool(self.ws_url),
            "entity_store_accessible": isinstance(self.entity_states, dict),
            "subscription_registry_accessible": isinstance(self.subscriptions, dict),
            "message_tracking_accessible": self.messages_sent >= 0
            and self.messages_received >= 0,
        }
        is_healthy = all(checks.values())
        status = (
            HealthStatus.HEALTHY
            if is_healthy and self.connected and self.authenticated
            else HealthStatus.DEGRADED
            if is_healthy
            else HealthStatus.UNHEALTHY
        )
        return HealthCheckResult(
            status=status,
            is_healthy=is_healthy,
            message=f"HomeAssistantWebSocketManager connected={self.connected}, authenticated={self.authenticated}",
            checks=checks,
        )

    def on_state_change(self, callback: Callable[[StateChangeEvent], None]):
        """Register state change listener."""
        self.state_change_listeners.append(callback)

    def on_event(self, event_type: HAEventType, callback: Callable):
        """Register event listener."""
        if event_type not in self.event_listeners:
            self.event_listeners[event_type] = []
        self.event_listeners[event_type].append(callback)

    async def connect(self) -> bool:
        """Connect to Home Assistant WebSocket."""

        try:
            logger.info(f"🔌 Connecting to Home Assistant: {self.ws_url}")

            # Connect
            self.ws = await connect(
                self.ws_url,
                ping_interval=20,
                ping_timeout=10,
            )

            # Wait for auth request
            auth_msg = await asyncio.wait_for(self.ws.recv(), timeout=5.0)
            auth_data = json.loads(auth_msg)

            if auth_data.get("type") != "auth_required":
                logger.error(f"Unexpected message: {auth_data}")
                return False

            # Authenticate
            auth_payload = {
                "type": "auth",
                "access_token": self.ha_token,
            }
            await self.ws.send(json.dumps(auth_payload))

            # Wait for auth result
            auth_result = await asyncio.wait_for(self.ws.recv(), timeout=5.0)
            auth_result_data = json.loads(auth_result)

            if auth_result_data.get("type") != "auth_ok":
                logger.error(f"Authentication failed: {auth_result_data}")
                return False

            self.connected = True
            self.authenticated = True
            self.reconnection_attempts = 0
            logger.success("✅ Home Assistant WebSocket authenticated")

            return True

        except Exception as e:
            logger.error(f"Connection failed: {e}")
            self.connected = False
            self.authenticated = False
            return False

    async def subscribe_to_events(self) -> bool:
        """Subscribe to all Home Assistant events."""

        if not self.authenticated:
            return False

        try:
            msg_id = self._get_next_msg_id()

            payload = {
                "id": msg_id,
                "type": "subscribe_events",
            }

            future = asyncio.Future()
            self.pending_messages[msg_id] = future

            await self.ws.send(json.dumps(payload))
            self.messages_sent += 1

            # Wait for subscription confirmation
            result = await asyncio.wait_for(future, timeout=5.0)

            if result.get("success"):
                self.subscriptions[msg_id] = self._handle_event
                logger.info(
                    f"📨 Subscribed to Home Assistant events (msg_id: {msg_id})"
                )
                return True
            else:
                logger.error(f"Event subscription failed: {result}")
                return False

        except Exception as e:
            logger.error(f"Event subscription error: {e}")
            return False

    async def subscribe_to_entities(self, entities: Optional[List[str]] = None) -> bool:
        """Subscribe to specific entity state changes."""

        if not self.authenticated:
            return False

        try:
            msg_id = self._get_next_msg_id()

            payload = {
                "id": msg_id,
                "type": "subscribe_entities",
            }

            future = asyncio.Future()
            self.pending_messages[msg_id] = future

            await self.ws.send(json.dumps(payload))
            self.messages_sent += 1

            result = await asyncio.wait_for(future, timeout=5.0)

            if result.get("success"):
                logger.info("📊 Subscribed to entity state updates")
                return True

            return False

        except Exception as e:
            logger.error(f"Entity subscription error: {e}")
            return False

    async def call_service(
        self, domain: str, service: str, service_data: Optional[Dict[str, Any]] = None
    ) -> bool:
        """Call a Home Assistant service."""

        if not self.authenticated:
            logger.error("Not authenticated")
            return False

        try:
            msg_id = self._get_next_msg_id()

            payload = {
                "id": msg_id,
                "type": "call_service",
                "domain": domain,
                "service": service,
            }

            if service_data:
                payload["service_data"] = service_data

            future = asyncio.Future()
            self.pending_messages[msg_id] = future

            await self.ws.send(json.dumps(payload))
            self.messages_sent += 1

            result = await asyncio.wait_for(future, timeout=10.0)

            return result.get("success", False)

        except Exception as e:
            logger.error(f"Service call error: {e}")
            return False

    async def get_states(self) -> Dict[str, EntityState]:
        """Get all entity states."""

        if not self.authenticated:
            return {}

        try:
            msg_id = self._get_next_msg_id()

            payload = {
                "id": msg_id,
                "type": "get_states",
            }

            future = asyncio.Future()
            self.pending_messages[msg_id] = future

            await self.ws.send(json.dumps(payload))
            self.messages_sent += 1

            result = await asyncio.wait_for(future, timeout=5.0)

            if result.get("success") and "result" in result:
                states = {}
                for state_data in result["result"]:
                    entity_id = state_data.get("entity_id", "")
                    state = EntityState(
                        entity_id=entity_id,
                        state=state_data.get("state", "unknown"),
                        attributes=state_data.get("attributes", {}),
                        last_updated=state_data.get("last_updated", ""),
                        last_changed=state_data.get("last_changed", ""),
                    )
                    states[entity_id] = state
                    self.entity_states[entity_id] = state

                return states

            return {}

        except Exception as e:
            logger.error(f"Get states error: {e}")
            return {}

    async def listen_messages(self):
        """Listen for incoming WebSocket messages."""

        if not self.ws:
            return

        try:
            async for message in self.ws:
                self.messages_received += 1
                self.last_heartbeat = datetime.now()

                try:
                    data = json.loads(message)
                    await self._process_message(data)
                except json.JSONDecodeError:
                    logger.warning(f"Invalid JSON received: {message[:100]}")

        except asyncio.CancelledError:
            logger.info("Message listener cancelled")
        except Exception as e:
            logger.error(f"Message listener error: {e}")
            self.connected = False

    async def _process_message(self, data: Dict[str, Any]):
        """Process incoming WebSocket message."""

        msg_type = data.get("type")
        msg_id = data.get("id")

        # Handle message responses
        if msg_id and msg_id in self.pending_messages:
            future = self.pending_messages.pop(msg_id)
            if not future.done():
                future.set_result(data)

        # Handle events
        if msg_type == "event":
            event_data = data.get("event", {})
            event_type = event_data.get("event_type")

            # Handle state changes
            if event_type == HAEventType.STATE_CHANGED.value:
                await self._handle_state_change(event_data)

            # Trigger event listeners
            try:
                event_enum = HAEventType(event_type)
                if event_enum in self.event_listeners:
                    for listener in self.event_listeners[event_enum]:
                        try:
                            if asyncio.iscoroutinefunction(listener):
                                await listener(event_data)
                            else:
                                listener(event_data)
                        except Exception as e:
                            logger.error(f"Event listener error: {e}")
            except ValueError:
                # Unknown event type
                pass

        # Handle pong
        elif msg_type == "pong":
            pass

    async def _handle_state_change(self, event_data: Dict[str, Any]):
        """Handle state_changed event."""

        entity_id = event_data.get("data", {}).get("entity_id", "")

        old_state_data = event_data.get("data", {}).get("old_state", {})
        old_state = None
        if old_state_data:
            old_state = EntityState(
                entity_id=old_state_data.get("entity_id", entity_id),
                state=old_state_data.get("state", "unknown"),
                attributes=old_state_data.get("attributes", {}),
                last_updated=old_state_data.get("last_updated", ""),
                last_changed=old_state_data.get("last_changed", ""),
            )

        new_state_data = event_data.get("data", {}).get("new_state", {})
        new_state = EntityState(
            entity_id=new_state_data.get("entity_id", entity_id),
            state=new_state_data.get("state", "unknown"),
            attributes=new_state_data.get("attributes", {}),
            last_updated=new_state_data.get("last_updated", ""),
            last_changed=new_state_data.get("last_changed", ""),
        )

        # Determine change type
        if not old_state:
            change_type = EntityChangeType.CREATION
        else:
            change_type = EntityChangeType.STATE_CHANGE

        # Track state
        self.entity_states[entity_id] = new_state

        # Create event
        state_change = StateChangeEvent(
            entity_id=entity_id,
            old_state=old_state,
            new_state=new_state,
            change_type=change_type,
        )

        # Trigger listeners
        for listener in self.state_change_listeners:
            try:
                if asyncio.iscoroutinefunction(listener):
                    await listener(state_change)
                else:
                    listener(state_change)
            except Exception as e:
                logger.error(f"State change listener error: {e}")

    async def run(self):
        """Main connection loop with reconnection logic."""

        while True:
            try:
                # Connect
                if not self.connected:
                    self.reconnection_attempts += 1
                    if not await self.connect():
                        await asyncio.sleep(5 * self.reconnection_attempts)
                        continue

                # Subscribe
                await self.subscribe_to_events()
                await self.subscribe_to_entities()

                # Get initial states
                await self.get_states()

                # Listen to messages
                await self.listen_messages()

            except Exception as e:
                logger.error(f"Connection loop error: {e}")
                self.connected = False
                self.authenticated = False
                await asyncio.sleep(5)

    async def stop(self):
        """Stop WebSocket connection."""

        if self.ws:
            await self.ws.close()

        self.connected = False
        self.authenticated = False

    def _get_next_msg_id(self) -> int:
        """Get next message ID."""
        self.message_id += 1
        return self.message_id

    async def get_metrics(self) -> Dict[str, Any]:
        """Get connection metrics."""
        return {
            "connected": self.connected,
            "authenticated": self.authenticated,
            "messages_sent": self.messages_sent,
            "messages_received": self.messages_received,
            "reconnection_attempts": self.reconnection_attempts,
            "last_heartbeat": self.last_heartbeat.isoformat(),
            "entities_tracked": len(self.entity_states),
            "listeners_registered": len(self.state_change_listeners),
        }


# Singleton instance
_ws_manager: Optional[HomeAssistantWebSocketManager] = None


async def setup_home_assistant_websocket() -> HomeAssistantWebSocketManager:
    """Set up Home Assistant WebSocket manager."""
    global _ws_manager

    if _ws_manager is not None:
        logger.warning("WebSocket manager already initialized")
        return _ws_manager

    manager = HomeAssistantWebSocketManager()
    _ws_manager = manager

    logger.info("✅ Home Assistant WebSocket manager ready")
    return manager


def get_home_assistant_websocket() -> Optional[HomeAssistantWebSocketManager]:
    """Get singleton WebSocket manager."""
    return _ws_manager
