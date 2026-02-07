"""Property-based tests for plugin consolidation optimization."""

import importlib.util
import time
from pathlib import Path

from hypothesis import given, settings, strategies as st

_ROOT = Path(__file__).resolve().parents[2]
_MODULE_PATH = _ROOT / "core" / "optimization" / "plugin_consolidation.py"
_SPEC = importlib.util.spec_from_file_location(
    "optimization_plugin_consolidation", _MODULE_PATH
)
_module = importlib.util.module_from_spec(_SPEC)
assert _SPEC and _SPEC.loader
_SPEC.loader.exec_module(_module)

PluginCapability = _module.PluginCapability
PluginMetadata = _module.PluginMetadata
ConsolidationEngine = _module.ConsolidationEngine


# Feature: optimization-plan, Property 7: Plugin Consolidation
@given(
    name1=st.text(min_size=1, max_size=12),
    name2=st.text(min_size=1, max_size=12),
    capabilities=st.lists(
        st.text(min_size=1, max_size=10), min_size=1, max_size=5, unique=True
    ),
    dependencies=st.lists(
        st.text(min_size=1, max_size=10), min_size=0, max_size=5, unique=True
    ),
)
@settings(max_examples=100, deadline=None)
def test_plugin_consolidation_property(name1, name2, capabilities, dependencies):
    if name1 == name2:
        return

    caps = [PluginCapability(name=cap, description="") for cap in capabilities]
    deps = set(dependencies)
    now = time.time()

    plugin1 = PluginMetadata(
        name=name1,
        path=f"/tmp/{name1}.py",
        version="1.0.0",
        author="tester",
        description="plugin one",
        capabilities=caps,
        dependencies=deps,
        file_size=1024,
        code_complexity=1.0,
        usage_count=10,
        last_used=now,
    )
    plugin2 = PluginMetadata(
        name=name2,
        path=f"/tmp/{name2}.py",
        version="1.0.0",
        author="tester",
        description="plugin two",
        capabilities=caps,
        dependencies=deps,
        file_size=1024,
        code_complexity=1.0,
        usage_count=10,
        last_used=now,
    )

    engine = ConsolidationEngine()
    recommendations = engine.analyze_consolidation_opportunities([plugin1, plugin2])

    merge_recs = [
        rec
        for rec in recommendations
        if rec.consolidation_type == "merge" and set(rec.plugins) == {name1, name2}
    ]

    assert merge_recs
