from __future__ import annotations

import asyncio
import inspect
import itertools
import json
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional

JSONRPC_VERSION = "2.0"


@dataclass
class JsonRpcError(Exception):
    code: int
    message: str
    data: Optional[Any] = None


class JsonRpcStream:
    """Line-delimited JSON-RPC 2.0 over asyncio streams."""

    def __init__(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        name: str = "rpc",
    ) -> None:
        self._reader = reader
        self._writer = writer
        self._name = name
        self._handlers: Dict[str, Callable[..., Any]] = {}
        self._pending: Dict[int, asyncio.Future] = {}
        self._counter = itertools.count(1)
        self._write_lock = asyncio.Lock()

    def add_handler(self, method: str, handler: Callable[..., Any]) -> None:
        self._handlers[method] = handler

    async def send_request(self, method: str, params: Any = None) -> Any:
        msg_id = next(self._counter)
        loop = asyncio.get_running_loop()
        future: asyncio.Future = loop.create_future()
        self._pending[msg_id] = future
        await self._write(
            {
                "jsonrpc": JSONRPC_VERSION,
                "id": msg_id,
                "method": method,
                "params": params,
            }
        )
        return await future

    async def send_notification(self, method: str, params: Any = None) -> None:
        await self._write(
            {"jsonrpc": JSONRPC_VERSION, "method": method, "params": params}
        )

    async def handle_incoming(self) -> None:
        try:
            while True:
                line = await self._reader.readline()
                if not line:
                    break
                try:
                    message = json.loads(line.decode("utf-8"))
                except json.JSONDecodeError:
                    await self._send_error(None, -32700, "Parse error")
                    continue
                await self._handle_message(message)
        finally:
            # If the stream closes, fail any pending requests so callers do not hang.
            pending = list(self._pending.items())
            self._pending.clear()
            for msg_id, future in pending:
                if future.done():
                    continue
                future.set_exception(
                    RuntimeError(f"RPC stream closed (pending id={msg_id})")
                )

    async def _handle_message(self, message: Dict[str, Any]) -> None:
        if "method" in message:
            await self._handle_request(message)
            return
        if "id" in message:
            await self._handle_response(message)

    async def _handle_response(self, message: Dict[str, Any]) -> None:
        msg_id = message.get("id")
        if msg_id is None:
            return
        future = self._pending.pop(msg_id, None)
        if future is None:
            return
        if "error" in message:
            err = message["error"]
            future.set_exception(
                JsonRpcError(
                    code=err.get("code", -32000),
                    message=err.get("message", "Server error"),
                    data=err.get("data"),
                )
            )
            return
        future.set_result(message.get("result"))

    async def _handle_request(self, message: Dict[str, Any]) -> None:
        method_raw = message.get("method")
        params = message.get("params")
        msg_id = message.get("id")
        if not isinstance(method_raw, str) or not method_raw:
            if msg_id is not None:
                await self._send_error(msg_id, -32600, "Invalid Request")
            return
        method: str = method_raw
        handler = self._handlers.get(method)
        if handler is None:
            if msg_id is not None:
                await self._send_error(msg_id, -32601, "Method not found")
            return
        try:
            result = await _invoke_handler(handler, params)
            if msg_id is not None:
                await self._write(
                    {"jsonrpc": JSONRPC_VERSION, "id": msg_id, "result": result}
                )
        except JsonRpcError as exc:
            if msg_id is not None:
                await self._send_error(msg_id, exc.code, exc.message, exc.data)
        except Exception as exc:
            if msg_id is not None:
                await self._send_error(msg_id, -32603, "Internal error", str(exc))

    async def _send_error(
        self, msg_id: Optional[int], code: int, message: str, data: Any = None
    ) -> None:
        payload = {"code": code, "message": message}
        if data is not None:
            payload["data"] = data
        await self._write({"jsonrpc": JSONRPC_VERSION, "id": msg_id, "error": payload})

    async def _write(self, message: Dict[str, Any]) -> None:
        payload = json.dumps(message, separators=(",", ":"), ensure_ascii=False)
        async with self._write_lock:
            self._writer.write((payload + "\n").encode("utf-8"))
            await self._writer.drain()


async def _invoke_handler(handler: Callable[..., Any], params: Any) -> Any:
    if params is None:
        result = handler()
    elif isinstance(params, list):
        result = handler(*params)
    elif isinstance(params, dict):
        try:
            result = handler(**params)
        except TypeError:
            result = handler(params)
    else:
        result = handler(params)
    if asyncio.iscoroutine(result) or inspect.isawaitable(result):
        return await result
    return result
