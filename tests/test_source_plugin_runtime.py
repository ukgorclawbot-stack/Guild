from __future__ import annotations

import sys
from pathlib import Path


def test_plugin_runner_loads_file_entrypoint(tmp_path: Path):
    from core import plugin_runner

    plugin_path = tmp_path / "demo_plugin.py"
    plugin_path.write_text(
        """
class Plugin:
    version = "0.0.1"

def register(hub=None):
    return Plugin()
""".lstrip(),
        encoding="utf-8",
    )

    obj, entry = plugin_runner._load_entrypoint(None, str(plugin_path))
    assert entry.endswith("demo_plugin.py")
    assert callable(obj)


def test_plugin_runtime_resolves_in_tree_source_plugin_spec():
    from core.plugin_runtime import PluginRuntimeManager

    mgr = PluginRuntimeManager(hub=None)
    spec = mgr.resolve_spec("universalization")
    assert spec is not None
    assert spec.plugin_id == "universalization"
    assert Path(spec.python_exe).resolve() == Path(sys.executable).resolve()
    assert spec.entry_point is not None
    assert spec.entry_point.endswith(
        "plugins\\universalization\\plugin.py"
    ) or spec.entry_point.endswith("plugins/universalization/plugin.py")
    assert Path(spec.entry_point).exists()
