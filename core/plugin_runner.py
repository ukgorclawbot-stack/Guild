from __future__ import annotations

import argparse
import asyncio
import importlib
import importlib.metadata
import inspect
import sys
from typing import Any, Dict, Optional, Tuple

from core.plugin_rpc import JsonRpcStream


class HubEventsClient:
    def __init__(self, rpc: JsonRpcStream) -> None:
        self._rpc = rpc

    async def emit(
        self,
        name: str,
        payload: Optional[Dict[str, Any]] = None,
        severity: str = "info",
        trace_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
    ) -> Any:
        return await self._rpc.send_request(
            "hub.events.emit",
            {
                "name": name,
                "payload": payload or {},
                "severity": severity,
                "trace_id": trace_id,
                "correlation_id": correlation_id,
            },
        )


class HubConfigClient:
    def __init__(self, rpc: JsonRpcStream) -> None:
        self._rpc = rpc

    async def get(self, key: Optional[str] = None) -> Any:
        return await self._rpc.send_request("hub.config.get", {"key": key})


class HubSecretsClient:
    def __init__(self, rpc: JsonRpcStream) -> None:
        self._rpc = rpc

    async def get(self, name: str) -> Any:
        return await self._rpc.send_request("hub.secrets.get", {"name": name})


class HubStorageClient:
    def __init__(self, rpc: JsonRpcStream) -> None:
        self._rpc = rpc

    async def kv_get(self, key: str) -> Any:
        return await self._rpc.send_request("hub.storage.kv_get", {"key": key})

    async def kv_put(
        self,
        key: str,
        value: Any,
        value_type: Optional[str] = None,
        description: Optional[str] = None,
    ) -> Any:
        return await self._rpc.send_request(
            "hub.storage.kv_put",
            {
                "key": key,
                "value": value,
                "value_type": value_type,
                "description": description,
            },
        )


class HubClient:
    def __init__(self, rpc: JsonRpcStream) -> None:
        self._rpc = rpc
        self.events = HubEventsClient(rpc)
        self.config = HubConfigClient(rpc)
        self.secrets = HubSecretsClient(rpc)
        self.storage = HubStorageClient(rpc)

    async def log(
        self,
        level: str,
        message: str,
        fields: Optional[Dict[str, Any]] = None,
    ) -> Any:
        return await self._rpc.send_request(
            "hub.log", {"level": level, "message": message, "fields": fields}
        )


def _load_entrypoint(
    plugin_id: Optional[str], entrypoint: Optional[str]
) -> Tuple[Any, str]:
    if entrypoint:
        if ":" in entrypoint:
            module_name, attr = entrypoint.split(":", 1)
            module = importlib.import_module(module_name)
            return getattr(module, attr), entrypoint
        eps = importlib.metadata.entry_points(group="aas.plugins")
        match = next((ep for ep in eps if ep.name == entrypoint), None)
        if not match:
            match = next((ep for ep in eps if ep.value == entrypoint), None)
        if not match:
            raise RuntimeError(f"Entry point not found: {entrypoint}")
        return match.load(), match.value

    eps = importlib.metadata.entry_points(group="aas.plugins")
    match = None
    if plugin_id:
        match = next((ep for ep in eps if ep.name == plugin_id), None)
    if match is None and len(eps) == 1:
        match = list(eps)[0]
    if match is None:
        raise RuntimeError("No aas.plugins entry point found")
    return match.load(), match.value


def _instantiate_plugin(obj: Any, hub_client: HubClient) -> Any:
    if inspect.isclass(obj):
        return _call_with_optional_hub(obj, hub_client)
    if callable(obj):
        try:
            return _call_with_optional_hub(obj, hub_client)
        except TypeError:
            return obj
    return obj


def _call_with_optional_hub(factory: Any, hub_client: HubClient) -> Any:
    try:
        signature = inspect.signature(factory)
    except (TypeError, ValueError):
        return factory()

    if len(signature.parameters) == 1:
        try:
            return factory(hub_client)
        except TypeError:
            return factory()
    return factory()


def _call_optional(handler: Any, *args: Any, **kwargs: Any) -> Any:
    if handler is None:
        return None
    try:
        return handler(*args, **kwargs)
    except TypeError:
        return handler()


def _collect_registry(plugin: Any) -> Dict[str, Dict[str, Any]]:
    registry: Dict[str, Dict[str, Any]] = {"commands": {}, "jobs": {}, "ui": {}}
    commands = getattr(plugin, "commands", None)
    if callable(commands):
        commands = commands()
    if isinstance(commands, dict):
        registry["commands"].update(commands)

    jobs = getattr(plugin, "jobs", None)
    if callable(jobs):
        jobs = jobs()
    if isinstance(jobs, dict):
        registry["jobs"].update(jobs)

    ui = getattr(plugin, "ui", None)
    if callable(ui):
        ui = ui()
    if isinstance(ui, dict):
        registry["ui"].update(ui)

    for attr in dir(plugin):
        value = getattr(plugin, attr)
        command_name = getattr(value, "_aas_command", None)
        if command_name:
            registry["commands"][command_name] = value
        job_name = getattr(value, "_aas_job", None)
        if job_name:
            registry["jobs"][job_name] = value
    return registry


async def _maybe_await(result: Any) -> Any:
    if asyncio.iscoroutine(result) or inspect.isawaitable(result):
        return await result
    return result


async def run() -> int:
    parser = argparse.ArgumentParser(description="AAS Plugin Runner")
    parser.add_argument("--plugin-id", dest="plugin_id", default=None)
    parser.add_argument("--entrypoint", dest="entrypoint", default=None)
    args = parser.parse_args()

    loop = asyncio.get_running_loop()
    reader = asyncio.StreamReader()
    protocol = asyncio.StreamReaderProtocol(reader)
    await loop.connect_read_pipe(lambda: protocol, sys.stdin)

    class _WriteProtocol(asyncio.Protocol):
        pass

    write_transport, write_protocol = await loop.connect_write_pipe(
        _WriteProtocol, sys.stdout
    )
    writer = asyncio.StreamWriter(write_transport, write_protocol, reader, loop)
    rpc = JsonRpcStream(reader, writer, name="plugin")
    hub_client = HubClient(rpc)

    try:
        entry_obj, entry_value = _load_entrypoint(args.plugin_id, args.entrypoint)
    except Exception as exc:
        print(f"[plugin_runner] Failed to load entrypoint: {exc}", file=sys.stderr)
        return 2

    plugin = _instantiate_plugin(entry_obj, hub_client)
    registry = _collect_registry(plugin)
    plugin_id = (
        getattr(plugin, "id", None)
        or getattr(plugin, "plugin_id", None)
        or args.plugin_id
    )
    version = getattr(plugin, "version", None) or getattr(plugin, "__version__", None)
    capabilities = getattr(plugin, "capabilities", None) or []

    if not hasattr(plugin, "hub"):
        setattr(plugin, "hub", hub_client)
    else:
        try:
            plugin.hub = hub_client
        except Exception:
            pass
    if hasattr(plugin, "set_hub"):
        try:
            plugin.set_hub(hub_client)
        except Exception:
            pass

    async def plugin_health() -> Dict[str, Any]:
        handler = getattr(plugin, "health", None)
        if handler:
            return await _maybe_await(_call_optional(handler))
        return {"ok": True}

    async def plugin_commands_list() -> Dict[str, Any]:
        return {"commands": sorted(registry["commands"].keys())}

    async def plugin_command_invoke(
        name: str, args: Optional[Dict[str, Any]] = None
    ) -> Any:
        handler = registry["commands"].get(name)
        if handler is None:
            raise RuntimeError(f"Unknown command: {name}")
        params = args or {}
        try:
            result = handler(**params)
        except TypeError:
            result = handler(params)
        return await _maybe_await(result)

    async def plugin_jobs_run(
        job_id: str, payload: Optional[Dict[str, Any]] = None
    ) -> Any:
        handler = registry["jobs"].get(job_id)
        if handler is None:
            raise RuntimeError(f"Unknown job: {job_id}")
        params = payload or {}
        try:
            result = handler(**params)
        except TypeError:
            result = handler(params)
        return await _maybe_await(result)

    async def plugin_ui_describe() -> Dict[str, Any]:
        return {"ui": registry["ui"]}

    async def plugin_shutdown() -> Dict[str, Any]:
        handler = getattr(plugin, "on_stop", None) or getattr(plugin, "shutdown", None)
        if handler:
            await _maybe_await(_call_optional(handler))
        return {"ok": True}

    rpc.add_handler("plugin.health", plugin_health)
    rpc.add_handler("plugin.commands.list", plugin_commands_list)
    rpc.add_handler("plugin.command.invoke", plugin_command_invoke)
    rpc.add_handler("plugin.jobs.run", plugin_jobs_run)
    rpc.add_handler("plugin.ui.describe", plugin_ui_describe)
    rpc.add_handler("plugin.shutdown", plugin_shutdown)

    start_handler = getattr(plugin, "on_start", None) or getattr(plugin, "setup", None)
    if start_handler:
        await _maybe_await(_call_optional(start_handler))

    hello = {
        "id": plugin_id,
        "version": version,
        "entrypoint": entry_value,
        "capabilities": capabilities,
        "commands": sorted(registry["commands"].keys()),
        "jobs": sorted(registry["jobs"].keys()),
    }
    await rpc.send_notification("plugin.hello", hello)
    await rpc.handle_incoming()
    return 0


def main() -> int:
    return asyncio.run(run())


if __name__ == "__main__":
    raise SystemExit(main())
