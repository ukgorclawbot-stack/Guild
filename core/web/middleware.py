from __future__ import annotations

from typing import Any, Callable, Awaitable

from fastapi import FastAPI, Request, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware


def register_auth_middleware(app: FastAPI, *, auth_gate: Any) -> None:
    @app.middleware("http")
    async def enforce_token(request: Request, call_next: Callable[..., Awaitable]):
        if not auth_gate.is_exempt(request.url.path):
            try:
                auth_gate.authenticate_request(request)
            except HTTPException as exc:
                from fastapi.responses import JSONResponse

                return JSONResponse(
                    status_code=exc.status_code, content={"detail": exc.detail}
                )
        response = await call_next(request)
        return response


def register_honeybadger_middleware(app: FastAPI) -> None:
    def _notify_honeybadger(request: Request, exc: Exception) -> None:
        try:
            from core.integrations.honeybadger import (
                honeybadger_configured,
                notify_honeybadger_exception,
            )
        except Exception:
            return
        if not honeybadger_configured():
            return
        context = {
            "path": request.url.path,
            "method": request.method,
            "client": request.client.host if request.client else None,
            "query": request.url.query or None,
        }
        notify_honeybadger_exception(
            exc,
            context=context,
            tags=["fastapi", "aas-hub"],
        )

    @app.middleware("http")
    async def report_honeybadger(
        request: Request,
        call_next: Callable[..., Awaitable],
    ):
        try:
            return await call_next(request)
        except HTTPException as exc:
            if exc.status_code < 500:
                raise
            _notify_honeybadger(request, exc)
            raise
        except RequestValidationError:
            raise
        except Exception as exc:
            _notify_honeybadger(request, exc)
            raise


def register_cors_middleware(
    app: FastAPI,
    *,
    allow_origins: list[str] | None = None,
    allow_methods: list[str] | None = None,
    allow_headers: list[str] | None = None,
) -> None:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allow_origins or ["*"],
        allow_methods=allow_methods or ["*"],
        allow_headers=allow_headers or ["*"],
    )
