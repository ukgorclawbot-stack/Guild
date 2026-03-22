from typing import Dict, Any, List, Optional
from fastapi import FastAPI, Request, HTTPException, WebSocket
from loguru import logger
from core.managers import ManagerHub
from core.security.auth import AuthGate

def register_agents_routes(app: FastAPI, hub: ManagerHub, auth_gate: AuthGate):
    def _get_agent_gateway():
        gateway = hub.agent_gateway
        if gateway is None:
            raise HTTPException(status_code=503, detail="Agent gateway disabled")
        return gateway

    @app.get("/agents")
    async def list_agents():
        try:
            if not hub.collaboration:
                return []
            agents = hub.collaboration.get_active_agents()
            # Add reputation data
            for a in agents:
                a["reputation"] = hub.collaboration.get_agent_reputation(
                    a["agent_name"]
                )
            return agents
        except Exception as e:
            logger.error(f"Web: Failed to list agents: {e}")
            raise HTTPException(status_code=500, detail="Failed to retrieve agents")

    @app.get("/agents/gateway")
    async def agent_gateway_status(request: Request):
        auth_gate.require_scope(request, "agents:read")
        gateway = _get_agent_gateway()
        return gateway.get_status()

    @app.post("/agents/checkin")
    async def agent_checkin(request: Request):
        auth_gate.require_scope(request, "agents:write")
        if not hub.config.agent_http_enabled:
            raise HTTPException(status_code=503, detail="HTTP transport disabled")
        gateway = _get_agent_gateway()
        body = await request.json()
        agent_name = body.get("agent_name") or body.get("agent_id")
        if not agent_name:
            raise HTTPException(status_code=400, detail="agent_name is required")
        session_id = gateway.check_in(
            agent_name,
            capabilities=body.get("capabilities"),
            agent_version=body.get("agent_version"),
        )
        return {"ok": True, "session_id": session_id}

    @app.post("/agents/heartbeat")
    async def agent_heartbeat(request: Request):
        auth_gate.require_scope(request, "agents:write")
        if not hub.config.agent_http_enabled:
            raise HTTPException(status_code=503, detail="HTTP transport disabled")
        gateway = _get_agent_gateway()
        body = await request.json()
        session_id = body.get("session_id")
        if not session_id:
            raise HTTPException(status_code=400, detail="session_id is required")
        gateway.heartbeat(session_id)
        return {"ok": True}

    @app.post("/agents/{agent_id}/messages")
    async def agent_message(agent_id: str, request: Request):
        auth_gate.require_scope(request, "agents:write")
        if not hub.config.agent_http_enabled:
            raise HTTPException(status_code=503, detail="HTTP transport disabled")
        gateway = _get_agent_gateway()
        body = await request.json()
        envelope = await gateway.receive_from_agent(
            body, transport="http", agent_id=agent_id
        )
        return {"ok": True, "message": envelope.to_dict()}

    @app.get("/agents/{agent_id}/messages")
    async def agent_poll_messages(agent_id: str, request: Request, limit: int = 20):
        auth_gate.require_scope(request, "agents:read")
        if not hub.config.agent_http_enabled:
            raise HTTPException(status_code=503, detail="HTTP transport disabled")
        gateway = _get_agent_gateway()
        messages = await gateway.poll_outbound(agent_id, limit=limit)
        return {"messages": messages}

    @app.post("/agents/{agent_id}/deliver")
    async def agent_deliver(agent_id: str, request: Request):
        auth_gate.require_scope(request, "agents:write")
        gateway = _get_agent_gateway()
        body = await request.json()
        payload = body.get("payload") or {}
        message_type = body.get("message_type") or body.get("type") or "message"
        transports = body.get("transports")
        metadata = body.get("metadata")
        envelope = await gateway.send_to_agent(
            agent_id,
            payload,
            message_type=message_type,
            transports=transports,
            metadata=metadata,
        )
        return {"ok": True, "message": envelope.to_dict()}

    @app.get("/agents/inbound")
    async def agent_inbound_messages(request: Request, limit: int = 50):
        auth_gate.require_scope(request, "agents:read")
        gateway = _get_agent_gateway()
        messages = await gateway.drain_inbound(limit=limit)
        return {"messages": messages}

    @app.websocket("/ws/agents")
    async def agent_gateway_ws(websocket: WebSocket) -> None:
        from fastapi import WebSocketDisconnect
        import json

        if not hub.config.agent_gateway_enabled or not hub.config.agent_ws_enabled:
            await websocket.close(code=4404)
            return
        try:
            ctx = auth_gate.authenticate_websocket(websocket)
        except HTTPException:
            await websocket.close(code=4401)
            return
        if "*" not in ctx.scopes and "agents:write" not in ctx.scopes:
            await websocket.close(code=4403)
            return

        agent_id = websocket.query_params.get("agent_id")
        await websocket.accept()
        gateway = _get_agent_gateway()
        handshake_payload = None
        if not agent_id:
            try:
                raw = await websocket.receive_text()
                handshake_payload = json.loads(raw)
            except Exception:
                await websocket.close(code=4400)
                return
            agent_id = (
                handshake_payload.get("agent_id")
                or handshake_payload.get("agent_name")
                or handshake_payload.get("source")
            )
        if not agent_id:
            await websocket.close(code=4400)
            return

        await gateway.register_ws(agent_id, websocket)
        if handshake_payload:
            await gateway.receive_from_agent(
                {
                    "message_type": handshake_payload.get("message_type")
                    or "handshake",
                    "payload": handshake_payload.get("payload") or {},
                    "metadata": handshake_payload.get("metadata") or {},
                    "session_id": handshake_payload.get("session_id"),
                    "capabilities": handshake_payload.get("capabilities"),
                    "agent_version": handshake_payload.get("agent_version"),
                    "source": agent_id,
                },
                transport="ws",
                agent_id=agent_id,
            )
        await websocket.send_text(
            json.dumps({"ok": True, "agent_id": agent_id, "transport": "ws"})
        )
        try:
            while True:
                raw = await websocket.receive_text()
                try:
                    data = json.loads(raw)
                except json.JSONDecodeError:
                    await websocket.send_text(
                        json.dumps({"ok": False, "error": "invalid_json"})
                    )
                    continue
                await gateway.receive_from_agent(
                    data, transport="ws", agent_id=agent_id
                )
        except WebSocketDisconnect:
            gateway.unregister_ws(agent_id)
        except Exception as e:
            logger.error(f"Agent WS error: {e}")
            gateway.unregister_ws(agent_id)

