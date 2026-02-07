import asyncio

from core.capability_router import CapabilityRouter
from core.module_hive import ModuleHiveRegistry, SwarmPolicy
from core.plugin_intelligence_mesh import PluginCapability


class HubStub:
    def __init__(self, module_hives: ModuleHiveRegistry):
        self.module_hives = module_hives
        self.module_registry = None
        self.plugin_manager = _PluginManagerStub()
        self.plugin_runtime = _PluginRuntimeStub()


def _run(coro):
    return asyncio.run(coro)


class AlphaComponent:
    def commands(self):
        return {"demo.action": self._fail}

    def _fail(self, *args, **kwargs):
        raise RuntimeError("alpha failure")


class BetaComponent:
    def commands(self):
        return {"demo.action": self._success}

    def _success(self, *args, **kwargs):
        return {"ok": True}


class SlowComponent:
    def commands(self):
        return {"demo.timeout": self._slow}

    async def _slow(self, *args, **kwargs):
        await asyncio.sleep(0.2)
        return {"ok": False}


class FastComponent:
    def commands(self):
        return {"demo.timeout": self._fast}

    def _fast(self, *args, **kwargs):
        return {"ok": True}


class _CapabilityRegistryStub:
    def get_providers(self, name: str):
        return []


class _PluginManagerStub:
    def __init__(self) -> None:
        self.capabilities = _CapabilityRegistryStub()

    def get_plugin(self, name: str):
        return None

    async def start_plugin(self, name: str):
        return None


class _PluginRuntimeStub:
    def list_installed(self):
        return {}

    def list_running(self):
        return {}

    def can_start(self, plugin_id: str) -> bool:
        return False

    async def start_plugin(self, plugin_id: str):
        return None

    async def invoke_command(self, plugin_id: str, capability: str, args: dict):
        raise RuntimeError("runtime unavailable")


def test_module_hive_discovery_and_collaboration():
    registry = ModuleHiveRegistry()

    alpha_hive = registry.register_kernel("alpha", object())
    beta_hive = registry.register_kernel("beta", object())

    alpha_hive.register_component(
        "alpha-plugin",
        AlphaComponent(),
        capabilities=[
            PluginCapability(
                name="analyze",
                description="",
                input_schema={"type": "any"},
                output_schema={"type": "any"},
                complexity_level=0.2,
            )
        ],
    )
    beta_hive.register_component(
        "beta-plugin",
        BetaComponent(),
        capabilities=[
            PluginCapability(
                name="transform",
                description="",
                input_schema={"type": "any"},
                output_schema={"type": "any"},
                complexity_level=0.2,
            )
        ],
    )

    discovered = registry.discover("transform")
    assert discovered
    assert discovered[0].module == "beta"
    assert discovered[0].component_id == "beta-plugin"

    responses = registry.request_collaboration(
        requesting_module="alpha",
        capability="transform",
        context={"task": "bridge"},
        broadcast=False,
    )

    assert responses
    assert responses[0]["accepted"] is True
    assert responses[0]["module"] == "beta"
    assert responses[0]["component_id"] == "beta-plugin"


def test_capability_router_falls_back_across_hives():
    registry = ModuleHiveRegistry()

    alpha_hive = registry.register_kernel("alpha", object())
    beta_hive = registry.register_kernel("beta", object())

    alpha_hive.register_component(
        "alpha-plugin",
        AlphaComponent(),
        capabilities=[
            PluginCapability(
                name="demo.action",
                description="",
                input_schema={"type": "any"},
                output_schema={"type": "any"},
                complexity_level=0.2,
            )
        ],
    )
    beta_hive.register_component(
        "beta-plugin",
        BetaComponent(),
        capabilities=[
            PluginCapability(
                name="demo.action",
                description="",
                input_schema={"type": "any"},
                output_schema={"type": "any"},
                complexity_level=0.2,
            )
        ],
    )

    hub = HubStub(registry)
    router = CapabilityRouter(hub)

    result = _run(router.invoke("demo.action"))
    assert result == {"ok": True}


def test_capability_router_respects_timeout():
    policy = SwarmPolicy(invoke_timeout_sec=0.05, max_parallel_invocations=2)
    registry = ModuleHiveRegistry(swarm_policy=policy)

    slow_hive = registry.register_kernel("slow", object())
    fast_hive = registry.register_kernel("fast", object())

    slow_hive.register_component(
        "slow-plugin",
        SlowComponent(),
        capabilities=[
            PluginCapability(
                name="demo.timeout",
                description="",
                input_schema={"type": "any"},
                output_schema={"type": "any"},
                complexity_level=0.2,
            )
        ],
    )
    fast_hive.register_component(
        "fast-plugin",
        FastComponent(),
        capabilities=[
            PluginCapability(
                name="demo.timeout",
                description="",
                input_schema={"type": "any"},
                output_schema={"type": "any"},
                complexity_level=0.2,
            )
        ],
    )

    hub = HubStub(registry)
    router = CapabilityRouter(hub)

    result = _run(router.invoke("demo.timeout"))
    assert result == {"ok": True}


def test_capability_router_hive_policy_override():
    policy = SwarmPolicy(invoke_timeout_sec=0.05, max_parallel_invocations=2)
    registry = ModuleHiveRegistry(swarm_policy=policy)

    slow_hive = registry.register_kernel("slow", object())
    fast_hive = registry.register_kernel("fast", object())

    slow_hive.register_component(
        "slow-plugin",
        SlowComponent(),
        capabilities=[
            PluginCapability(
                name="demo.timeout",
                description="",
                input_schema={"type": "any"},
                output_schema={"type": "any"},
                complexity_level=0.2,
            )
        ],
    )
    fast_hive.register_component(
        "fast-plugin",
        FastComponent(),
        capabilities=[
            PluginCapability(
                name="demo.timeout",
                description="",
                input_schema={"type": "any"},
                output_schema={"type": "any"},
                complexity_level=0.2,
            )
        ],
    )

    registry.update_hive_policy("fast", invoke_timeout_sec=None)

    hub = HubStub(registry)
    router = CapabilityRouter(hub)

    result = _run(router.invoke("demo.timeout"))
    assert result == {"ok": True}
