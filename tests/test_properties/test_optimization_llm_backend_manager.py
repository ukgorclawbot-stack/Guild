"""Property-based tests for LLM backend manager optimization."""

import asyncio
import importlib.util
from pathlib import Path

from hypothesis import given, settings, strategies as st

_ROOT = Path(__file__).resolve().parents[2]
_MODULE_PATH = _ROOT / "core" / "optimization" / "llm_backend_manager.py"
_SPEC = importlib.util.spec_from_file_location(
    "optimization_llm_backend_manager", _MODULE_PATH
)
_module = importlib.util.module_from_spec(_SPEC)
assert _SPEC and _SPEC.loader
_SPEC.loader.exec_module(_module)

BackendConfiguration = _module.BackendConfiguration
BackendState = _module.BackendState
DynamicLLMBackendManager = _module.DynamicLLMBackendManager


class StubBackendLoader:
    async def load_backend(self, config):
        return object(), 0.0

    async def unload_backend(self, backend_name, instance):
        return None


@st.composite
def backend_sets(draw):
    names = draw(
        st.lists(st.text(min_size=1, max_size=10), min_size=1, max_size=5, unique=True)
    )
    if len(names) == 1:
        requested = {names[0]}
    else:
        indices = draw(st.sets(st.integers(min_value=0, max_value=len(names) - 1)))
        requested = {names[i] for i in indices}
    return names, requested


# Feature: optimization-plan, Property 8: Lazy LLM Backend Loading
@given(data=backend_sets())
@settings(max_examples=50, deadline=None)
def test_lazy_llm_backend_loading_property(data):
    names, requested = data

    async def _run():
        manager = DynamicLLMBackendManager(memory_limit_mb=2048.0)
        manager.backend_loader = StubBackendLoader()
        manager.memory_monitor.can_load_backend = lambda name: True
        manager._estimate_backend_memory_usage = lambda name: 64.0

        for name in names:
            config = BackendConfiguration(
                name=name,
                module_path="dummy.module",
                class_name="Dummy",
                preload=False,
                warmup_requests=0,
            )
            manager.register_backend(config)

        for name in requested:
            await manager.get_backend(name)

        states = {name: manager.backends[name].state for name in names}
        return states

    states = asyncio.run(_run())

    for name, state in states.items():
        if name in requested:
            assert state == BackendState.LOADED
        else:
            assert state == BackendState.UNLOADED
