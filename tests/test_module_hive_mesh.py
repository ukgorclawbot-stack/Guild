from core.module_hive import ModuleHiveRegistry
from core.plugin_intelligence_mesh import PluginIntelligenceMesh


class DummyHub:
    def __init__(self) -> None:
        self._plugin_mesh = PluginIntelligenceMesh(hub=self)

    @property
    def plugin_mesh(self):
        return self._plugin_mesh

    @property
    def events(self):
        return None


class MeshComponent:
    def ping(self):
        return "pong"


def test_module_hive_registers_global_mesh_node():
    hub = DummyHub()
    registry = ModuleHiveRegistry(hub=hub)
    hive = registry.get_or_create("alpha")

    hive.register_component(
        "alpha-plugin", MeshComponent(), capabilities=[{"name": "alpha.ping"}]
    )

    node = hub.plugin_mesh.nodes.get("hive:alpha")
    assert node is not None
    cap_names = {cap.name for cap in node.capabilities}
    assert "alpha.ping" in cap_names
