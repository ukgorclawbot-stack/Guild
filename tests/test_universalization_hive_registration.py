from core.module_hive import ModuleHiveRegistry
from core.plugin_intelligence_mesh import PluginIntelligenceMesh
from core.universalization import UniversalizationService


class DummyHub:
    def __init__(self) -> None:
        self._plugin_mesh = PluginIntelligenceMesh(hub=self)
        self._module_hives = ModuleHiveRegistry(hub=self)

    @property
    def plugin_mesh(self):
        return self._plugin_mesh

    @property
    def module_hives(self):
        return self._module_hives

    @property
    def events(self):
        return None


class DummyPlugin:
    def hello(self, data=None, context=None):
        return {"ok": True, "data": data, "context": context}


def test_universalization_registers_module_hive_component():
    hub = DummyHub()
    service = UniversalizationService(hub=hub)
    manifest = {"name": "demo", "extensions": {"aas": {"hive": "demo"}}}

    wrapped = service.wrap_plugin("demo.plugin", DummyPlugin(), manifest)

    hive = hub.module_hives.hives.get("demo")
    assert hive is not None
    assert "demo.plugin" in hive.components
    assert wrapped is not None
