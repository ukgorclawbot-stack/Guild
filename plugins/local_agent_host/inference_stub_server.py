from __future__ import annotations

import argparse
import time
import uuid
from typing import Any, Dict, Optional

from fastapi import FastAPI, Request


_LAST_AUTH: Optional[str] = None


def create_app(*, model_id: str = "aas-stub") -> FastAPI:
    app = FastAPI()

    @app.middleware("http")
    async def _capture_auth(request: Request, call_next):
        global _LAST_AUTH
        _LAST_AUTH = request.headers.get("authorization")
        return await call_next(request)

    @app.get("/debug/last_auth")
    def debug_last_auth() -> Dict[str, Any]:
        return {"authorization": _LAST_AUTH}

    @app.get("/health")
    def health() -> Dict[str, Any]:
        return {"status": "ok"}

    @app.get("/v1/models")
    def v1_models() -> Dict[str, Any]:
        return {
            "object": "list",
            "data": [
                {
                    "id": model_id,
                    "object": "model",
                    "created": int(time.time()),
                    "owned_by": "aas",
                }
            ],
        }

    @app.post("/v1/chat/completions")
    async def v1_chat_completions(request: Request) -> Dict[str, Any]:
        payload = await request.json()
        messages = payload.get("messages") or []
        user_text: Optional[str] = None
        for msg in reversed(messages):
            if (msg or {}).get("role") == "user":
                user_text = (msg or {}).get("content")
                break
        content = (
            "AAS stub response"
            if not user_text
            else f"AAS stub response: {str(user_text)[:2000]}"
        )
        return {
            "id": "chatcmpl_" + uuid.uuid4().hex,
            "object": "chat.completion",
            "created": int(time.time()),
            "model": payload.get("model") or model_id,
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": content},
                    "finish_reason": "stop",
                }
            ],
        }

    @app.post("/v1/responses")
    async def v1_responses(request: Request) -> Dict[str, Any]:
        payload = await request.json()
        inp = payload.get("input")
        text = "AAS stub response"
        if isinstance(inp, str) and inp:
            text = f"AAS stub response: {inp[:2000]}"
        return {
            "id": "resp_" + uuid.uuid4().hex,
            "object": "response",
            "created": int(time.time()),
            "model": payload.get("model") or model_id,
            "output": [
                {
                    "type": "message",
                    "role": "assistant",
                    "content": [{"type": "output_text", "text": text}],
                }
            ],
        }

    @app.post("/v1/embeddings")
    async def v1_embeddings(request: Request) -> Dict[str, Any]:
        payload = await request.json()
        inp = payload.get("input")
        # Very small deterministic embedding placeholder.
        dim = 8
        vec = [0.0] * dim
        if isinstance(inp, str) and inp:
            vec[0] = float(min(len(inp), 1000))
        return {
            "object": "list",
            "data": [
                {
                    "object": "embedding",
                    "embedding": vec,
                    "index": 0,
                }
            ],
            "model": payload.get("model") or model_id,
            "usage": {"prompt_tokens": 0, "total_tokens": 0},
        }

    return app


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="AAS OpenAI-compat stub server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9999)
    parser.add_argument("--model-id", default="aas-stub")
    args = parser.parse_args(argv)

    app = create_app(model_id=str(args.model_id))
    import uvicorn

    uvicorn.run(app, host=str(args.host), port=int(args.port), log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
