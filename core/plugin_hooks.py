"""Pluggy hook specifications for AAS plugins."""

from typing import Any

import pluggy

hookspec = pluggy.HookspecMarker("aas")
hookimpl = pluggy.HookimplMarker("aas")


class AASHookSpec:
    @hookspec
    def plugin_setup(self, plugin: Any, hub: Any) -> None:
        """Called when a plugin is being started."""

    @hookspec
    def plugin_shutdown(self, plugin: Any, hub: Any) -> None:
        """Called when a plugin is being stopped."""

    @hookspec
    def on_event(self, envelope: Any) -> None:
        """Receive a broadcast event envelope."""
