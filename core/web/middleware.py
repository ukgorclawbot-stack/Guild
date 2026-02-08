from __future__ import annotations

from typing import Any, Callable, Awaitable

from fastapi import FastAPI, Request, HTTPException
from fastapi.exceptions import RequestValidationError


def register_auth_middleware(app: FastAPI, *, auth_gate: Any) -> None:
    @app.middleware("http")
    async def enforce_token(request: Request, call_next: Callable[..., Awaitable]):
        if not auth_gate.is_exempt(request.url.path):
            auth_gate.authenticate_request(request)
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
