from __future__ import annotations

import asyncio
import pytest

from core.capability_router import CapabilityRouter
from core.plugin_manager import CapabilityProvider


def _run(coro):
    return asyncio.run(coro)


class _Config:
    def __init__(self, policy: str) -> None:
        self.plugin_execution_policy = policy


class _Runtime:
    def __init__(
        self, *, can_start: bool = True, result=None, error: Exception | None = None
    ):
        self._can_start = can_start
        self._result = result
        self._error = error
        self.invoked = False

    def can_start(self, plugin_id: str) -> bool:
        return self._can_start

    async def invoke_command(self, plugin_id: str, capability: str, args: dict):
        self.invoked = True
        if self._error:
            raise self._error
        return self._result


class _CapabilityRegistry:
    def __init__(self, providers):
        self._providers = providers

    def get_providers(self, name: str):
        return list(self._providers)


class _Plugin:
    def commands(self):
        return {"demo.cap": lambda **_kwargs: {"ok": True, "source": "inproc"}}


class _PluginManager:
    def __init__(self, plugin=None, providers=None):
        self._plugin = plugin
        self.capabilities = _CapabilityRegistry(providers or [])
        self.started = False

    def get_plugin(self, name: str):
        return self._plugin

    async def start_plugin(self, name: str):
        self.started = True
        return self._plugin


class _Hub:
    def __init__(self, *, policy: str, runtime, plugin_manager):
        self.config = _Config(policy)
        self.plugin_runtime = runtime
        self.plugin_manager = plugin_manager
        self.module_registry = None
        self.module_hives = None


def test_runtime_only_policy_invokes_runtime_no_fallback():
    provider = CapabilityProvider(plugin="p1", version="0.0.0")
    runtime = _Runtime(can_start=True, result={"ok": True, "source": "runtime"})
    hub = _Hub(
        policy="runtime_only",
        runtime=runtime,
        plugin_manager=_PluginManager(plugin=_Plugin(), providers=[provider]),
    )
    router = CapabilityRouter(hub)

    result = _run(router.invoke("demo.cap"))
    assert result == {"ok": True, "source": "runtime"}
    assert runtime.invoked is True
    assert hub.plugin_manager.started is False


def test_runtime_only_policy_errors_when_runtime_cannot_start():
    provider = CapabilityProvider(plugin="p1", version="0.0.0")
    runtime = _Runtime(can_start=False, result=None)
    hub = _Hub(
        policy="runtime_only",
        runtime=runtime,
        plugin_manager=_PluginManager(plugin=_Plugin(), providers=[provider]),
    )
    router = CapabilityRouter(hub)

    with pytest.raises(RuntimeError, match="cannot start"):
        _run(router.invoke("demo.cap"))


def test_runtime_only_policy_errors_when_runtime_invoke_fails():
    provider = CapabilityProvider(plugin="p1", version="0.0.0")
    runtime = _Runtime(can_start=True, error=RuntimeError("boom"))
    hub = _Hub(
        policy="runtime_only",
        runtime=runtime,
        plugin_manager=_PluginManager(plugin=_Plugin(), providers=[provider]),
    )
    router = CapabilityRouter(hub)

    with pytest.raises(RuntimeError, match="Runtime-only policy"):
        _run(router.invoke("demo.cap"))


def test_inproc_only_policy_skips_runtime():
    provider = CapabilityProvider(plugin="p1", version="0.0.0")
    runtime = _Runtime(can_start=True, result={"ok": True, "source": "runtime"})
    hub = _Hub(
        policy="inproc_only",
        runtime=runtime,
        plugin_manager=_PluginManager(plugin=_Plugin(), providers=[provider]),
    )
    router = CapabilityRouter(hub)

    result = _run(router.invoke("demo.cap"))
    assert result["source"] == "inproc"
    assert runtime.invoked is False
