"""CLI for local agent host."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, Optional

import aiohttp
import uvicorn

from .server import DEFAULT_HOST, DEFAULT_PORT, create_app, load_config

DEFAULT_HOST_ENV = os.getenv("AAS_LOCAL_AGENT_HOST", DEFAULT_HOST)
DEFAULT_PORT_ENV = int(os.getenv("AAS_LOCAL_AGENT_PORT", str(DEFAULT_PORT)))


def _token_from_args_or_env(token: Optional[str]) -> Optional[str]:
    if token:
        return token
    env_token = os.getenv("AAS_LOCAL_AGENT_TOKEN")
    if env_token:
        return env_token
    return None


def _ensure_token(token: Optional[str]) -> Optional[str]:
    if token:
        return token
    env_token = os.getenv("AAS_LOCAL_AGENT_TOKEN")
    if env_token:
        return env_token
    try:
        return input("Enter AAS_LOCAL_AGENT_TOKEN: ").strip() or None
    except EOFError:
        return None


def _auth_headers(token: Optional[str]) -> Dict[str, str]:
    if not token:
        return {}
    return {"Authorization": f"Bearer {token}"}


def _base_url(host: str, port: int) -> str:
    return f"http://{host}:{port}"


def _ws_url(base_url: str) -> str:
    if base_url.startswith("https://"):
        ws = "wss://" + base_url[len("https://") :]
    elif base_url.startswith("http://"):
        ws = "ws://" + base_url[len("http://") :]
    else:
        ws = "ws://" + base_url
    return ws.rstrip("/") + "/ws"


def _parse_json_arg(value: Optional[str], label: str) -> Optional[Dict[str, Any]]:
    if value is None:
        return None
    try:
        return json.loads(value)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON for {label}: {exc}") from exc


async def _simple_get(base_url: str, token: Optional[str], path: str) -> Dict[str, Any]:
    async with aiohttp.ClientSession() as session:
        async with session.get(
            f"{base_url}{path}", headers=_auth_headers(token)
        ) as resp:
            resp.raise_for_status()
            return await resp.json()


async def _simple_get_params(
    base_url: str,
    token: Optional[str],
    path: str,
    params: Dict[str, Any],
) -> Dict[str, Any]:
    async with aiohttp.ClientSession() as session:
        async with session.get(
            f"{base_url}{path}",
            params=params,
            headers=_auth_headers(token),
        ) as resp:
            resp.raise_for_status()
            return await resp.json()


async def _simple_post(
    base_url: str, token: Optional[str], path: str, payload: Dict[str, Any]
) -> Dict[str, Any]:
    async with aiohttp.ClientSession() as session:
        async with session.post(
            f"{base_url}{path}", json=payload, headers=_auth_headers(token)
        ) as resp:
            resp.raise_for_status()
            return await resp.json()


async def _simple_post_stream(
    base_url: str, token: Optional[str], path: str, payload: Dict[str, Any]
) -> None:
    async with aiohttp.ClientSession() as session:
        async with session.post(
            f"{base_url}{path}", json=payload, headers=_auth_headers(token)
        ) as resp:
            resp.raise_for_status()
            async for chunk in resp.content.iter_any():
                if chunk:
                    sys.stdout.write(chunk.decode("utf-8", errors="ignore"))
                    sys.stdout.flush()


def _parse_csv(value: Optional[str]) -> Optional[list[str]]:
    if value is None:
        return None
    value = value.strip()
    if not value:
        return []
    return [v.strip() for v in value.split(",") if v.strip()]


def _parse_json_list_arg(value: Optional[str], label: str) -> Optional[list[Any]]:
    if value is None:
        return None
    try:
        payload = json.loads(value)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON for {label}: {exc}") from exc
    if not isinstance(payload, list):
        raise SystemExit(f"{label} must be a JSON list")
    return payload


def _safe_id(text: str) -> str:
    cleaned = "".join(
        ch if ch.isalnum() or ch in {".", "_", "-"} else "-" for ch in text
    )
    cleaned = cleaned.strip("-._")
    return cleaned or "id"


async def _simple_proxy_stream(
    url: str,
    token: Optional[str],
    payload: Optional[Dict[str, Any]] = None,
    params: Optional[Dict[str, Any]] = None,
    method: str = "POST",
) -> None:
    async with aiohttp.ClientSession() as session:
        async with session.request(
            method,
            url,
            json=payload,
            params=params,
            headers=_auth_headers(token),
        ) as resp:
            resp.raise_for_status()
            async for chunk in resp.content.iter_any():
                if chunk:
                    sys.stdout.write(chunk.decode("utf-8", errors="ignore"))
                    sys.stdout.flush()


async def _ws_request(
    base_url: str, token: Optional[str], payload: Dict[str, Any], stream: bool
) -> Any:
    ws_url = _ws_url(base_url)
    async with aiohttp.ClientSession() as session:
        async with session.ws_connect(ws_url, headers=_auth_headers(token)) as ws:
            await ws.send_json(payload)
            if stream:
                async for msg in ws:
                    if msg.type == aiohttp.WSMsgType.TEXT:
                        data = json.loads(msg.data)
                        msg_type = data.get("type")
                        if msg_type == "stream":
                            sys.stdout.write(data.get("data", ""))
                            sys.stdout.flush()
                        elif msg_type == "done":
                            break
                        elif msg_type == "response":
                            print_json(data.get("data"))
                            break
                        elif msg_type == "error":
                            raise RuntimeError(data.get("error") or "WebSocket error")
                    elif msg.type in {aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.ERROR}:
                        break
                return None
            while True:
                msg = await ws.receive()
                if msg.type == aiohttp.WSMsgType.TEXT:
                    data = json.loads(msg.data)
                    msg_type = data.get("type")
                    if msg_type == "response":
                        return data.get("data")
                    if msg_type == "error":
                        raise RuntimeError(data.get("error") or "WebSocket error")
                if msg.type in {aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.ERROR}:
                    raise RuntimeError("WebSocket closed before response")


def _cmd_serve(args: argparse.Namespace) -> None:
    config = load_config()
    host = args.host or config.host or DEFAULT_HOST
    port = args.port or config.port or DEFAULT_PORT
    uvicorn.run(create_app(), host=host, port=port)


def _cmd_info(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    data = asyncio.run(_simple_get(base_url, token, "/system/info"))
    print_json(data)


def _cmd_tunnel_start(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    if args.ws:
        payload = {"type": "tunnel_start", "provider": args.provider}
        if args.funnel is not None:
            payload["funnel"] = args.funnel
        data = asyncio.run(_ws_request(base_url, token, payload, stream=False))
        print_json(data)
        return
    payload = {"provider": args.provider}
    if args.funnel is not None:
        payload["funnel"] = args.funnel
    data = asyncio.run(_simple_post(base_url, token, "/tunnel/start", payload))
    print_json(data)


def _cmd_tunnel_stop(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    if args.ws:
        payload = {"type": "tunnel_stop"}
        data = asyncio.run(_ws_request(base_url, token, payload, stream=False))
        print_json(data)
        return
    data = asyncio.run(_simple_post(base_url, token, "/tunnel/stop", {}))
    print_json(data)


def _cmd_access_methods(args: argparse.Namespace) -> None:
    host = args.host or DEFAULT_HOST_ENV
    port = args.port or DEFAULT_PORT_ENV
    base_url = _base_url(host, port)
    methods = {
        "localhost": {
            "http": base_url,
            "ws": _ws_url(base_url),
            "note": "Same-machine only",
        },
        "ngrok": {
            "cmd": "python -m plugins.local_agent_host.cli tunnel-start --provider ngrok",
            "note": "Requires ngrok auth; yields public URL",
        },
        "tailscale": {
            "cmd": "python -m plugins.local_agent_host.cli tunnel-start --provider tailscale",
            "note": "Requires Tailscale Funnel enabled",
        },
        "reverse_proxy": {
            "note": "Use Caddy/Nginx/Cloudflare Tunnel -> http://127.0.0.1:8031",
        },
    }
    print_json({"methods": methods})


def _cmd_tunnel_list(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    data = asyncio.run(_simple_get(base_url, token, "/tunnel/status"))
    active = []
    if data:
        public_url = data.get("public_url") or data.get("url")
        if public_url:
            active.append({"provider": data.get("provider"), "public_url": public_url})
    print_json({"active": active, "raw": data})


def _cmd_tunnel_status(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    if args.ws:
        payload = {"type": "tunnel_status"}
        data = asyncio.run(_ws_request(base_url, token, payload, stream=False))
        print_json(data)
        return
    data = asyncio.run(_simple_get(base_url, token, "/tunnel/status"))
    print_json(data)


def _cmd_queue_enqueue(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    payload = {
        "command": args.command,
        "timeout_sec": args.timeout,
        "task_id": args.task_id,
    }
    data = asyncio.run(_simple_post(base_url, token, "/queue/enqueue", payload))
    print_json(data)


def _cmd_queue_status(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    data = asyncio.run(_simple_get(base_url, token, "/queue/status"))
    print_json(data)


def _cmd_shell(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    payload = {"command": args.command, "timeout_sec": args.timeout}
    if args.ws:
        ws_payload = {
            "type": "tool",
            "command": args.command,
            "timeout_sec": args.timeout,
        }
        data = asyncio.run(_ws_request(base_url, token, ws_payload, stream=False))
        print_json(data)
        return
    data = asyncio.run(_simple_post(base_url, token, "/tool", payload))
    print_json(data)


def _cmd_chat(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    payload = _parse_json_arg(args.payload, "payload") if args.payload else None
    if payload is None:
        if not args.message:
            raise SystemExit("chat requires a message or --payload JSON")
        payload = {"message": args.message}
        if args.system:
            payload["system"] = args.system
        if args.model:
            payload["model"] = args.model
    if args.stream:
        payload["stream"] = True
    if args.ws:
        ws_payload = {"type": "chat", "payload": payload}
        asyncio.run(_ws_request(base_url, token, ws_payload, stream=args.stream))
        return
    if args.stream:
        asyncio.run(_simple_post_stream(base_url, token, "/chat", payload))
        return
    data = asyncio.run(_simple_post(base_url, token, "/chat", payload))
    print_json(data)


def _cmd_openai_responses(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    payload = _parse_json_arg(args.payload, "payload") or {}
    if args.stream and "stream" not in payload:
        payload["stream"] = True
    if args.ws:
        ws_payload = {"type": "openai_responses", "payload": payload}
        asyncio.run(
            _ws_request(
                base_url, token, ws_payload, stream=payload.get("stream", False)
            )
        )
        return
    if payload.get("stream"):
        asyncio.run(
            _simple_post_stream(base_url, token, "/lmstudio/openai/responses", payload)
        )
        return
    data = asyncio.run(
        _simple_post(base_url, token, "/lmstudio/openai/responses", payload)
    )
    print_json(data)


def _cmd_openai_chat(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    payload = _parse_json_arg(args.payload, "payload") or {}
    if args.stream and "stream" not in payload:
        payload["stream"] = True
    if args.ws:
        ws_payload = {"type": "openai_chat", "payload": payload}
        asyncio.run(
            _ws_request(
                base_url, token, ws_payload, stream=payload.get("stream", False)
            )
        )
        return
    if payload.get("stream"):
        asyncio.run(
            _simple_post_stream(
                base_url, token, "/lmstudio/openai/chat-completions", payload
            )
        )
        return
    data = asyncio.run(
        _simple_post(base_url, token, "/lmstudio/openai/chat-completions", payload)
    )
    print_json(data)


def _cmd_anthropic_messages(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    payload = _parse_json_arg(args.payload, "payload") or {}
    if args.stream and "stream" not in payload:
        payload["stream"] = True
    if args.ws:
        ws_payload = {"type": "anthropic_messages", "payload": payload}
        asyncio.run(
            _ws_request(
                base_url, token, ws_payload, stream=payload.get("stream", False)
            )
        )
        return
    if payload.get("stream"):
        asyncio.run(
            _simple_post_stream(
                base_url, token, "/lmstudio/anthropic/messages", payload
            )
        )
        return
    data = asyncio.run(
        _simple_post(base_url, token, "/lmstudio/anthropic/messages", payload)
    )
    print_json(data)


def _cmd_proxy(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    params = _parse_json_arg(args.params, "params") if args.params else None
    json_body = _parse_json_arg(args.json, "json") if args.json else None
    if args.ws:
        payload = {
            "type": "proxy",
            "payload": {
                "path": args.path,
                "method": args.method,
                "params": params,
                "json": json_body,
                "headers": None,
                "stream": args.stream,
                "base_url": args.base_url,
            },
        }
        asyncio.run(_ws_request(base_url, token, payload, stream=args.stream))
        return
    req_payload = {
        "path": args.path,
        "method": args.method,
        "params": params,
        "json": json_body,
        "headers": None,
        "stream": args.stream,
        "base_url": args.base_url,
    }
    if args.stream:
        url = f"{base_url}/lmstudio/proxy"
        asyncio.run(_simple_proxy_stream(url, token, payload=req_payload))
        return
    data = asyncio.run(_simple_post(base_url, token, "/lmstudio/proxy", req_payload))
    print_json(data)


def _cmd_inference_active(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    data = asyncio.run(_simple_get(base_url, token, "/inference/active"))
    print_json(data)


def _cmd_inference_clear(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    data = asyncio.run(
        _simple_post(base_url, token, "/inference/active/clear", {"clear": True})
    )
    print_json(data)


def _cmd_inference_capabilities(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    data = asyncio.run(_simple_get(base_url, token, "/inference/capabilities"))
    print_json(data)


def _cmd_inference_backends(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    data = asyncio.run(_simple_get(base_url, token, "/inference/backend/list"))
    print_json(data)


def _cmd_inference_activate(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    data = asyncio.run(
        _simple_post(
            base_url,
            token,
            "/inference/backend/activate",
            {"backendId": args.backend_id},
        )
    )
    print_json(data)


def _cmd_inference_stop(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    data = asyncio.run(
        _simple_post(
            base_url,
            token,
            "/inference/backend/stop",
            {
                "backendId": args.backend_id,
                "clearActiveIfMatches": bool(args.clear_active),
            },
        )
    )
    print_json(data)


def _cmd_inference_remove(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    data = asyncio.run(
        _simple_post(
            base_url,
            token,
            "/inference/backend/remove",
            {
                "backendId": args.backend_id,
                "clearActiveIfMatches": bool(args.clear_active),
            },
        )
    )
    print_json(data)


def _cmd_runtime_logs(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    path = f"/runtime/unit/logs/{args.unit_id}"
    params = {"which": args.which, "max_bytes": int(args.max_bytes)}
    data = asyncio.run(_simple_get_params(base_url, token, path, params))
    print_json(data)


def _cmd_runtime_units(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    data = asyncio.run(_simple_get(base_url, token, "/runtime/unit/list"))
    print_json(data)


def _cmd_inference_logs(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    path = f"/inference/backend/logs/{args.backend_id}"
    params = {"which": args.which, "max_bytes": int(args.max_bytes)}
    data = asyncio.run(_simple_get_params(base_url, token, path, params))
    print_json(data)


def _cmd_inference_models_list(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    payload: Dict[str, Any] = {
        "maxDepth": int(args.max_depth),
        "maxEntries": int(args.max_entries),
    }
    roots = _parse_csv(args.roots)
    if roots is not None:
        payload["roots"] = roots
    exts = _parse_csv(args.extensions)
    if exts is not None:
        payload["extensions"] = exts
    data = asyncio.run(_simple_post(base_url, token, "/inference/models/list", payload))
    print_json(data)


def _cmd_inference_models_recommend(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    payload: Dict[str, Any] = {
        "purpose": args.purpose,
        "prefer": args.prefer,
        "maxDepth": int(args.max_depth),
        "maxEntries": int(args.max_entries),
    }
    if args.max_size_gb is not None:
        payload["maxSizeGb"] = float(args.max_size_gb)
    roots = _parse_csv(args.roots)
    if roots is not None:
        payload["roots"] = roots
    exts = _parse_csv(args.extensions)
    if exts is not None:
        payload["extensions"] = exts
    data = asyncio.run(
        _simple_post(base_url, token, "/inference/models/recommend", payload)
    )
    print_json(data)


def _bootstrap_plan_from_recommendations(
    recommend_result: Dict[str, Any],
    *,
    apply: bool,
    purpose: str,
    wait_ready_sec: int,
    set_active_chat: bool,
    set_active_embeddings: bool,
    auto_port: bool,
    chat_port: Optional[int],
    embeddings_port: Optional[int],
    backend_type_override: Optional[str],
) -> list[Dict[str, Any]]:
    recs = recommend_result.get("recommendations") or []
    if not isinstance(recs, list):
        return []

    purpose = (purpose or "both").strip().lower()
    want_chat = purpose in {"chat", "both"}
    want_emb = purpose in {"embeddings", "both"}

    emb: list[Dict[str, Any]] = []
    chat: list[Dict[str, Any]] = []

    for rec in recs:
        if not isinstance(rec, dict):
            continue
        rec_purpose = str(rec.get("purpose") or "").strip().lower()
        if rec_purpose == "chat" and not want_chat:
            continue
        if rec_purpose == "embeddings" and not want_emb:
            continue

        lp = rec.get("loadPayload")
        if not isinstance(lp, dict):
            continue

        payload = dict(lp)
        payload["dryRun"] = not bool(apply)
        payload["waitReadySec"] = int(wait_ready_sec)

        if backend_type_override:
            payload["backendType"] = str(backend_type_override)

        if rec_purpose == "chat":
            payload["setActive"] = bool(set_active_chat)
            if chat_port is not None:
                payload["port"] = int(chat_port)
            elif auto_port:
                payload.pop("port", None)
            chat.append(payload)
        elif rec_purpose == "embeddings":
            payload["setActive"] = bool(set_active_embeddings)
            if embeddings_port is not None:
                payload["port"] = int(embeddings_port)
            elif auto_port:
                payload.pop("port", None)
            emb.append(payload)

    # Embeddings first, then chat.
    return emb[:1] + chat[:1]


def _cmd_inference_bootstrap(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)

    roots = _parse_csv(args.roots)
    exts = _parse_csv(args.extensions)

    bootstrap_payload: Dict[str, Any] = {
        "purpose": args.purpose,
        "prefer": args.prefer,
        "maxDepth": int(args.max_depth),
        "maxEntries": int(args.max_entries),
        "apply": bool(args.apply),
        "rollbackOnFailure": True,
        "autoPort": bool(args.auto_port),
        "waitReadySec": int(args.wait_ready_sec),
        "setActiveChat": bool(args.set_active_chat),
        "setActiveEmbeddings": bool(args.set_active_embeddings),
    }
    if args.max_size_gb is not None:
        bootstrap_payload["maxSizeGb"] = float(args.max_size_gb)
    if roots is not None:
        bootstrap_payload["roots"] = roots
    if exts is not None:
        bootstrap_payload["extensions"] = exts
    if args.backend_type:
        bootstrap_payload["backendTypeOverride"] = str(args.backend_type)
    if args.chat_port is not None:
        bootstrap_payload["chatPort"] = int(args.chat_port)
    if args.embeddings_port is not None:
        bootstrap_payload["embeddingsPort"] = int(args.embeddings_port)

    try:
        data = asyncio.run(
            _simple_post(
                base_url, token, "/inference/models/bootstrap", bootstrap_payload
            )
        )
        print_json(data)
        return
    except Exception:
        # Backward compatible fallback: older hosts may not implement /bootstrap.
        rec_payload: Dict[str, Any] = {
            "purpose": args.purpose,
            "prefer": args.prefer,
            "maxDepth": int(args.max_depth),
            "maxEntries": int(args.max_entries),
        }
        if args.max_size_gb is not None:
            rec_payload["maxSizeGb"] = float(args.max_size_gb)
        if roots is not None:
            rec_payload["roots"] = roots
        if exts is not None:
            rec_payload["extensions"] = exts

        recommend = asyncio.run(
            _simple_post(base_url, token, "/inference/models/recommend", rec_payload)
        )
        plan = _bootstrap_plan_from_recommendations(
            recommend,
            apply=bool(args.apply),
            purpose=str(args.purpose),
            wait_ready_sec=int(args.wait_ready_sec),
            set_active_chat=bool(args.set_active_chat),
            set_active_embeddings=bool(args.set_active_embeddings),
            auto_port=bool(args.auto_port),
            chat_port=args.chat_port,
            embeddings_port=args.embeddings_port,
            backend_type_override=args.backend_type,
        )

        if not args.apply:
            print_json({"recommend": recommend, "plan": plan})
            return

        results: list[Dict[str, Any]] = []
        for lp in plan:
            results.append(
                asyncio.run(_simple_post(base_url, token, "/inference/models/load", lp))
            )
        print_json({"recommend": recommend, "loads": results})


def _cmd_inference_load(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)

    headers = _parse_json_arg(args.openai_headers, "openai-headers")
    extra_args = _parse_json_list_arg(args.extra_args, "extra-args")

    payload: Dict[str, Any] = {
        "backendType": args.backend_type,
        "setActive": bool(args.set_active),
        "waitReadySec": int(args.wait_ready_sec),
        "dryRun": bool(args.dry_run),
    }
    if args.backend_id:
        payload["backendId"] = args.backend_id
    if args.model_id:
        payload["modelId"] = args.model_id
    if args.model_path:
        payload["modelPath"] = args.model_path
    roots = _parse_csv(args.model_roots)
    if roots is not None:
        payload["modelRoots"] = roots
    if args.backend_port:
        payload["port"] = int(args.backend_port)
    if args.server_bin:
        payload["serverBin"] = args.server_bin
    if headers is not None:
        payload["openaiHeaders"] = headers
    if extra_args is not None:
        payload["extraArgs"] = [str(x) for x in extra_args]

    data = asyncio.run(_simple_post(base_url, token, "/inference/models/load", payload))
    print_json(data)


def _cmd_work_packet_create(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    payload: Dict[str, Any] = {
        "packetId": args.packet_id,
        "title": args.title,
        "goal": args.goal,
        "constraints": _parse_json_list_arg(args.constraints, "constraints") or [],
        "verifyCommands": _parse_json_list_arg(args.verify, "verify") or [],
    }
    data = asyncio.run(_simple_post(base_url, token, "/work/packet/create", payload))
    print_json(data)


def _cmd_work_packet_init(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)

    verify = _parse_json_list_arg(args.verify, "verify")
    if verify is None and not args.no_default_verify:
        if os.name == "nt":
            verify = [
                'powershell -NoProfile -Command "./eng/validate-contracts.ps1"',
                '".venv/Scripts/python.exe" -m pytest -q',
            ]
        else:
            verify = ["python -m pytest -q"]

    constraints = _parse_json_list_arg(args.constraints, "constraints") or []

    # Prefer server-side init when available; fall back to create.
    init_payload: Dict[str, Any] = {
        "packetId": args.packet_id,
        "title": args.title,
        "goal": args.goal,
        "constraints": constraints,
        "preset": "repo-default" if not args.no_default_verify else "none",
        "verifyCommands": verify,
    }

    try:
        data = asyncio.run(
            _simple_post(base_url, token, "/work/packet/init", init_payload)
        )
        print_json(data)
        return
    except aiohttp.ClientResponseError as exc:
        if int(getattr(exc, "status", 0) or 0) != 404:
            raise

    payload: Dict[str, Any] = {
        "packetId": args.packet_id,
        "title": args.title or f"Work Packet: {args.packet_id}",
        "goal": args.goal,
        "constraints": constraints,
        "verifyCommands": verify or [],
    }
    data = asyncio.run(_simple_post(base_url, token, "/work/packet/create", payload))
    print_json(data)


def _cmd_work_packet_init_server(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    payload: Dict[str, Any] = {
        "packetId": args.packet_id,
        "title": args.title,
        "goal": args.goal,
        "constraints": _parse_json_list_arg(args.constraints, "constraints") or [],
        "preset": args.preset,
        "verifyCommands": _parse_json_list_arg(args.verify, "verify"),
    }
    data = asyncio.run(_simple_post(base_url, token, "/work/packet/init", payload))
    print_json(data)


def _cmd_work_packet_note(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    payload: Dict[str, Any] = {
        "packetId": args.packet_id,
        "author": args.author,
        "text": args.text,
    }
    data = asyncio.run(_simple_post(base_url, token, "/work/packet/note", payload))
    print_json(data)


def _cmd_work_packet_state(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    payload: Dict[str, Any] = {
        "packetId": args.packet_id,
        "state": args.state,
        "author": args.author,
        "note": args.note,
    }
    data = asyncio.run(_simple_post(base_url, token, "/work/packet/state", payload))
    print_json(data)


def _cmd_work_packet_get(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    data = asyncio.run(
        _simple_get(base_url, token, f"/work/packet/get/{args.packet_id}")
    )
    print_json(data)


def _cmd_work_packet_list(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    data = asyncio.run(_simple_get(base_url, token, "/work/packet/list"))
    print_json(data)


def _cmd_work_packet_presets(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    data = asyncio.run(_simple_get(base_url, token, "/work/packet/presets"))
    print_json(data)


def _cmd_work_packet_preset_get(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    data = asyncio.run(
        _simple_get(base_url, token, f"/work/packet/presets/{args.name}")
    )
    print_json(data)


def _cmd_work_packet_verify(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    payload: Dict[str, Any] = {
        "packetId": args.packet_id,
        "commands": _parse_json_list_arg(args.commands, "commands"),
        "timeoutSec": args.timeout_sec,
    }
    data = asyncio.run(_simple_post(base_url, token, "/work/packet/verify", payload))
    print_json(data)


def _cmd_work_packet_delegate_verify(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    payload: Dict[str, Any] = {
        "packetId": args.packet_id,
        "timeoutSec": args.timeout_sec,
        "note": args.note,
    }
    data = asyncio.run(
        _simple_post(base_url, token, "/work/packet/delegate/verify", payload)
    )
    print_json(data)


def _cmd_work_packet_delegate_runtime(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)

    spec: Dict[str, Any] = {
        "unitId": args.unit_id,
        "command": args.command,
        "args": _parse_json_list_arg(args.args, "args") or [],
        "cwd": args.cwd,
        "env": _parse_json_arg(args.env, "env") or {},
        "killTree": bool(args.kill_tree),
        "jobObject": bool(args.job_object),
    }

    payload: Dict[str, Any] = {
        "packetId": args.packet_id,
        "spec": spec,
        "timeoutSec": args.timeout_sec,
        "captureLogs": bool(args.capture_logs),
        "dryRun": bool(args.dry_run),
        "delegationExtensions": _parse_json_arg(
            args.delegation_extensions, "delegation-extensions"
        ),
        "note": args.note,
    }

    data = asyncio.run(
        _simple_post(base_url, token, "/work/packet/delegate/runtime", payload)
    )
    print_json(data)


def _cmd_work_packet_delegate_runtime_auto(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)

    role = (args.role or "task").strip().lower()
    safe_packet = _safe_id(args.packet_id)
    run_id = uuid.uuid4().hex[:8]
    unit_id = f"work.{role}.{safe_packet}.{run_id}"

    spec: Dict[str, Any] = {
        "unitId": unit_id,
        "command": args.command,
        "args": _parse_json_list_arg(args.args, "args") or [],
        "cwd": args.cwd,
        "env": _parse_json_arg(args.env, "env") or {},
        "killTree": bool(args.kill_tree),
        "jobObject": bool(args.job_object),
    }

    payload: Dict[str, Any] = {
        "packetId": args.packet_id,
        "spec": spec,
        "timeoutSec": args.timeout_sec,
        "captureLogs": bool(args.capture_logs),
        "dryRun": bool(args.dry_run),
        "delegationExtensions": _parse_json_arg(
            args.delegation_extensions, "delegation-extensions"
        ),
        "note": args.note,
    }

    data = asyncio.run(
        _simple_post(base_url, token, "/work/packet/delegate/runtime", payload)
    )
    print_json(data)


def _cmd_work_packet_delegate_runtime_auto_server(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)

    payload: Dict[str, Any] = {
        "packetId": args.packet_id,
        "role": args.role,
        "command": args.command,
        "args": _parse_json_list_arg(args.args, "args") or [],
        "cwd": args.cwd,
        "env": _parse_json_arg(args.env, "env") or {},
        "timeoutSec": args.timeout_sec,
        "captureLogs": bool(args.capture_logs),
        "dryRun": bool(args.dry_run),
        "killTree": bool(args.kill_tree),
        "jobObject": bool(args.job_object),
        "delegationExtensions": _parse_json_arg(
            args.delegation_extensions, "delegation-extensions"
        ),
        "note": args.note,
    }

    data = asyncio.run(
        _simple_post(base_url, token, "/work/packet/delegate/runtime-auto", payload)
    )
    print_json(data)


def _cmd_work_packet_status(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    if args.role or args.run_id:
        params: Dict[str, Any] = {}
        if args.role:
            params["role"] = args.role
        if args.run_id:
            params["runId"] = args.run_id
        data = asyncio.run(
            _simple_get_params(
                base_url,
                token,
                f"/work/packet/status/{args.packet_id}",
                params,
            )
        )
    else:
        data = asyncio.run(
            _simple_get(base_url, token, f"/work/packet/status/{args.packet_id}")
        )
    print_json(data)


def _cmd_work_packet_logs(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    params: Dict[str, Any] = {
        "which": args.which,
        "max_bytes": args.max_bytes,
    }
    if args.role:
        params["role"] = args.role
    if args.run_id:
        params["runId"] = args.run_id
    data = asyncio.run(
        _simple_get_params(
            base_url, token, f"/work/packet/logs/{args.packet_id}", params
        )
    )
    print_json(data)


def _cmd_work_packet_verify_summary(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    params: Dict[str, Any] = {}
    if args.role:
        params["role"] = args.role
    if args.run_id:
        params["runId"] = args.run_id
    if args.failed_only:
        params["failedOnly"] = "true"
    if args.include_logs:
        params["includeLogs"] = "true"
        params["which"] = args.which
        params["max_bytes"] = args.max_bytes
    data = asyncio.run(
        _simple_get_params(
            base_url,
            token,
            f"/work/packet/verify-summary/{args.packet_id}",
            params,
        )
    )
    print_json(data)


def _cmd_work_packet_advance(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    payload: Dict[str, Any] = {
        "packetId": args.packet_id,
        "phase": args.phase,
        "state": args.state,
        "author": args.author,
        "text": args.text,
    }
    data = asyncio.run(_simple_post(base_url, token, "/work/packet/advance", payload))
    print_json(data)


def _cmd_fs_list(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    payload = {
        "path": args.path,
        "recursive": args.recursive,
        "max_depth": args.max_depth,
        "max_entries": args.max_entries,
    }
    if args.ws:
        ws_payload = {"type": "fs_list", **payload}
        data = asyncio.run(_ws_request(base_url, token, ws_payload, stream=False))
        print_json(data)
        return
    data = asyncio.run(_simple_post(base_url, token, "/fs/list", payload))
    print_json(data)


def _cmd_fs_read(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    payload = {"path": args.path, "encoding": args.encoding}
    if args.ws:
        ws_payload = {"type": "fs_read", **payload}
        data = asyncio.run(_ws_request(base_url, token, ws_payload, stream=False))
        print_json(data)
        return
    data = asyncio.run(_simple_post(base_url, token, "/fs/read", payload))
    print_json(data)


def _cmd_fs_write(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    payload = {
        "path": args.path,
        "content": args.content,
        "encoding": args.encoding,
        "overwrite": args.overwrite,
    }
    if args.ws:
        ws_payload = {"type": "fs_write", **payload}
        data = asyncio.run(_ws_request(base_url, token, ws_payload, stream=False))
        print_json(data)
        return
    data = asyncio.run(_simple_post(base_url, token, "/fs/write", payload))
    print_json(data)


def _cmd_fs_delete(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    payload = {"path": args.path}
    if args.ws:
        ws_payload = {"type": "fs_delete", **payload}
        data = asyncio.run(_ws_request(base_url, token, ws_payload, stream=False))
        print_json(data)
        return
    data = asyncio.run(_simple_post(base_url, token, "/fs/delete", payload))
    print_json(data)


def _cmd_fs_stat(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    payload = {"path": args.path}
    if args.ws:
        ws_payload = {"type": "fs_stat", **payload}
        data = asyncio.run(_ws_request(base_url, token, ws_payload, stream=False))
        print_json(data)
        return
    data = asyncio.run(_simple_post(base_url, token, "/fs/stat", payload))
    print_json(data)


def _cmd_fs_mkdir(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    payload = {"path": args.path, "parents": args.parents, "exist_ok": args.exist_ok}
    if args.ws:
        ws_payload = {"type": "fs_mkdir", **payload}
        data = asyncio.run(_ws_request(base_url, token, ws_payload, stream=False))
        print_json(data)
        return
    data = asyncio.run(_simple_post(base_url, token, "/fs/mkdir", payload))
    print_json(data)


def _cmd_fs_read_stream(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    url = f"{base_url}/fs/read-stream?path={args.path}"
    headers = _auth_headers(token)
    if args.range:
        headers["Range"] = args.range

    async def _download() -> bytes:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers) as resp:
                resp.raise_for_status()
                return await resp.read()

    data = asyncio.run(_download())
    if args.out:
        Path(args.out).write_bytes(data)
    else:
        sys.stdout.buffer.write(data)


def _cmd_fs_write_stream(args: argparse.Namespace) -> None:
    token = _ensure_token(_token_from_args_or_env(args.token))
    base_url = _base_url(args.host, args.port)
    url = f"{base_url}/fs/write-stream"
    headers = _auth_headers(token)
    headers["X-Path"] = args.path
    headers["X-Overwrite"] = "true" if args.overwrite else "false"
    payload = Path(args.input).read_bytes()

    async def _upload() -> Dict[str, Any]:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, data=payload, headers=headers) as resp:
                resp.raise_for_status()
                return await resp.json()

    data = asyncio.run(_upload())
    print_json(data)


def print_json(data: Any) -> None:
    print(json.dumps(data, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Local agent host CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    serve = sub.add_parser("serve", help="Start local agent host")
    serve.add_argument("--host", default=None)
    serve.add_argument("--port", type=int, default=None)
    serve.set_defaults(func=_cmd_serve)

    info = sub.add_parser("info", help="Get system info")
    info.add_argument("--host", default=DEFAULT_HOST_ENV)
    info.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    info.add_argument("--token", default=None)
    info.set_defaults(func=_cmd_info)

    t_start = sub.add_parser("tunnel-start", help="Start tunnel")
    t_start.add_argument("--host", default=DEFAULT_HOST_ENV)
    t_start.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    t_start.add_argument("--provider", default=None)
    t_start.add_argument("--funnel", dest="funnel", action="store_true", default=None)
    t_start.add_argument("--no-funnel", dest="funnel", action="store_false")
    t_start.add_argument("--token", default=None)
    t_start.add_argument("--ws", action="store_true", default=False)
    t_start.set_defaults(func=_cmd_tunnel_start)

    t_stop = sub.add_parser("tunnel-stop", help="Stop tunnel")
    t_stop.add_argument("--host", default=DEFAULT_HOST_ENV)
    t_stop.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    t_stop.add_argument("--token", default=None)
    t_stop.add_argument("--ws", action="store_true", default=False)
    t_stop.set_defaults(func=_cmd_tunnel_stop)

    t_status = sub.add_parser("tunnel-status", help="Get tunnel status")
    t_list = sub.add_parser("tunnel-list", help="List active tunnels")
    t_list.add_argument("--host", default=DEFAULT_HOST_ENV)
    t_list.add_argument("--port", default=DEFAULT_PORT_ENV, type=int)
    t_list.add_argument("--token", default=None)
    t_list.set_defaults(func=_cmd_tunnel_list)

    a_methods = sub.add_parser("access-methods", help="Show local agent access methods")
    a_methods.add_argument("--host", default=DEFAULT_HOST_ENV)
    a_methods.add_argument("--port", default=DEFAULT_PORT_ENV, type=int)
    a_methods.set_defaults(func=_cmd_access_methods)

    t_status.add_argument("--host", default=DEFAULT_HOST_ENV)
    t_status.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    t_status.add_argument("--token", default=None)
    t_status.add_argument("--ws", action="store_true", default=False)
    t_status.set_defaults(func=_cmd_tunnel_status)

    q_enqueue = sub.add_parser("queue-enqueue", help="Enqueue a command")
    q_enqueue.add_argument("command")
    q_enqueue.add_argument("--timeout", type=int, default=120)
    q_enqueue.add_argument("--task-id", default=None)
    q_enqueue.add_argument("--host", default=DEFAULT_HOST_ENV)
    q_enqueue.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    q_enqueue.add_argument("--token", default=None)
    q_enqueue.set_defaults(func=_cmd_queue_enqueue)

    q_status = sub.add_parser("queue-status", help="Queue status")
    q_status.add_argument("--host", default=DEFAULT_HOST_ENV)
    q_status.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    q_status.add_argument("--token", default=None)
    q_status.set_defaults(func=_cmd_queue_status)

    tool = sub.add_parser("tool", help="Run a shell command")
    tool.add_argument("command")
    tool.add_argument("--timeout", type=int, default=120)
    tool.add_argument("--host", default=DEFAULT_HOST_ENV)
    tool.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    tool.add_argument("--token", default=None)
    tool.add_argument("--ws", action="store_true", default=False)
    tool.set_defaults(func=_cmd_shell)

    chat = sub.add_parser("chat", help="Send chat to LM Studio")
    chat.add_argument("message", nargs="?")
    chat.add_argument("--payload", default=None)
    chat.add_argument("--system", default=None)
    chat.add_argument("--model", default=None)
    chat.add_argument("--stream", action="store_true", default=False)
    chat.add_argument("--ws", action="store_true", default=False)
    chat.add_argument("--host", default=DEFAULT_HOST_ENV)
    chat.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    chat.add_argument("--token", default=None)
    chat.set_defaults(func=_cmd_chat)

    openai_responses = sub.add_parser(
        "openai-responses", help="Proxy OpenAI /v1/responses"
    )
    openai_responses.add_argument("payload")
    openai_responses.add_argument("--stream", action="store_true", default=False)
    openai_responses.add_argument("--ws", action="store_true", default=False)
    openai_responses.add_argument("--host", default=DEFAULT_HOST_ENV)
    openai_responses.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    openai_responses.add_argument("--token", default=None)
    openai_responses.set_defaults(func=_cmd_openai_responses)

    openai_chat = sub.add_parser(
        "openai-chat", help="Proxy OpenAI /v1/chat/completions"
    )
    openai_chat.add_argument("payload")
    openai_chat.add_argument("--stream", action="store_true", default=False)
    openai_chat.add_argument("--ws", action="store_true", default=False)
    openai_chat.add_argument("--host", default=DEFAULT_HOST_ENV)
    openai_chat.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    openai_chat.add_argument("--token", default=None)
    openai_chat.set_defaults(func=_cmd_openai_chat)

    anthropic = sub.add_parser(
        "anthropic-messages", help="Proxy Anthropic /v1/messages"
    )
    anthropic.add_argument("payload")
    anthropic.add_argument("--stream", action="store_true", default=False)
    anthropic.add_argument("--ws", action="store_true", default=False)
    anthropic.add_argument("--host", default=DEFAULT_HOST_ENV)
    anthropic.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    anthropic.add_argument("--token", default=None)
    anthropic.set_defaults(func=_cmd_anthropic_messages)

    proxy = sub.add_parser("proxy", help="Proxy arbitrary LM Studio path")
    proxy.add_argument("path")
    proxy.add_argument("--method", default="POST")
    proxy.add_argument("--params", default=None)
    proxy.add_argument("--json", default=None)
    proxy.add_argument("--base-url", dest="base_url", default=None)
    proxy.add_argument("--stream", action="store_true", default=False)
    proxy.add_argument("--ws", action="store_true", default=False)
    proxy.add_argument("--host", default=DEFAULT_HOST_ENV)
    proxy.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    proxy.add_argument("--token", default=None)
    proxy.set_defaults(func=_cmd_proxy)

    inf_active = sub.add_parser(
        "inference-active", help="Show active inference backend"
    )
    inf_active.add_argument("--host", default=DEFAULT_HOST_ENV)
    inf_active.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    inf_active.add_argument("--token", default=None)
    inf_active.set_defaults(func=_cmd_inference_active)

    inf_clear = sub.add_parser("inference-clear", help="Clear active inference backend")
    inf_clear.add_argument("--host", default=DEFAULT_HOST_ENV)
    inf_clear.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    inf_clear.add_argument("--token", default=None)
    inf_clear.set_defaults(func=_cmd_inference_clear)

    inf_caps = sub.add_parser(
        "inference-capabilities", help="Show inference backend capabilities"
    )
    inf_caps.add_argument("--host", default=DEFAULT_HOST_ENV)
    inf_caps.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    inf_caps.add_argument("--token", default=None)
    inf_caps.set_defaults(func=_cmd_inference_capabilities)

    inf_backends = sub.add_parser(
        "inference-backends", help="List registered inference backends"
    )
    inf_backends.add_argument("--host", default=DEFAULT_HOST_ENV)
    inf_backends.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    inf_backends.add_argument("--token", default=None)
    inf_backends.set_defaults(func=_cmd_inference_backends)

    inf_activate = sub.add_parser(
        "inference-activate", help="Activate a registered backend"
    )
    inf_activate.add_argument("backend_id")
    inf_activate.add_argument("--host", default=DEFAULT_HOST_ENV)
    inf_activate.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    inf_activate.add_argument("--token", default=None)
    inf_activate.set_defaults(func=_cmd_inference_activate)

    inf_stop = sub.add_parser("inference-stop", help="Stop a backend's runtime unit")
    inf_stop.add_argument("backend_id")
    inf_stop.add_argument("--clear-active", action="store_true", default=True)
    inf_stop.add_argument(
        "--no-clear-active", dest="clear_active", action="store_false"
    )
    inf_stop.add_argument("--host", default=DEFAULT_HOST_ENV)
    inf_stop.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    inf_stop.add_argument("--token", default=None)
    inf_stop.set_defaults(func=_cmd_inference_stop)

    inf_remove = sub.add_parser(
        "inference-remove", help="Remove a backend from registry"
    )
    inf_remove.add_argument("backend_id")
    inf_remove.add_argument("--clear-active", action="store_true", default=True)
    inf_remove.add_argument(
        "--no-clear-active", dest="clear_active", action="store_false"
    )
    inf_remove.add_argument("--host", default=DEFAULT_HOST_ENV)
    inf_remove.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    inf_remove.add_argument("--token", default=None)
    inf_remove.set_defaults(func=_cmd_inference_remove)

    rt_logs = sub.add_parser("runtime-logs", help="Read runtime unit logs")
    rt_logs.add_argument("unit_id")
    rt_logs.add_argument(
        "--which", default="both", choices=["stdout", "stderr", "both"]
    )
    rt_logs.add_argument("--max-bytes", type=int, default=8000)
    rt_logs.add_argument("--host", default=DEFAULT_HOST_ENV)
    rt_logs.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    rt_logs.add_argument("--token", default=None)
    rt_logs.set_defaults(func=_cmd_runtime_logs)

    inf_logs = sub.add_parser("inference-logs", help="Read inference backend logs")
    inf_logs.add_argument("backend_id")
    inf_logs.add_argument(
        "--which", default="both", choices=["stdout", "stderr", "both"]
    )
    inf_logs.add_argument("--max-bytes", type=int, default=8000)
    inf_logs.add_argument("--host", default=DEFAULT_HOST_ENV)
    inf_logs.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    inf_logs.add_argument("--token", default=None)
    inf_logs.set_defaults(func=_cmd_inference_logs)

    inf_models_list = sub.add_parser(
        "inference-models-list", help="Scan model roots for loadable models"
    )
    inf_models_list.add_argument("--roots", default=None, help="Comma-separated roots")
    inf_models_list.add_argument(
        "--extensions", default=None, help="Comma-separated extensions"
    )
    inf_models_list.add_argument("--max-depth", type=int, default=4)
    inf_models_list.add_argument("--max-entries", type=int, default=200)
    inf_models_list.add_argument("--host", default=DEFAULT_HOST_ENV)
    inf_models_list.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    inf_models_list.add_argument("--token", default=None)
    inf_models_list.set_defaults(func=_cmd_inference_models_list)

    inf_models_rec = sub.add_parser(
        "inference-models-recommend",
        help="Recommend chat/embedding models from local roots",
    )
    inf_models_rec.add_argument(
        "--purpose", default="both", choices=["chat", "embeddings", "both"]
    )
    inf_models_rec.add_argument(
        "--prefer", default="small", choices=["small", "quality"]
    )
    inf_models_rec.add_argument(
        "--max-size-gb", dest="max_size_gb", type=float, default=None
    )
    inf_models_rec.add_argument("--roots", default=None, help="Comma-separated roots")
    inf_models_rec.add_argument(
        "--extensions", default=None, help="Comma-separated extensions"
    )
    inf_models_rec.add_argument("--max-depth", type=int, default=6)
    inf_models_rec.add_argument("--max-entries", type=int, default=500)
    inf_models_rec.add_argument("--host", default=DEFAULT_HOST_ENV)
    inf_models_rec.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    inf_models_rec.add_argument("--token", default=None)
    inf_models_rec.set_defaults(func=_cmd_inference_models_recommend)

    inf_boot = sub.add_parser(
        "inference-bootstrap",
        help="Recommend models and optionally launch them",
    )
    inf_boot.add_argument(
        "--purpose", default="both", choices=["chat", "embeddings", "both"]
    )
    inf_boot.add_argument("--prefer", default="small", choices=["small", "quality"])
    inf_boot.add_argument("--max-size-gb", dest="max_size_gb", type=float, default=None)
    inf_boot.add_argument("--roots", default=None, help="Comma-separated roots")
    inf_boot.add_argument(
        "--extensions", default=None, help="Comma-separated extensions"
    )
    inf_boot.add_argument("--max-depth", type=int, default=6)
    inf_boot.add_argument("--max-entries", type=int, default=500)
    inf_boot.add_argument("--apply", action="store_true", default=False)
    inf_boot.add_argument("--wait-ready-sec", type=int, default=3)
    inf_boot.add_argument("--backend-type", default=None)
    inf_boot.add_argument("--auto-port", action="store_true", default=True)
    inf_boot.add_argument("--no-auto-port", dest="auto_port", action="store_false")
    inf_boot.add_argument("--chat-port", dest="chat_port", type=int, default=None)
    inf_boot.add_argument(
        "--embeddings-port", dest="embeddings_port", type=int, default=None
    )
    inf_boot.add_argument("--set-active-chat", action="store_true", default=True)
    inf_boot.add_argument(
        "--no-set-active-chat", dest="set_active_chat", action="store_false"
    )
    inf_boot.add_argument("--set-active-embeddings", action="store_true", default=False)
    inf_boot.add_argument(
        "--no-set-active-embeddings",
        dest="set_active_embeddings",
        action="store_false",
    )
    inf_boot.add_argument("--host", default=DEFAULT_HOST_ENV)
    inf_boot.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    inf_boot.add_argument("--token", default=None)
    inf_boot.set_defaults(func=_cmd_inference_bootstrap)

    inf_load = sub.add_parser(
        "inference-load", help="Launch a model backend and optionally activate it"
    )
    inf_load.add_argument("--backend-type", default="stub")
    inf_load.add_argument("--backend-id", default=None)
    inf_load.add_argument("--model-id", default=None)
    inf_load.add_argument("--model-path", default=None)
    inf_load.add_argument("--model-roots", default=None, help="Comma-separated roots")
    inf_load.add_argument("--backend-port", dest="backend_port", type=int, default=None)
    inf_load.add_argument("--server-bin", default=None)
    inf_load.add_argument("--openai-headers", default=None, help="JSON object")
    inf_load.add_argument("--extra-args", default=None, help="JSON list")
    inf_load.add_argument("--set-active", action="store_true", default=True)
    inf_load.add_argument("--no-set-active", dest="set_active", action="store_false")
    inf_load.add_argument("--wait-ready-sec", type=int, default=3)
    inf_load.add_argument("--dry-run", action="store_true", default=False)
    inf_load.add_argument("--host", default=DEFAULT_HOST_ENV)
    inf_load.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    inf_load.add_argument("--token", default=None)
    inf_load.set_defaults(func=_cmd_inference_load)

    wp_create = sub.add_parser("work-packet-create", help="Create a work packet")
    wp_create.add_argument("--packet-id", default=None)
    wp_create.add_argument("--title", required=True)
    wp_create.add_argument("--goal", default=None)
    wp_create.add_argument(
        "--constraints",
        default=None,
        help='JSON list of strings (e.g. ["micro-batches"])',
    )
    wp_create.add_argument(
        "--verify",
        default=None,
        help='JSON list of command strings (e.g. ["pytest -q"])',
    )
    wp_create.add_argument("--host", default=DEFAULT_HOST_ENV)
    wp_create.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    wp_create.add_argument("--token", default=None)
    wp_create.set_defaults(func=_cmd_work_packet_create)

    wp_init = sub.add_parser(
        "work-packet-init",
        help="Create a packet with standard defaults",
    )
    wp_init.add_argument("packet_id")
    wp_init.add_argument("--title", default=None)
    wp_init.add_argument("--goal", default=None)
    wp_init.add_argument(
        "--constraints",
        default=None,
        help='JSON list of strings (e.g. ["micro-batches"])',
    )
    wp_init.add_argument(
        "--verify",
        default=None,
        help="JSON list of command strings (overrides defaults)",
    )
    wp_init.add_argument("--no-default-verify", action="store_true", default=False)
    wp_init.add_argument("--host", default=DEFAULT_HOST_ENV)
    wp_init.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    wp_init.add_argument("--token", default=None)
    wp_init.set_defaults(func=_cmd_work_packet_init)

    wp_init_srv = sub.add_parser(
        "work-packet-init-server",
        help="Create a packet via server-side init presets",
    )
    wp_init_srv.add_argument("packet_id")
    wp_init_srv.add_argument("--title", default=None)
    wp_init_srv.add_argument("--goal", default=None)
    wp_init_srv.add_argument(
        "--constraints",
        default=None,
        help="JSON list of strings",
    )
    wp_init_srv.add_argument(
        "--preset",
        default="repo-default",
        choices=["repo-default", "fast", "none"],
    )
    wp_init_srv.add_argument(
        "--verify",
        default=None,
        help="JSON list of command strings (overrides preset)",
    )
    wp_init_srv.add_argument("--host", default=DEFAULT_HOST_ENV)
    wp_init_srv.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    wp_init_srv.add_argument("--token", default=None)
    wp_init_srv.set_defaults(func=_cmd_work_packet_init_server)

    wp_get = sub.add_parser("work-packet-get", help="Get a work packet")
    wp_get.add_argument("packet_id")
    wp_get.add_argument("--host", default=DEFAULT_HOST_ENV)
    wp_get.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    wp_get.add_argument("--token", default=None)
    wp_get.set_defaults(func=_cmd_work_packet_get)

    wp_list = sub.add_parser("work-packet-list", help="List work packets")
    wp_list.add_argument("--host", default=DEFAULT_HOST_ENV)
    wp_list.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    wp_list.add_argument("--token", default=None)
    wp_list.set_defaults(func=_cmd_work_packet_list)

    wp_presets = sub.add_parser(
        "work-packet-presets",
        help="List server work packet init presets",
    )
    wp_presets.add_argument("--host", default=DEFAULT_HOST_ENV)
    wp_presets.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    wp_presets.add_argument("--token", default=None)
    wp_presets.set_defaults(func=_cmd_work_packet_presets)

    wp_preset = sub.add_parser(
        "work-packet-preset",
        help="Get a single server work packet preset",
    )
    wp_preset.add_argument("name")
    wp_preset.add_argument("--host", default=DEFAULT_HOST_ENV)
    wp_preset.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    wp_preset.add_argument("--token", default=None)
    wp_preset.set_defaults(func=_cmd_work_packet_preset_get)

    wp_note = sub.add_parser("work-packet-note", help="Append a note")
    wp_note.add_argument("packet_id")
    wp_note.add_argument("text")
    wp_note.add_argument("--author", default=None)
    wp_note.add_argument("--host", default=DEFAULT_HOST_ENV)
    wp_note.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    wp_note.add_argument("--token", default=None)
    wp_note.set_defaults(func=_cmd_work_packet_note)

    wp_state = sub.add_parser("work-packet-state", help="Set packet state")
    wp_state.add_argument(
        "packet_id",
    )
    wp_state.add_argument(
        "state",
        choices=["open", "in_progress", "blocked", "done", "cancelled"],
    )
    wp_state.add_argument("--author", default=None)
    wp_state.add_argument("--note", default=None)
    wp_state.add_argument("--host", default=DEFAULT_HOST_ENV)
    wp_state.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    wp_state.add_argument("--token", default=None)
    wp_state.set_defaults(func=_cmd_work_packet_state)

    wp_verify = sub.add_parser(
        "work-packet-verify",
        help="Delegate verify commands as runtime units",
    )
    wp_verify.add_argument("packet_id")
    wp_verify.add_argument(
        "--commands",
        default=None,
        help="JSON list of commands (defaults to packet verifyCommands)",
    )
    wp_verify.add_argument("--timeout-sec", type=int, default=None)
    wp_verify.add_argument("--host", default=DEFAULT_HOST_ENV)
    wp_verify.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    wp_verify.add_argument("--token", default=None)
    wp_verify.set_defaults(func=_cmd_work_packet_verify)

    wp_dv = sub.add_parser(
        "work-packet-delegate-verify",
        help="Delegate packet verifyCommands as runtime units",
    )
    wp_dv.add_argument("packet_id")
    wp_dv.add_argument("--timeout-sec", type=int, default=None)
    wp_dv.add_argument("--note", default=None)
    wp_dv.add_argument("--host", default=DEFAULT_HOST_ENV)
    wp_dv.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    wp_dv.add_argument("--token", default=None)
    wp_dv.set_defaults(func=_cmd_work_packet_delegate_verify)

    wp_dr = sub.add_parser(
        "work-packet-delegate-runtime",
        help="Delegate a runtime unit and attach to packet",
    )
    wp_dr.add_argument("packet_id")
    wp_dr.add_argument("unit_id")
    wp_dr.add_argument("command")
    wp_dr.add_argument(
        "--args",
        default=None,
        help='JSON list of args (e.g. ["/c","echo ok"])',
    )
    wp_dr.add_argument("--cwd", default=None)
    wp_dr.add_argument("--env", default=None, help="JSON object of env vars")
    wp_dr.add_argument("--timeout-sec", type=int, default=None)
    wp_dr.add_argument("--capture-logs", action="store_true", default=True)
    wp_dr.add_argument("--no-capture-logs", dest="capture_logs", action="store_false")
    wp_dr.add_argument("--dry-run", action="store_true", default=False)
    wp_dr.add_argument("--kill-tree", action="store_true", default=True)
    wp_dr.add_argument("--no-kill-tree", dest="kill_tree", action="store_false")
    wp_dr.add_argument("--job-object", action="store_true", default=True)
    wp_dr.add_argument("--no-job-object", dest="job_object", action="store_false")
    wp_dr.add_argument(
        "--delegation-extensions",
        default=None,
        help="JSON object to attach to delegation",
    )
    wp_dr.add_argument("--note", default=None)
    wp_dr.add_argument("--host", default=DEFAULT_HOST_ENV)
    wp_dr.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    wp_dr.add_argument("--token", default=None)
    wp_dr.set_defaults(func=_cmd_work_packet_delegate_runtime)

    wp_dra = sub.add_parser(
        "work-packet-delegate-runtime-auto",
        help="Delegate runtime unit with auto-generated unit id",
    )
    wp_dra.add_argument("packet_id")
    wp_dra.add_argument("command")
    wp_dra.add_argument(
        "--args",
        default=None,
        help='JSON list of args (e.g. ["/c","echo ok"])',
    )
    wp_dra.add_argument("--cwd", default=None)
    wp_dra.add_argument("--env", default=None, help="JSON object of env vars")
    wp_dra.add_argument("--timeout-sec", type=int, default=None)
    wp_dra.add_argument("--capture-logs", action="store_true", default=True)
    wp_dra.add_argument("--no-capture-logs", dest="capture_logs", action="store_false")
    wp_dra.add_argument("--dry-run", action="store_true", default=False)
    wp_dra.add_argument("--kill-tree", action="store_true", default=True)
    wp_dra.add_argument("--no-kill-tree", dest="kill_tree", action="store_false")
    wp_dra.add_argument("--job-object", action="store_true", default=True)
    wp_dra.add_argument("--no-job-object", dest="job_object", action="store_false")
    wp_dra.add_argument("--role", default="task")
    wp_dra.add_argument(
        "--delegation-extensions",
        default=None,
        help="JSON object to attach to delegation",
    )
    wp_dra.add_argument("--note", default=None)
    wp_dra.add_argument("--host", default=DEFAULT_HOST_ENV)
    wp_dra.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    wp_dra.add_argument("--token", default=None)
    wp_dra.set_defaults(func=_cmd_work_packet_delegate_runtime_auto)

    wp_dras = sub.add_parser(
        "work-packet-delegate-runtime-auto-server",
        help="Delegate runtime unit with server-generated unit id",
    )
    wp_dras.add_argument("packet_id")
    wp_dras.add_argument("command")
    wp_dras.add_argument(
        "--args",
        default=None,
        help='JSON list of args (e.g. ["/c","echo ok"])',
    )
    wp_dras.add_argument("--cwd", default=None)
    wp_dras.add_argument("--env", default=None, help="JSON object of env vars")
    wp_dras.add_argument("--timeout-sec", type=int, default=None)
    wp_dras.add_argument("--capture-logs", action="store_true", default=True)
    wp_dras.add_argument("--no-capture-logs", dest="capture_logs", action="store_false")
    wp_dras.add_argument("--dry-run", action="store_true", default=False)
    wp_dras.add_argument("--kill-tree", action="store_true", default=True)
    wp_dras.add_argument("--no-kill-tree", dest="kill_tree", action="store_false")
    wp_dras.add_argument("--job-object", action="store_true", default=True)
    wp_dras.add_argument("--no-job-object", dest="job_object", action="store_false")
    wp_dras.add_argument("--role", default="task")
    wp_dras.add_argument(
        "--delegation-extensions",
        default=None,
        help="JSON object to attach to delegation",
    )
    wp_dras.add_argument("--note", default=None)
    wp_dras.add_argument("--host", default=DEFAULT_HOST_ENV)
    wp_dras.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    wp_dras.add_argument("--token", default=None)
    wp_dras.set_defaults(func=_cmd_work_packet_delegate_runtime_auto_server)

    wp_status = sub.add_parser(
        "work-packet-status",
        help="Get packet plus live delegation statuses",
    )
    wp_status.add_argument("packet_id")
    wp_status.add_argument("--role", default=None)
    wp_status.add_argument("--run-id", dest="run_id", default=None)
    wp_status.add_argument("--host", default=DEFAULT_HOST_ENV)
    wp_status.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    wp_status.add_argument("--token", default=None)
    wp_status.set_defaults(func=_cmd_work_packet_status)

    wp_adv = sub.add_parser(
        "work-packet-advance",
        help="Append a phase note and optionally change state",
    )
    wp_adv.add_argument("packet_id")
    wp_adv.add_argument(
        "phase",
        choices=[
            "plan",
            "research",
            "review",
            "decide",
            "document",
            "delegate",
            "do",
            "verify",
            "repeat",
        ],
    )
    wp_adv.add_argument(
        "--state",
        default=None,
        choices=["open", "in_progress", "blocked", "done", "cancelled"],
    )
    wp_adv.add_argument("--author", default=None)
    wp_adv.add_argument("--text", default=None)
    wp_adv.add_argument("--host", default=DEFAULT_HOST_ENV)
    wp_adv.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    wp_adv.add_argument("--token", default=None)
    wp_adv.set_defaults(func=_cmd_work_packet_advance)

    wp_logs = sub.add_parser(
        "work-packet-logs",
        help="Fetch log tails for delegated runtime units",
    )
    wp_logs.add_argument("packet_id")
    wp_logs.add_argument("--role", default=None)
    wp_logs.add_argument("--run-id", dest="run_id", default=None)
    wp_logs.add_argument(
        "--which",
        default="both",
        choices=["stdout", "stderr", "both"],
    )
    wp_logs.add_argument("--max-bytes", dest="max_bytes", type=int, default=8000)
    wp_logs.add_argument("--host", default=DEFAULT_HOST_ENV)
    wp_logs.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    wp_logs.add_argument("--token", default=None)
    wp_logs.set_defaults(func=_cmd_work_packet_logs)

    wp_vs = sub.add_parser(
        "work-packet-verify-summary",
        help="Summarize verify delegations (state/exit codes)",
    )
    wp_vs.add_argument("packet_id")
    wp_vs.add_argument("--role", default="verify")
    wp_vs.add_argument("--run-id", dest="run_id", default=None)
    wp_vs.add_argument("--failed-only", dest="failed_only", action="store_true")
    wp_vs.add_argument("--include-logs", dest="include_logs", action="store_true")
    wp_vs.add_argument(
        "--which",
        default="stderr",
        choices=["stdout", "stderr", "both"],
    )
    wp_vs.add_argument("--max-bytes", dest="max_bytes", type=int, default=8000)
    wp_vs.add_argument("--host", default=DEFAULT_HOST_ENV)
    wp_vs.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    wp_vs.add_argument("--token", default=None)
    wp_vs.set_defaults(func=_cmd_work_packet_verify_summary)

    fs_list = sub.add_parser("fs-list", help="List directory entries")
    fs_list.add_argument("path")
    fs_list.add_argument("--recursive", action="store_true", default=False)
    fs_list.add_argument("--max-depth", type=int, default=3)
    fs_list.add_argument("--max-entries", type=int, default=None)
    fs_list.add_argument("--host", default=DEFAULT_HOST_ENV)
    fs_list.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    fs_list.add_argument("--token", default=None)
    fs_list.add_argument("--ws", action="store_true", default=False)
    fs_list.set_defaults(func=_cmd_fs_list)

    fs_read = sub.add_parser("fs-read", help="Read file contents")
    fs_read.add_argument("path")
    fs_read.add_argument("--encoding", default="utf-8")
    fs_read.add_argument("--host", default=DEFAULT_HOST_ENV)
    fs_read.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    fs_read.add_argument("--token", default=None)
    fs_read.add_argument("--ws", action="store_true", default=False)
    fs_read.set_defaults(func=_cmd_fs_read)

    fs_write = sub.add_parser("fs-write", help="Write file contents")
    fs_write.add_argument("path")
    fs_write.add_argument("content")
    fs_write.add_argument("--encoding", default="utf-8")
    fs_write.add_argument("--no-overwrite", action="store_false", dest="overwrite")
    fs_write.set_defaults(overwrite=True)
    fs_write.add_argument("--host", default=DEFAULT_HOST_ENV)
    fs_write.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    fs_write.add_argument("--token", default=None)
    fs_write.add_argument("--ws", action="store_true", default=False)
    fs_write.set_defaults(func=_cmd_fs_write)

    fs_delete = sub.add_parser("fs-delete", help="Delete a file")
    fs_delete.add_argument("path")
    fs_delete.add_argument("--host", default=DEFAULT_HOST_ENV)
    fs_delete.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    fs_delete.add_argument("--token", default=None)
    fs_delete.add_argument("--ws", action="store_true", default=False)
    fs_delete.set_defaults(func=_cmd_fs_delete)

    fs_stat = sub.add_parser("fs-stat", help="Stat a path")
    fs_stat.add_argument("path")
    fs_stat.add_argument("--host", default=DEFAULT_HOST_ENV)
    fs_stat.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    fs_stat.add_argument("--token", default=None)
    fs_stat.add_argument("--ws", action="store_true", default=False)
    fs_stat.set_defaults(func=_cmd_fs_stat)

    fs_mkdir = sub.add_parser("fs-mkdir", help="Create a directory")
    fs_mkdir.add_argument("path")
    fs_mkdir.add_argument("--parents", action="store_true", default=True)
    fs_mkdir.add_argument("--no-parents", dest="parents", action="store_false")
    fs_mkdir.add_argument(
        "--no-exist-ok", dest="exist_ok", action="store_false", default=True
    )
    fs_mkdir.add_argument("--host", default=DEFAULT_HOST_ENV)
    fs_mkdir.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    fs_mkdir.add_argument("--token", default=None)
    fs_mkdir.add_argument("--ws", action="store_true", default=False)
    fs_mkdir.set_defaults(func=_cmd_fs_mkdir)

    fs_read_stream = sub.add_parser("fs-read-stream", help="Stream file contents")
    fs_read_stream.add_argument("path")
    fs_read_stream.add_argument("--range", default=None)
    fs_read_stream.add_argument("--out", default=None)
    fs_read_stream.add_argument("--host", default=DEFAULT_HOST_ENV)
    fs_read_stream.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    fs_read_stream.add_argument("--token", default=None)
    fs_read_stream.set_defaults(func=_cmd_fs_read_stream)

    fs_write_stream = sub.add_parser("fs-write-stream", help="Stream file upload")
    fs_write_stream.add_argument("path")
    fs_write_stream.add_argument("input")
    fs_write_stream.add_argument(
        "--no-overwrite", action="store_false", dest="overwrite"
    )
    fs_write_stream.set_defaults(overwrite=True)
    fs_write_stream.add_argument("--host", default=DEFAULT_HOST_ENV)
    fs_write_stream.add_argument("--port", type=int, default=DEFAULT_PORT_ENV)
    fs_write_stream.add_argument("--token", default=None)
    fs_write_stream.set_defaults(func=_cmd_fs_write_stream)

    return parser


def main(argv: Optional[list[str]] = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
