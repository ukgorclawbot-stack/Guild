import json
import asyncio
import inspect
from typing import Dict, Any, List, Optional
from pathlib import Path
import httpx
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import StreamingResponse
from loguru import logger
from core.managers import ManagerHub

def register_merlin_routes(app: FastAPI, hub: ManagerHub):
    def _normalize_llm_base(value: Optional[str], fallback: str) -> str:
        return (value or fallback).rstrip("/")

    def _coerce_chat_history(raw: Any, max_items: int = 12) -> List[Dict[str, str]]:
        if not isinstance(raw, list):
            return []
        messages: List[Dict[str, str]] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            role = str(item.get("role") or "").strip().lower()
            content = str(item.get("content") or "").strip()
            if not role or not content:
                continue
            if role not in {"user", "assistant", "system"}:
                continue
            messages.append({"role": role, "content": content})
            if len(messages) >= max_items:
                break
        return messages

    def _extract_chat_text(payload: Any) -> str:
        if isinstance(payload, dict):
            for key in ("response", "reply", "message", "content", "text"):
                value = payload.get(key)
                if isinstance(value, str) and value.strip():
                    return value.strip()
            # OpenAI-style response
            choices = payload.get("choices")
            if isinstance(choices, list) and choices:
                first = choices[0] or {}
                if isinstance(first, dict):
                    message = first.get("message")
                    if isinstance(message, dict):
                        content = message.get("content")
                        if isinstance(content, str) and content.strip():
                            return content.strip()
                    text = first.get("text")
                    if isinstance(text, str) and text.strip():
                        return text.strip()
        if isinstance(payload, str):
            return payload.strip()
        return ""

    async def _fetch_json(url: str, timeout_s: float = 6.0) -> dict:
        async with httpx.AsyncClient(timeout=timeout_s) as client:
            res = await client.get(url)
            res.raise_for_status()
            return res.json()

    async def _list_ollama_models() -> list:
        base = _normalize_llm_base(hub.config.ollama_url, "http://localhost:11434")
        data = await _fetch_json(f"{base}/api/tags", timeout_s=4.0)
        return data.get("models", []) if isinstance(data, dict) else []

    async def _list_lm_studio_models() -> list:
        base = _normalize_llm_base(hub.config.lm_studio_url, "http://localhost:1234")
        data = await _fetch_json(f"{base}/v1/models", timeout_s=4.0)
        if isinstance(data, dict):
            return data.get("data") or data.get("models") or []
        return []

    @app.get("/merlin/status")
    async def merlin_status():
        return hub.merlin.status()

    @app.api_route("/merlin/operations/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
    async def merlin_operations_proxy(request: Request, path: str):
        """Proxy Merlin operations to the local Merlin service."""
        # Use the configured Merlin API URL or fallback to localhost:8001
        base_url = (
            os.getenv("MERLIN_API_URL", "http://127.0.0.1:8001").rstrip("/")
        )
        url = f"{base_url}/merlin/operations/{path}"
        
        # Keep query parameters
        if request.url.query:
            url += f"?{request.url.query}"

        # Propagate headers, but handle content-length carefully
        headers = dict(request.headers)
        headers.pop("host", None)
        headers.pop("content-length", None)
        
        # Add Merlin API Key if available
        if "X-Merlin-Key" not in headers:
            merlin_key = os.getenv("MERLIN_API_KEY", "merlin-secret-key")
            headers["X-Merlin-Key"] = merlin_key

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                req_method = request.method
                req_content = await request.body()
                
                res = await client.request(
                    method=req_method,
                    url=url,
                    headers=headers,
                    content=req_content
                )
                
                # Return the response as-is
                return StreamingResponse(
                    res.aiter_bytes(),
                    status_code=res.status_code,
                    headers=dict(res.headers)
                )
        except Exception as e:
            logger.error(f"Web: Merlin proxy failed for {path}: {e}")
            raise HTTPException(status_code=502, detail=f"Merlin proxy error: {e}")

    @app.get("/merlin/seed/status")
    async def merlin_seed_status():
        status_file = Path("artifacts/merlin_seed_status.json")
        if not status_file.exists():
            return {"status": "missing"}
        try:
            return json.loads(status_file.read_text(encoding="utf-8"))
        except Exception as e:
            logger.error(f"Web: Failed to read Merlin seed status: {e}")
            raise HTTPException(
                status_code=500, detail="Failed to read Merlin seed status"
            )

    @app.post("/merlin/chat")
    async def merlin_chat(request: Request):
        try:
            body = await request.json()
            message = str(body.get("message") or "").strip()
            if not message:
                raise HTTPException(status_code=400, detail="Message is required")

            provider = (
                str(
                    body.get("provider")
                    or getattr(hub.config, "merlin_chat_provider", None)
                    or "auto"
                )
                .strip()
                .lower()
            )
            model = (
                body.get("model")
                or getattr(hub.config, "merlin_chat_model", None)
                or None
            )
            system_prompt = body.get("system_prompt")
            history = _coerce_chat_history(body.get("history"))

            async def call_merlin_service() -> Optional[str]:
                try:
                    from core.integrations.merlin_client import MerlinClient

                    client = MerlinClient()
                    result = await asyncio.to_thread(
                        client.chat, message, body.get("user_id", "dashboard")
                    )
                    if isinstance(result, dict) and result.get("success"):
                        return _extract_chat_text(result.get("data"))
                except Exception:
                    return None
                return None

            async def call_lm_studio(selected_model: Optional[str]) -> Optional[str]:
                base = _normalize_llm_base(
                    hub.config.lm_studio_url, "http://localhost:1234"
                )
                resolved_model = selected_model
                if not resolved_model:
                    models = await _list_lm_studio_models()
                    if models:
                        candidate = models[0]
                        if isinstance(candidate, dict):
                            resolved_model = candidate.get("id")
                        elif isinstance(candidate, str):
                            resolved_model = candidate
                if not resolved_model:
                    return None
                messages = []
                if system_prompt:
                    messages.append({"role": "system", "content": str(system_prompt)})
                messages.extend(history)
                messages.append({"role": "user", "content": message})
                payload = {
                    "model": resolved_model,
                    "messages": messages,
                    "temperature": float(body.get("temperature", 0.7)),
                }
                async with httpx.AsyncClient(timeout=20.0) as client:
                    res = await client.post(f"{base}/v1/chat/completions", json=payload)
                    res.raise_for_status()
                    data = res.json()
                return _extract_chat_text(data)

            async def call_ollama(selected_model: Optional[str]) -> Optional[str]:
                base = _normalize_llm_base(
                    hub.config.ollama_url, "http://localhost:11434"
                )
                resolved_model = selected_model
                if not resolved_model:
                    models = await _list_ollama_models()
                    if models:
                        candidate = models[0]
                        if isinstance(candidate, dict):
                            resolved_model = candidate.get("name")
                        elif isinstance(candidate, str):
                            resolved_model = candidate
                if not resolved_model:
                    return None
                messages = []
                if system_prompt:
                    messages.append({"role": "system", "content": str(system_prompt)})
                messages.extend(history)
                messages.append({"role": "user", "content": message})
                payload = {
                    "model": resolved_model,
                    "messages": messages,
                    "stream": False,
                }
                async with httpx.AsyncClient(timeout=20.0) as client:
                    try:
                        res = await client.post(f"{base}/api/chat", json=payload)
                        res.raise_for_status()
                        data = res.json()
                        return _extract_chat_text(data.get("message") or data)
                    except httpx.HTTPError:
                        # Fallback to generate endpoint for older Ollama builds
                        prompt = "\n".join([m["content"] for m in messages])
                        gen_payload = {
                            "model": resolved_model,
                            "prompt": prompt,
                            "stream": False,
                        }
                        res = await client.post(
                            f"{base}/api/generate", json=gen_payload
                        )
                        res.raise_for_status()
                        data = res.json()
                        return _extract_chat_text(data)

            chosen_provider = provider
            response_text: Optional[str] = None

            if provider == "auto":
                try:
                    models = await _list_lm_studio_models()
                    if models:
                        response_text = await call_lm_studio(model)
                        chosen_provider = "lm_studio"
                except Exception:
                    response_text = None
                if not response_text:
                    try:
                        models = await _list_ollama_models()
                        if models:
                            response_text = await call_ollama(model)
                            chosen_provider = "ollama"
                    except Exception:
                        response_text = None
                if not response_text:
                    response_text = await call_merlin_service()
                    chosen_provider = "merlin"
            elif provider == "lm_studio":
                response_text = await call_lm_studio(model)
            elif provider == "ollama":
                response_text = await call_ollama(model)
            else:
                response_text = await call_merlin_service()

            if not response_text:
                raise HTTPException(status_code=502, detail="Merlin chat unavailable")

            return {
                "response": response_text,
                "provider": chosen_provider,
                "model": model,
            }
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Web: Merlin chat failed: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    @app.post("/merlin/start")
    async def merlin_start():
        return hub.merlin.start()

    @app.post("/merlin/stop")
    async def merlin_stop(force: bool = False):
        return hub.merlin.stop(force=force)

    @app.post("/merlin/restart")
    async def merlin_restart():
        return hub.merlin.restart()

    # LLM routes are included here as they share helpers and context with Merlin
    @app.get("/llm/ollama/models")
    async def list_ollama_models():
        base = _normalize_llm_base(hub.config.ollama_url, "http://localhost:11434")
        try:
            models = await _list_ollama_models()
            return {
                "success": True,
                "provider": "ollama",
                "url": base,
                "models": models,
            }
        except Exception as exc:
            return {
                "success": False,
                "provider": "ollama",
                "url": base,
                "models": [],
                "error": str(exc),
            }

    @app.get("/llm/lm-studio/models")
    async def list_lm_studio_models():
        base = _normalize_llm_base(hub.config.lm_studio_url, "http://localhost:1234")
        try:
            models = await _list_lm_studio_models()
            return {
                "success": True,
                "provider": "lm_studio",
                "url": base,
                "models": models,
            }
        except Exception as exc:
            return {
                "success": False,
                "provider": "lm_studio",
                "url": base,
                "models": [],
                "error": str(exc),
            }

    @app.post("/llm/warm")
    async def warm_llm_models(request: Request):
        body = await request.json()
        provider = (body.get("provider") or "").strip().lower()
        payload_models = body.get("models") if isinstance(body, dict) else None
        results: List[Dict[str, Any]] = []

        async def warm_ollama(models: List[str]) -> None:
            if not models:
                return
            base = _normalize_llm_base(hub.config.ollama_url, "http://localhost:11434")
            async with httpx.AsyncClient(timeout=30.0) as client:
                for model_name in models:
                    try:
                        chat_payload = {
                            "model": model_name,
                            "messages": [{"role": "user", "content": "ping"}],
                            "stream": False,
                        }
                        res = await client.post(f"{base}/api/chat", json=chat_payload)
                        res.raise_for_status()
                        results.append({"model": model_name, "ok": True})
                    except Exception as exc:
                        results.append({"model": model_name, "ok": False, "error": str(exc)})

        async def warm_lm_studio(models: List[str]) -> None:
            if not models:
                return
            base = _normalize_llm_base(hub.config.lm_studio_url, "http://localhost:1234")
            async with httpx.AsyncClient(timeout=30.0) as client:
                for model_id in models:
                    try:
                        # LM Studio "warm" is essentially a small request
                        chat_payload = {
                            "model": model_id,
                            "messages": [{"role": "user", "content": "ping"}],
                            "max_tokens": 1,
                        }
                        res = await client.post(f"{base}/v1/chat/completions", json=chat_payload)
                        res.raise_for_status()
                        results.append({"model": model_id, "ok": True})
                    except Exception as exc:
                        results.append({"model": model_id, "ok": False, "error": str(exc)})

        if provider == "ollama":
            target_models = payload_models or [m.get("name") for m in await _list_ollama_models() if m.get("name")]
            await warm_ollama(target_models)
        elif provider in ("lm_studio", "lm-studio"):
            target_models = payload_models or [m.get("id") for m in await _list_lm_studio_models() if m.get("id")]
            await warm_lm_studio(target_models)
        else:
            raise HTTPException(status_code=400, detail="Unknown or missing provider")

        return {"results": results}
