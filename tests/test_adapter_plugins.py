import json
import sys
import types
from dataclasses import dataclass
from pathlib import Path

import asyncio
import pytest

from core.unified_plugin_system import PluginManifest, PluginType


@dataclass
class DummyConfig:
    devtoys_enabled: bool = False
    devtoys_sdk_path: str | None = None
    penpot_enabled: bool = False
    penpot_api_key: str | None = None
    penpot_api_url: str | None = None


class DummyHub:
    def __init__(self, config: DummyConfig | None = None):
        self.config = config or DummyConfig()


def _manifest(
    name: str,
    capabilities: list[str] | None = None,
    plugin_type: PluginType = PluginType.UTILITY,
):
    return PluginManifest(
        name=name,
        version="1.0.0",
        description=name,
        plugin_type=plugin_type,
        capabilities=capabilities or ["General"],
        intelligence_enabled=True,
        mesh_integration=True,
    )


def _run(coro):
    return asyncio.run(coro)


def _ensure_package(monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    if name in sys.modules:
        return
    package = types.ModuleType(name)
    package.__path__ = []
    monkeypatch.setitem(sys.modules, name, package)


def _stub_plugin_module(
    monkeypatch: pytest.MonkeyPatch, module_name: str, create_plugin
) -> None:
    package_name = module_name.rsplit(".", 1)[0]
    _ensure_package(monkeypatch, package_name)
    module = types.ModuleType(module_name)
    module.create_plugin = create_plugin
    monkeypatch.setitem(sys.modules, module_name, module)


def test_devtoys_adapter_disabled():
    async def _test():
        from plugins.devtoys.plugin import Plugin as DevToysAdapter

        hub = DummyHub(DummyConfig(devtoys_enabled=False))
        plugin = DevToysAdapter(_manifest("devtoys"), hub)
        await plugin.initialize()
        result = await plugin.execute_capability({}, {"capability": "General"})
        assert result["status"] == "disabled"

    _run(_test())


def test_devtoys_adapter_perform_task(tmp_path: Path):
    async def _test():
        from plugins.devtoys.plugin import Plugin as DevToysAdapter

        cfg = DummyConfig(devtoys_enabled=True, devtoys_sdk_path=str(tmp_path))
        hub = DummyHub(cfg)
        plugin = DevToysAdapter(_manifest("devtoys"), hub)
        await plugin.initialize()
        result = await plugin.execute_capability(
            {"action": "perform_task", "data": "ping"},
            {"capability": "General"},
        )
        assert result["status"] == "success"
        assert result["echo"] == "ping"

    _run(_test())


def test_home_server_adapter_stats():
    async def _test():
        pytest.importorskip("psutil")
        from plugins.home_server.plugin import Plugin as HomeServerAdapter

        plugin = HomeServerAdapter(_manifest("home_server"), DummyHub())
        await plugin.initialize()
        result = await plugin.execute_capability(
            {"action": "stats"}, {"capability": "General"}
        )
        assert "cpu_percent" in result
        assert "memory_percent" in result

    _run(_test())


def test_imitation_learning_adapter_record(tmp_path: Path):
    async def _test():
        from plugins.imitation_learning.plugin import Plugin as ImitationAdapter

        plugin = ImitationAdapter(_manifest("imitation_learning"), DummyHub())
        await plugin.initialize()
        await plugin.execute_capability({"action": "start"}, {"capability": "General"})
        await plugin.execute_capability(
            {"action": "record", "state": {"hp": 1}, "action_data": {"move": "left"}},
            {"capability": "General"},
        )
        target = tmp_path / "imitation.json"
        result = await plugin.execute_capability(
            {"action": "stop", "save_path": str(target)},
            {"capability": "General"},
        )
        assert result["saved_to"] == str(target)
        assert target.exists()
        payload = json.loads(target.read_text(encoding="utf-8"))
        assert payload

    _run(_test())


def test_penpot_adapter_disabled():
    async def _test():
        pytest.importorskip("aiohttp")
        from plugins.penpot.plugin import Plugin as PenpotAdapter

        hub = DummyHub(DummyConfig(penpot_enabled=False))
        plugin = PenpotAdapter(_manifest("penpot"), hub)
        await plugin.initialize()
        result = await plugin.execute_capability({}, {"capability": "General"})
        assert result["status"] == "disabled"

    _run(_test())


def test_penpot_adapter_start_stop():
    async def _test():
        pytest.importorskip("aiohttp")
        from plugins.penpot.plugin import Plugin as PenpotAdapter

        cfg = DummyConfig(
            penpot_enabled=True,
            penpot_api_key="test",
            penpot_api_url="http://localhost",
        )
        hub = DummyHub(cfg)
        plugin = PenpotAdapter(_manifest("penpot"), hub)
        await plugin.initialize()
        start_result = await plugin.execute_capability(
            {"action": "start"}, {"capability": "General"}
        )
        assert start_result["status"] == "started"
        stop_result = await plugin.execute_capability(
            {"action": "stop"}, {"capability": "General"}
        )
        assert stop_result["status"] == "stopped"

    _run(_test())


@pytest.mark.xfail(
    reason="devlibrary_evaluator plugin removed in v1.0.0 baseline; tracked for Phase 3 restoration",
    strict=False,
)
def test_devlibrary_evaluator_capabilities():
    async def _test():
        pytest.importorskip("aiohttp")
        from plugins.devlibrary_evaluator.plugin import Plugin as EvaluatorAdapter

        plugin = EvaluatorAdapter(_manifest("devlibrary_evaluator"), DummyHub())
        await plugin.initialize()
        result = await plugin.execute_capability(
            {"action": "capabilities"}, {"capability": "General"}
        )
        assert "capabilities" in result
        assert result["capabilities"]

    _run(_test())


def test_dance_bot_status():
    async def _test():
        from plugins.dance_bot.plugin import Plugin as DanceBotAdapter

        plugin = DanceBotAdapter(_manifest("dance_bot"), DummyHub())
        await plugin.initialize()
        result = await plugin.execute_capability(
            {"action": "status"}, {"capability": "General"}
        )
        assert "running" in result

    _run(_test())


def test_chimera_automation_delegation(monkeypatch: pytest.MonkeyPatch):
    async def _test():
        from plugins.chimera_automation_enhanced.plugin import Plugin as ChimeraAdapter

        class Stub:
            def __init__(self, name: str):
                self.name = name

            async def initialize(self):
                return True

            async def _execute_capability_impl(
                self, capability_name, data, context, workflow_id=None
            ):
                return {"target": self.name, "capability": capability_name}

        _stub_plugin_module(
            monkeypatch, "plugins.maelstrom.plugin", lambda hub=None: Stub("maelstrom")
        )
        _stub_plugin_module(
            monkeypatch,
            "plugins.home_assistant.plugin",
            lambda hub=None: Stub("home_assistant"),
        )

        plugin = ChimeraAdapter(
            _manifest("chimera_automation_enhanced", plugin_type=PluginType.CHIMERA),
            DummyHub(),
        )
        await plugin.initialize()

        result_home = await plugin.execute_capability(
            {},
            {"capability": "Toggle Device"},
        )
        assert result_home["target"] == "home_assistant"

        result_maelstrom = await plugin.execute_capability(
            {},
            {"capability": "Start Maelstrom"},
        )
        assert result_maelstrom["target"] == "maelstrom"

    _run(_test())


def test_chimera_intelligence_delegation(monkeypatch: pytest.MonkeyPatch):
    async def _test():
        from plugins.chimera_intelligence_enhanced.plugin import (
            Plugin as ChimeraAdapter,
        )

        class Stub:
            def __init__(self, name: str):
                self.name = name

            async def initialize(self):
                return True

            async def _execute_capability_impl(
                self, capability_name, data, context, workflow_id=None
            ):
                return {"target": self.name, "capability": capability_name}

        _stub_plugin_module(
            monkeypatch,
            "plugins.autoscrap_mimic.plugin",
            lambda hub=None: Stub("autoscrap"),
        )
        _stub_plugin_module(
            monkeypatch, "plugins.sysadmin.plugin", lambda hub=None: Stub("sysadmin")
        )

        plugin = ChimeraAdapter(
            _manifest("chimera_intelligence_enhanced", plugin_type=PluginType.CHIMERA),
            DummyHub(),
        )
        await plugin.initialize()

        result_scrape = await plugin.execute_capability(
            {},
            {"capability": "Scrape Url"},
        )
        assert result_scrape["target"] == "autoscrap"

        result_stats = await plugin.execute_capability(
            {},
            {"capability": "Get System Stats"},
        )
        assert result_stats["target"] == "sysadmin"

    _run(_test())


@pytest.mark.xfail(
    reason="chimera unknown adapter dependency graph incomplete in v1.0.0 baseline; tracked for Phase 3 restoration",
    strict=False,
)
def test_chimera_unknown_noop():
    async def _test():
        pytest.importorskip("aiohttp")
        from plugins.chimera_unknown_enhanced.plugin import Plugin as ChimeraAdapter

        plugin = ChimeraAdapter(
            _manifest("chimera_unknown_enhanced", plugin_type=PluginType.CHIMERA),
            DummyHub(),
        )
        await plugin.initialize()
        result = await plugin.execute_capability(
            {"action": "noop"}, {"capability": "unknown"}
        )
        assert result["status"] == "noop"

    _run(_test())
