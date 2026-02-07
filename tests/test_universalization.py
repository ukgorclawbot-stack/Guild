import asyncio

import pytest

from core.universalization import UniversalizationService


def _run(coro):
    return asyncio.run(coro)


class DummyLegacyPlugin:
    version = "0.1.0"
    description = "Legacy plugin"

    def hello(self, data=None, context=None):
        return {"status": "ok", "payload": data, "context": context}

    def commands(self):
        return {
            "legacy.echo": lambda payload=None, **kwargs: {
                "status": "ok",
                "echo": payload,
                "extra": kwargs,
            }
        }


def test_universalization_executes_method():
    async def _test():
        service = UniversalizationService()
        wrapped = service.wrap_plugin("legacy", DummyLegacyPlugin(), None)
        result = await wrapped.execute_capability(
            {"data": "ping"}, {"capability": "Hello"}
        )
        assert result["status"] == "ok"
        assert result["payload"]["data"] == "ping"

    _run(_test())


def test_universalization_executes_command():
    async def _test():
        service = UniversalizationService()
        wrapped = service.wrap_plugin("legacy", DummyLegacyPlugin(), None)
        result = await wrapped.execute_capability(
            {"payload": "pong"}, {"capability": "legacy.echo"}
        )
        assert result["status"] == "ok"
        assert result["echo"] == {"payload": "pong"}

    _run(_test())


def test_universalization_missing_capability():
    async def _test():
        service = UniversalizationService()
        wrapped = service.wrap_plugin("legacy", DummyLegacyPlugin(), None)
        with pytest.raises(ValueError):
            await wrapped.execute_capability({}, {"capability": "unknown"})

    _run(_test())
