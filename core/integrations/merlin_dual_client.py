from __future__ import annotations

import json
import pickle
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, Dict, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from core.integrations.merlin_client import MerlinClient


class MerlinTransport(Enum):
    DIRECT = "direct"
    REST = "rest"


class MerlinSerialization(Enum):
    JSON = "json"
    BINARY = "binary"


def select_serialization(high_frequency: bool) -> MerlinSerialization:
    return MerlinSerialization.BINARY if high_frequency else MerlinSerialization.JSON


def serialize_payload(payload: Any, serialization: MerlinSerialization) -> bytes | str:
    if serialization == MerlinSerialization.BINARY:
        return pickle.dumps(payload)
    return json.dumps(payload)


def deserialize_payload(blob: bytes | str, serialization: MerlinSerialization) -> Any:
    if serialization == MerlinSerialization.BINARY:
        return pickle.loads(blob)
    return json.loads(blob)


@dataclass
class MerlinCallResult:
    success: bool
    data: Any = None
    error: Optional[str] = None
    transport: MerlinTransport = MerlinTransport.REST
    serialization: MerlinSerialization = MerlinSerialization.JSON


class MerlinDirectRouter:
    """Direct function-call router for Merlin methods."""

    def __init__(
        self, handlers: Optional[Dict[str, Callable[..., Any]]] = None
    ) -> None:
        self._handlers = handlers or {}

    def register(self, name: str, handler: Callable[..., Any]) -> None:
        self._handlers[name] = handler

    def handle(
        self, method: str, payload: Any = None, *, high_frequency: bool = False
    ) -> MerlinCallResult:
        handler = self._handlers.get(method)
        serialization = select_serialization(high_frequency)
        if handler is None:
            return MerlinCallResult(
                success=False,
                error=f"Unknown method: {method}",
                transport=MerlinTransport.DIRECT,
                serialization=serialization,
            )

        try:
            encoded = serialize_payload(payload, serialization)
            decoded = deserialize_payload(encoded, serialization)
            if payload is None:
                try:
                    result = handler()
                except TypeError:
                    result = handler(None)
            else:
                result = handler(decoded)
            return MerlinCallResult(
                success=True,
                data=result,
                transport=MerlinTransport.DIRECT,
                serialization=serialization,
            )
        except Exception as exc:
            return MerlinCallResult(
                success=False,
                error=str(exc),
                transport=MerlinTransport.DIRECT,
                serialization=serialization,
            )


class MerlinRestAdapter:
    """REST adapter for MerlinClient."""

    def __init__(self, client: "MerlinClient") -> None:
        self._client = client

    def handle(
        self, method: str, payload: Any = None, *, high_frequency: bool = False
    ) -> MerlinCallResult:
        try:
            if method == "health":
                data = self._client.health()
            elif method == "chat":
                payload = payload or {}
                data = self._client.chat(
                    user_input=payload.get("user_input", ""),
                    user_id=payload.get("user_id", "default"),
                )
            elif method == "list_plugins":
                data = self._client.list_plugins()
            elif method == "run_plugin":
                payload = payload or {}
                data = self._client.run_plugin(
                    name=payload.get("name", ""),
                    payload=payload.get("payload", {}),
                )
            else:
                return MerlinCallResult(
                    success=False,
                    error=f"Unknown method: {method}",
                    transport=MerlinTransport.REST,
                    serialization=MerlinSerialization.JSON,
                )

            return MerlinCallResult(
                success=True,
                data=data,
                transport=MerlinTransport.REST,
                serialization=MerlinSerialization.JSON,
            )
        except Exception as exc:
            return MerlinCallResult(
                success=False,
                error=str(exc),
                transport=MerlinTransport.REST,
                serialization=MerlinSerialization.JSON,
            )


class MerlinDualClient:
    """Dual API client that negotiates between direct and REST calls."""

    def __init__(
        self,
        *,
        rest_adapter: Optional[MerlinRestAdapter] = None,
        direct_router: Optional[MerlinDirectRouter] = None,
        prefer_direct: bool = True,
    ) -> None:
        self._rest_adapter = rest_adapter
        self._direct_router = direct_router
        self._prefer_direct = prefer_direct

    def select_transport(self, mode: str = "auto") -> Optional[MerlinTransport]:
        if mode == "direct":
            return MerlinTransport.DIRECT if self._direct_router else None
        if mode == "rest":
            return MerlinTransport.REST if self._rest_adapter else None

        if self._prefer_direct and self._direct_router:
            return MerlinTransport.DIRECT
        if self._rest_adapter:
            return MerlinTransport.REST
        if self._direct_router:
            return MerlinTransport.DIRECT
        return None

    def call(
        self,
        method: str,
        payload: Any = None,
        *,
        mode: str = "auto",
        high_frequency: bool = False,
    ) -> MerlinCallResult:
        transport = self.select_transport(mode)
        if transport == MerlinTransport.DIRECT and self._direct_router is not None:
            return self._direct_router.handle(
                method, payload, high_frequency=high_frequency
            )
        if transport == MerlinTransport.REST and self._rest_adapter is not None:
            return self._rest_adapter.handle(
                method, payload, high_frequency=high_frequency
            )
        return MerlinCallResult(
            success=False,
            error="No transport available",
            transport=transport or MerlinTransport.REST,
            serialization=select_serialization(high_frequency),
        )
