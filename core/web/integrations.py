import os
import asyncio
from typing import Dict, Any, List, Optional
from pathlib import Path
import httpx
from fastapi import FastAPI, Request, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from loguru import logger
import uuid
from core.managers import ManagerHub

def register_integrations_routes(app: FastAPI, hub: ManagerHub):
    def _local_agent_base(payload: Optional[Dict[str, Any]] = None) -> str:
        payload = payload or {}
        host = payload.get("local_agent_host") or os.getenv(
            "AAS_LOCAL_AGENT_HOST", "127.0.0.1"
        )
        port = payload.get("local_agent_port") or os.getenv(
            "AAS_LOCAL_AGENT_PORT", "8031"
        )
        return f"http://{host}:{port}"

    def _local_agent_token(payload: Optional[Dict[str, Any]] = None) -> Optional[str]:
        payload = payload or {}
        return payload.get("local_agent_token") or os.getenv("AAS_LOCAL_AGENT_TOKEN")

    def _strip_local_agent_fields(payload: Dict[str, Any]) -> Dict[str, Any]:
        reserved = {
            "via",
            "local_agent_host",
            "local_agent_port",
            "local_agent_token",
        }
        return {key: value for key, value in payload.items() if key not in reserved}

    async def _iter_local_agent_stream(path: str, payload: Dict[str, Any]):
        body = _strip_local_agent_fields(payload)
        body["stream"] = True
        base = _local_agent_base(payload)
        token = _local_agent_token(payload)
        headers = {"Accept": "text/event-stream", "Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream(
                "POST", f"{base}{path}", json=body, headers=headers
            ) as response:
                response.raise_for_status()
                async for chunk in response.aiter_bytes():
                    if chunk:
                        yield chunk

    async def _local_agent_post_json(
        path: str, payload: Dict[str, Any], timeout_s: float = 60.0
    ) -> Dict[str, Any]:
        body = _strip_local_agent_fields(payload)
        base = _local_agent_base(payload)
        token = _local_agent_token(payload)
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        async with httpx.AsyncClient(timeout=timeout_s) as client:
            res = await client.post(f"{base}{path}", json=body, headers=headers)
            res.raise_for_status()
            if not res.content:
                return {}
            return res.json()

    def _docker_cli_cmd(args: List[str]) -> List[str]:
        script = Path.cwd() / "scripts" / "docker.sh"
        if script.exists():
            return ["bash", str(script), *args]
        return ["docker", *args]

    def _stream_local_agent(path: str, payload: Dict[str, Any]) -> StreamingResponse:
        return StreamingResponse(
            _iter_local_agent_stream(path, payload), media_type="text/event-stream"
        )

    async def _invoke_integration(
        capability: str,
        payload: Optional[Dict[str, Any]] = None,
        provider: Optional[str] = None,
    ) -> Dict[str, Any]:
        try:
            result = await hub.capability_router.invoke(
                capability, args=payload or {}, provider=provider
            )
            return {"ok": True, "result": result}
        except Exception as exc:
            logger.error(f"Web: Integration invoke failed for {capability}: {exc}")
            raise HTTPException(status_code=500, detail=str(exc))

    @app.get("/integrations/lmstudio/status")
    async def integration_lmstudio_status(
        provider: str | None = None,
        local_agent_host: str | None = None,
        local_agent_port: int | None = None,
        local_agent_token: str | None = None,
    ):
        payload = {
            "local_agent_host": local_agent_host,
            "local_agent_port": local_agent_port,
            "local_agent_token": local_agent_token,
        }
        payload = {k: v for k, v in payload.items() if v is not None}
        return await _invoke_integration("lmstudio.status", payload, provider)

    @app.get("/integrations/lmstudio/models")
    async def integration_lmstudio_models(
        provider: str | None = None,
        via: str | None = None,
        local_agent_host: str | None = None,
        local_agent_port: int | None = None,
        local_agent_token: str | None = None,
    ):
        payload = {
            "via": via,
            "local_agent_host": local_agent_host,
            "local_agent_port": local_agent_port,
            "local_agent_token": local_agent_token,
        }
        payload = {k: v for k, v in payload.items() if v is not None}
        return await _invoke_integration("lmstudio.models", payload, provider)

    @app.get("/integrations/lmstudio/models/download/status")
    async def integration_lmstudio_download_status(
        provider: str | None = None,
        via: str | None = None,
        local_agent_host: str | None = None,
        local_agent_port: int | None = None,
        local_agent_token: str | None = None,
    ):
        payload = {
            "via": via,
            "local_agent_host": local_agent_host,
            "local_agent_port": local_agent_port,
            "local_agent_token": local_agent_token,
        }
        payload = {k: v for k, v in payload.items() if v is not None}
        return await _invoke_integration(
            "lmstudio.models.download.status", payload, provider
        )

    @app.post("/integrations/lmstudio/models/{action}")
    async def integration_lmstudio_model_action(action: str, request: Request):
        body = await request.json()
        action = action.strip().lower()
        if action not in {"load", "unload", "download"}:
            raise HTTPException(status_code=400, detail="invalid lmstudio action")
        return await _invoke_integration(f"lmstudio.models.{action}", body)

    @app.post("/integrations/lmstudio/chat")
    async def integration_lmstudio_chat(request: Request):
        body = await request.json()
        return await _invoke_integration("lmstudio.chat", body)

    @app.post("/integrations/lmstudio/openai/responses")
    async def integration_lmstudio_openai_responses(request: Request):
        body = await request.json()
        return await _invoke_integration("lmstudio.openai.responses", body)

    @app.post("/integrations/lmstudio/anthropic/messages")
    async def integration_lmstudio_anthropic_messages(request: Request):
        body = await request.json()
        return await _invoke_integration("lmstudio.anthropic.messages", body)

    @app.post("/integrations/lmstudio/proxy")
    async def integration_lmstudio_proxy(request: Request):
        body = await request.json()
        return await _invoke_integration("lmstudio.proxy", body)

    @app.post("/integrations/lmstudio/openai/responses/stream")
    async def integration_lmstudio_openai_stream(request: Request):
        body = await request.json()
        return _stream_local_agent("/lmstudio/openai/responses", body)

    @app.post("/integrations/lmstudio/proxy/stream")
    async def integration_lmstudio_proxy_stream(request: Request):
        body = await request.json()
        return _stream_local_agent("/lmstudio/proxy", body)

    async def _ws_stream_local_agent(
        websocket: WebSocket, request_id: str, path: str, payload: Dict[str, Any]
    ) -> None:
        try:
            async for chunk in _iter_local_agent_stream(path, payload):
                text = chunk.decode("utf-8", errors="ignore")
                if text:
                    await websocket.send_json(
                        {"type": "stream", "id": request_id, "data": text}
                    )
            await websocket.send_json({"type": "done", "id": request_id})
        except Exception as exc:
            await websocket.send_json(
                {"type": "error", "id": request_id, "error": str(exc)}
            )

    async def _ws_json_local_agent(
        websocket: WebSocket, request_id: str, path: str, payload: Dict[str, Any]
    ) -> None:
        try:
            data = await _local_agent_post_json(path, payload)
            await websocket.send_json(
                {"type": "response", "id": request_id, "data": data}
            )
        except Exception as exc:
            await websocket.send_json(
                {"type": "error", "id": request_id, "error": str(exc)}
            )

    @app.websocket("/integrations/lmstudio/ws")
    async def integration_lmstudio_ws(websocket: WebSocket) -> None:
        await websocket.accept()
        try:
            while True:
                message = await websocket.receive_json()
                req_type = message.get("type")
                request_id = message.get("id") or uuid.uuid4().hex
                payload = message.get("payload") or {}
                stream = bool(message.get("stream") or payload.get("stream"))

                if req_type == "ping":
                    await websocket.send_json({"type": "pong", "id": request_id})
                    continue
                if req_type in {"openai_chat", "openai-chat"}:
                    if stream:
                        await _ws_stream_local_agent(
                            websocket,
                            request_id,
                            "/lmstudio/openai/chat-completions",
                            payload,
                        )
                    else:
                        await _ws_json_local_agent(
                            websocket,
                            request_id,
                            "/lmstudio/openai/chat-completions",
                            payload,
                        )
                    continue
                if req_type in {"openai_responses", "openai-responses"}:
                    if stream:
                        await _ws_stream_local_agent(
                            websocket,
                            request_id,
                            "/lmstudio/openai/responses",
                            payload,
                        )
                    else:
                        await _ws_json_local_agent(
                            websocket,
                            request_id,
                            "/lmstudio/openai/responses",
                            payload,
                        )
                    continue
                if req_type in {"anthropic_messages", "anthropic-messages"}:
                    if stream:
                        await _ws_stream_local_agent(
                            websocket,
                            request_id,
                            "/lmstudio/anthropic/messages",
                            payload,
                        )
                    else:
                        await _ws_json_local_agent(
                            websocket,
                            request_id,
                            "/lmstudio/anthropic/messages",
                            payload,
                        )
                    continue
                if req_type == "proxy":
                    if stream:
                        await _ws_stream_local_agent(
                            websocket, request_id, "/lmstudio/proxy", payload
                        )
                    else:
                        await _ws_json_local_agent(
                            websocket, request_id, "/lmstudio/proxy", payload
                        )
                    continue

                await websocket.send_json(
                    {"type": "error", "id": request_id, "error": "Unknown type"}
                )
        except WebSocketDisconnect:
            return

    @app.get("/integrations/docker/status")
    async def integration_docker_status(
        provider: str | None = None,
        via: str | None = None,
        local_agent_host: str | None = None,
        local_agent_port: int | None = None,
        local_agent_token: str | None = None,
    ):
        payload = {
            "via": via,
            "local_agent_host": local_agent_host,
            "local_agent_port": local_agent_port,
            "local_agent_token": local_agent_token,
        }
        payload = {k: v for k, v in payload.items() if v is not None}
        return await _invoke_integration("docker.status", payload, provider)

    @app.get("/integrations/docker/ps")
    async def integration_docker_ps(
        provider: str | None = None,
        via: str | None = None,
        all: bool = False,
        local_agent_host: str | None = None,
        local_agent_port: int | None = None,
        local_agent_token: str | None = None,
    ):
        payload = {
            "all": all,
            "via": via,
            "local_agent_host": local_agent_host,
            "local_agent_port": local_agent_port,
            "local_agent_token": local_agent_token,
        }
        payload = {k: v for k, v in payload.items() if v is not None}
        return await _invoke_integration("docker.ps", payload, provider)

    @app.get("/integrations/docker/images")
    async def integration_docker_images(
        provider: str | None = None,
        via: str | None = None,
        all: bool = False,
        local_agent_host: str | None = None,
        local_agent_port: int | None = None,
        local_agent_token: str | None = None,
    ):
        payload = {
            "all": all,
            "via": via,
            "local_agent_host": local_agent_host,
            "local_agent_port": local_agent_port,
            "local_agent_token": local_agent_token,
        }
        payload = {k: v for k, v in payload.items() if v is not None}
        return await _invoke_integration("docker.images", payload, provider)

    @app.get("/integrations/docker/stats")
    async def integration_docker_stats(
        provider: str | None = None,
        via: str | None = None,
        all: bool = False,
        local_agent_host: str | None = None,
        local_agent_port: int | None = None,
        local_agent_token: str | None = None,
    ):
        payload = {
            "all": all,
            "via": via,
            "local_agent_host": local_agent_host,
            "local_agent_port": local_agent_port,
            "local_agent_token": local_agent_token,
        }
        payload = {k: v for k, v in payload.items() if v is not None}
        return await _invoke_integration("docker.stats", payload, provider)

    @app.post("/integrations/docker/logs")
    async def integration_docker_logs(request: Request):
        body = await request.json()
        return await _invoke_integration("docker.logs", body)

    @app.get("/integrations/docker/logs/stream")
    async def integration_docker_logs_stream(
        container: str,
        tail: int | None = 200,
        since: str | None = None,
        timestamps: bool = False,
        via: str | None = None,
    ):
        from fastapi.responses import StreamingResponse
        import asyncio
        from asyncio.subprocess import PIPE

        if via and via == "local_agent":
            raise HTTPException(
                status_code=400, detail="streaming not supported via local_agent"
            )
        if not container:
            raise HTTPException(status_code=400, detail="container required")

        args = ["logs", "-f"]
        if timestamps:
            args.append("--timestamps")
        if tail is not None:
            args.extend(["--tail", str(tail)])
        if since:
            args.extend(["--since", str(since)])
        args.append(container)
        cmd = _docker_cli_cmd(args)

        async def iter_logs():
            try:
                proc = await asyncio.create_subprocess_exec(
                    *cmd, stdout=PIPE, stderr=PIPE
                )
            except FileNotFoundError:
                yield b"event: error\ndata: docker_cli_not_found\n\n"
                return
            try:
                while True:
                    line = await proc.stdout.readline()
                    if not line:
                        break
                    text = line.decode("utf-8", errors="ignore").rstrip("\r\n")
                    if text:
                        yield f"data: {text}\n\n".encode("utf-8")
                stderr = await proc.stderr.read()
                if stderr:
                    detail = stderr.decode("utf-8", errors="ignore")
                    if detail:
                        yield f"event: error\ndata: {detail}\n\n".encode("utf-8")
            except asyncio.CancelledError:
                pass
            finally:
                if proc.returncode is None:
                    import contextlib
                    with contextlib.suppress(Exception):
                        proc.terminate()
                        await proc.wait()

        return StreamingResponse(iter_logs(), media_type="text/event-stream")

    @app.post("/integrations/docker/inspect")
    async def integration_docker_inspect(request: Request):
        body = await request.json()
        return await _invoke_integration("docker.inspect", body)

    @app.post("/integrations/docker/exec")
    async def integration_docker_exec(request: Request):
        body = await request.json()
        return await _invoke_integration("docker.exec", body)

    @app.post("/integrations/docker/compose/{action}")
    async def integration_docker_compose(action: str, request: Request):
        body = await request.json()
        action = action.strip().lower()
        if action not in {"up", "down", "ps", "logs", "build", "pull"}:
            raise HTTPException(status_code=400, detail="invalid compose action")
        capability = f"docker.compose.{action}"
        return await _invoke_integration(capability, body)
