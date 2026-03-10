from __future__ import annotations

import sys
from pathlib import Path
import pytest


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


def test_plugin_runtime_resolves_in_tree_source_plugin_spec(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    import core.plugin_runtime as plugin_runtime
    from core.plugin_runtime import PluginRuntimeManager

    plugin_dir = tmp_path / "universalization"
    plugin_dir.mkdir(parents=True, exist_ok=True)
    plugin_entry = plugin_dir / "plugin.py"
    plugin_entry.write_text(
        """
class Plugin:
    version = "0.0.1"

def register(hub=None):
    return Plugin()
""".lstrip(),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        plugin_runtime,
        "resolve_plugin_path",
        lambda plugin_id: plugin_dir if plugin_id == "universalization" else None,
    )

    mgr = PluginRuntimeManager(hub=None)
    spec = mgr.resolve_spec("universalization")
    assert spec is not None
    assert spec.plugin_id == "universalization"
    assert Path(spec.python_exe).resolve() == Path(sys.executable).resolve()
    assert spec.entry_point is not None
    assert spec.entry_point.endswith("universalization\\plugin.py") or spec.entry_point.endswith(
        "universalization/plugin.py"
    )
    assert Path(spec.entry_point).exists()
