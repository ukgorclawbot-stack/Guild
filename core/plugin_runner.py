from __future__ import annotations

import argparse
import asyncio
import importlib
import importlib.util
import importlib.metadata
import inspect
import json
import os
from pathlib import Path
import sys
import threading
from typing import Any, Dict, Optional, Tuple, List

from core.plugin_rpc import JsonRpcStream
from core.plugin_manifest import load_manifest
from core.plugin_registry import resolve_plugin_path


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


class HubPluginClient:
    def __init__(self, rpc: JsonRpcStream) -> None:
        self._rpc = rpc

    async def invoke(
        self,
        plugin_id: str,
        command: str,
        args: Optional[Dict[str, Any]] = None,
    ) -> Any:
        return await self._rpc.send_request(
            "hub.plugin.invoke",
            {"plugin_id": plugin_id, "command": command, "args": args or {}},
        )


class HubClient:
    def __init__(self, rpc: JsonRpcStream) -> None:
        self._rpc = rpc
        self.events = HubEventsClient(rpc)
        self.config = HubConfigClient(rpc)
        self.secrets = HubSecretsClient(rpc)
        self.storage = HubStorageClient(rpc)
        self.plugins = HubPluginClient(rpc)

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
        # Source-mode: allow entrypoint to be a python file path.
        # This is used by the hub to run in-tree plugins out-of-process without
        # requiring packaging/installation first.
        candidate_path = Path(entrypoint)
        has_path_sep = "/" in entrypoint or "\\" in entrypoint
        if candidate_path.suffix == ".py" and (
            candidate_path.is_absolute() or has_path_sep
        ):
            candidate_path = candidate_path.resolve()
        if candidate_path.suffix == ".py" and candidate_path.exists():
            module_name = f"aas_source_{candidate_path.stem}"
            if str(candidate_path.parent) not in sys.path:
                sys.path.insert(0, str(candidate_path.parent))
            spec = importlib.util.spec_from_file_location(module_name, candidate_path)
            if spec is None or spec.loader is None:
                raise RuntimeError(f"Failed to load entrypoint file: {entrypoint}")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)  # type: ignore[union-attr]
            # Prefer a standard factory/class rather than the raw module.
            for attr in ("register", "register_plugin", "create_plugin", "Plugin"):
                candidate = getattr(module, attr, None)
                if candidate is not None:
                    return candidate, str(candidate_path)
            return module, str(candidate_path)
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


def _instantiate_plugin(
    obj: Any,
    hub_client: HubClient,
    manifest: Optional[Dict[str, Any]] = None,
) -> Any:
    if inspect.isclass(obj):
        return _call_with_optional_context(obj, hub_client, manifest)
    if callable(obj):
        try:
            return _call_with_optional_context(obj, hub_client, manifest)
        except TypeError:
            return obj
    return obj


def _call_with_optional_context(
    factory: Any,
    hub_client: HubClient,
    manifest: Optional[Dict[str, Any]] = None,
) -> Any:
    """Call a plugin factory/class with best-effort args.

    Supports multiple calling conventions across legacy and modern plugins.
    - keyword-based: (hub=...), (manifest=...)
    - positional: (hub_client)
    - no-args
    """
    try:
        signature = inspect.signature(factory)
    except (TypeError, ValueError):
        return factory()

    kwargs: Dict[str, Any] = {}
    params = signature.parameters
    if "hub" in params:
        kwargs["hub"] = hub_client
    if "manifest" in params:
        kwargs["manifest"] = manifest
    if "plugin_manifest" in params and "manifest" not in kwargs:
        kwargs["plugin_manifest"] = manifest
    if kwargs:
        return factory(**kwargs)

    if len(params) == 1:
        try:
            return factory(hub_client)
        except TypeError:
            if manifest is not None:
                try:
                    return factory(manifest)
                except TypeError:
                    return factory()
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


def _resolve_manifest(plugin_id: Optional[str]) -> Optional[Dict[str, Any]]:
    env_payload = os.getenv("AAS_PLUGIN_MANIFEST")
    if env_payload:
        try:
            return json.loads(env_payload)
        except json.JSONDecodeError:
            return None
    env_path = os.getenv("AAS_PLUGIN_MANIFEST_PATH")
    if env_path:
        path = Path(env_path)
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                return None
    if plugin_id:
        try:
            path = resolve_plugin_path(plugin_id) or (Path("plugins") / plugin_id)
            manifest = load_manifest(path)
            if manifest:
                return manifest
        except Exception:
            return None
    return None


def _capability_names_from_manifest(manifest: Dict[str, Any]) -> List[str]:
    names: List[str] = []
    for capability in manifest.get("capabilities", []):
        if isinstance(capability, dict):
            name = capability.get("name")
        else:
            name = str(capability)
        if name:
            names.append(name)
    return names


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

    def _resolve_pipe(stream: Any) -> Any:
        candidate = stream
        if hasattr(candidate, "buffer"):
            candidate = candidate.buffer
        return candidate

    stdin_stream = _resolve_pipe(sys.stdin)
    stdout_stream = _resolve_pipe(sys.stdout)
    if os.name == "nt":
        stdout_stream = sys.stdout

    if os.name == "nt":

        class _QueueReader:
            def __init__(self, queue: asyncio.Queue) -> None:
                self._queue = queue

            async def readline(self) -> bytes:
                return await self._queue.get()

        queue: asyncio.Queue = asyncio.Queue()

        def _reader_thread() -> None:
            while True:
                line = stdin_stream.readline()
                if not line:
                    asyncio.run_coroutine_threadsafe(queue.put(b""), loop)
                    break
                if isinstance(line, str):
                    line = line.encode("utf-8")
                asyncio.run_coroutine_threadsafe(queue.put(line), loop)

        threading.Thread(target=_reader_thread, daemon=True).start()
        reader = _QueueReader(queue)
    else:
        await loop.connect_read_pipe(lambda: protocol, stdin_stream)

    class _WriteProtocol(asyncio.Protocol):
        pass

    class _FallbackWriter:
        def __init__(self, stream: Any) -> None:
            try:
                self._fd = stream.fileno()
            except Exception:
                self._fd = 1

        def write(self, data: bytes) -> None:
            if isinstance(data, str):
                data = data.encode("utf-8")
            os.write(self._fd, data)

        async def drain(self) -> None:
            return None

    reader_stream: Any = reader
    try:
        write_transport, write_protocol = await loop.connect_write_pipe(
            _WriteProtocol, stdout_stream
        )
        writer: Any = asyncio.StreamWriter(
            write_transport, write_protocol, reader_stream, loop
        )
    except OSError:
        writer = _FallbackWriter(stdout_stream)
    rpc = JsonRpcStream(reader_stream, writer, name="plugin")
    hub_client = HubClient(rpc)

    try:
        entry_obj, entry_value = _load_entrypoint(args.plugin_id, args.entrypoint)
    except Exception as exc:
        print(f"[plugin_runner] Failed to load entrypoint: {exc}", file=sys.stderr)
        return 2

    manifest_payload = _resolve_manifest(args.plugin_id)
    plugin = _instantiate_plugin(entry_obj, hub_client, manifest_payload)
    registry = _collect_registry(plugin)
    plugin_id = (
        getattr(plugin, "id", None)
        or getattr(plugin, "plugin_id", None)
        or args.plugin_id
    )
    version = getattr(plugin, "version", None) or getattr(plugin, "__version__", None)
    # Prefer any manifest discovered from the hub or workspace.
    manifest_payload = manifest_payload or _resolve_manifest(plugin_id)
    capabilities = (
        _capability_names_from_manifest(manifest_payload) if manifest_payload else []
    )
    if not capabilities:
        capabilities = getattr(plugin, "capabilities", None) or []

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
            # Fallback for capability-first plugins that do not expose a command map.
            # This keeps runtime plugins compatible with hub CapabilityRouter which
            # invokes `plugin.command.invoke` using capability names.
            execute_capability = getattr(plugin, "execute_capability", None)
            if callable(execute_capability):
                payload = args or {}
                context = {
                    "capability": name,
                    "source": "plugin_runner",
                    "transport": "runtime",
                }
                try:
                    result = execute_capability(payload, context)
                except TypeError:
                    result = execute_capability(data=payload, context=context)
                return await _maybe_await(result)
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
    if manifest_payload:
        hello["manifest"] = manifest_payload
    await rpc.send_notification("plugin.hello", hello)
    await rpc.handle_incoming()
    return 0


def main() -> int:
    return asyncio.run(run())


if __name__ == "__main__":
    raise SystemExit(main())
if os.name == "nt":
    try:
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    except AttributeError:
        pass
