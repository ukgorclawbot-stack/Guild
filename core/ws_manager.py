import json
import os
import uuid
from typing import Any, Dict, Optional, Set
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from loguru import logger
from core.manager_health_protocol import (
    LifecycleStateMixin,
    StatusPayloadBuilder,
    HealthCheckResult,
    HealthStatus,
    LifecycleState,
)


class WebSocketManager(LifecycleStateMixin):
    """
    Manages WebSocket connections for real-time event streaming.
    """

    def __init__(self) -> None:
        LifecycleStateMixin.__init__(self)
        self._transition_state(LifecycleState.STARTING)
        self.active_connections: Set[WebSocket] = set()
        self._transition_state(LifecycleState.RUNNING)

    @property
    def lifecycle_state(self) -> LifecycleState:
        return self.get_lifecycle_state()

    def get_status(self) -> Dict[str, Any]:
        """Return current status payload."""
        connection_count = len(self.active_connections)
        health_status = HealthStatus.HEALTHY if connection_count >= 0 else HealthStatus.UNHEALTHY
        payload = (
            StatusPayloadBuilder(service_name="WebSocketManager")
            .with_lifecycle_state(self.get_lifecycle_state())
            .with_health_status(health_status)
            .with_metric("active_connections", connection_count)
            .with_metric("connection_count", connection_count)
            .build()
        )
        payload["type"] = "WebSocketManager"
        payload["version"] = "1.0.0"
        return payload

    def health_check(self) -> HealthCheckResult:
        """Perform health check."""
        connection_count = len(self.active_connections)
        checks = {
            "manager_initialized": True,
            "connection_set_accessible": True,
        }
        is_healthy = all(checks.values())
        return HealthCheckResult(
            status=HealthStatus.HEALTHY if is_healthy else HealthStatus.UNHEALTHY,
            is_healthy=is_healthy,
            message=f"WebSocketManager healthy with {connection_count} active connection(s)",
            checks=checks,
        )

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.add(websocket)
        logger.info(
            f"WebSocket client connected. Total: {len(self.active_connections)}"
        )

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            logger.info(
                f"WebSocket client disconnected. Total: {len(self.active_connections)}"
            )

    async def broadcast(self, message: Dict[str, Any]) -> None:
        """
        Broadcast a message to all connected clients.
        Automatically adds a timestamp if not present.
        """
        if not self.active_connections:
            return

        if "timestamp" not in message:
            from datetime import datetime

            message["timestamp"] = datetime.now().isoformat()
        if "trace_id" not in message:
            message["trace_id"] = str(uuid.uuid4())
        if "correlation_id" not in message:
            message["correlation_id"] = None
        if "event_type" in message:
            logger.debug(
                f"WS event {message['event_type']} trace_id={message['trace_id']}"
            )

        message_str = json.dumps(message)
        disconnected: Set[WebSocket] = set()

        for connection in self.active_connections:
            try:
                await connection.send_text(message_str)
            except Exception:
                disconnected.add(connection)

        for conn in disconnected:
            self.disconnect(conn)


# Global manager instance
manager = WebSocketManager()


def setup_websocket_routes(app: FastAPI) -> None:
    """Register WebSocket endpoints on the provided FastAPI app."""

    async def endpoint(websocket: WebSocket) -> None:
        auth_token = os.getenv("AAS_API_TOKEN")
        if auth_token:
            provided = websocket.headers.get("x-aas-token")
            if not provided:
                auth_header = websocket.headers.get("authorization", "")
                if auth_header.lower().startswith("bearer "):
                    provided = auth_header.split(" ", 1)[1]
            if not provided:
                try:
                    provided = websocket.query_params.get("token")
                except Exception:
                    provided = None
            if provided != auth_token:
                await websocket.close(code=4401)
                return

        await manager.connect(websocket)
        try:
            while True:
                data = await websocket.receive_text()
                await websocket.send_text(f"Message received: {data}")
        except WebSocketDisconnect:
            manager.disconnect(websocket)
        except Exception as e:
            logger.error(f"WebSocket error: {e}")
            manager.disconnect(websocket)

    # Primary events socket
    app.websocket("/ws/events")(endpoint)
    # Alias for simpler clients
    app.websocket("/ws")(endpoint)
