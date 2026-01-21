from __future__ import annotations

from aas_plugin_sdk import PluginBase, command, job


class ExamplePlugin(PluginBase):
    id = "example_plugin"
    name = "Example Plugin"
    version = "0.1.0"
    capabilities = ["commands", "jobs"]

    async def on_start(self) -> None:
        await self.hub.log("info", "Example plugin started")

    async def on_stop(self) -> None:
        await self.hub.log("info", "Example plugin stopped")

    @command("example.ping")
    async def ping(self) -> dict:
        return {"ok": True}

    @job("example.heartbeat")
    async def heartbeat(self) -> dict:
        await self.hub.events.emit("example.heartbeat", {"ok": True})
        return {"ok": True}


plugin = ExamplePlugin()
