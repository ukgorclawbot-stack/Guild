"""Action catalog and taxonomy for game automation."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Tuple


@dataclass(frozen=True)
class ActionDefinition:
    name: str
    category: str
    description: str = ""
    aliases: Tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class ActionTaxonomy:
    name: str
    category: str
    description: str = ""


class ActionCatalog:
    """Registry of supported action definitions."""

    def __init__(self) -> None:
        self._by_name: Dict[str, ActionDefinition] = {}
        self._aliases: Dict[str, str] = {}

    def register(self, definition: ActionDefinition) -> None:
        key = definition.name.lower()
        self._by_name[key] = definition
        for alias in definition.aliases:
            self._aliases[alias.lower()] = key

    def register_all(self, definitions: Iterable[ActionDefinition]) -> None:
        for definition in definitions:
            self.register(definition)

    def resolve(self, name: Optional[str]) -> Optional[ActionDefinition]:
        if not name:
            return None
        key = name.lower().strip().replace(" ", "_")
        resolved = self._aliases.get(key, key)
        return self._by_name.get(resolved)

    def list(self) -> List[ActionTaxonomy]:
        return [
            ActionTaxonomy(
                name=definition.name,
                category=definition.category,
                description=definition.description,
            )
            for definition in sorted(self._by_name.values(), key=lambda item: item.name)
        ]


def build_default_action_catalog() -> ActionCatalog:
    catalog = ActionCatalog()
    catalog.register_all(
        [
            ActionDefinition(
                name="move",
                category="movement",
                description="Move to a coordinate",
                aliases=("move_to", "goto", "go_to", "walk_to"),
            ),
            ActionDefinition(
                name="follow_route",
                category="movement",
                description="Follow a named route",
                aliases=("route", "follow", "patrol"),
            ),
            ActionDefinition(
                name="press",
                category="input",
                description="Press a key or direction",
                aliases=("send_key", "keypress", "key_press"),
            ),
            ActionDefinition(
                name="click",
                category="ui",
                description="Click a UI element or coordinate",
                aliases=("tap", "mouse_click"),
            ),
            ActionDefinition(
                name="wait",
                category="ui",
                description="Wait for a duration",
                aliases=("delay", "pause"),
            ),
            ActionDefinition(
                name="interact",
                category="interaction",
                description="Interact with the current target",
                aliases=("use", "talk", "collect"),
            ),
            ActionDefinition(
                name="attack",
                category="combat",
                description="Attack a target",
                aliases=("hit", "strike"),
            ),
            ActionDefinition(
                name="cast_spell",
                category="combat",
                description="Cast a spell by name",
                aliases=("spell", "cast"),
            ),
            ActionDefinition(
                name="open_menu",
                category="ui",
                description="Open a UI menu",
                aliases=("menu_open", "ui_open"),
            ),
            ActionDefinition(
                name="close_menu",
                category="ui",
                description="Close a UI menu",
                aliases=("menu_close", "ui_close"),
            ),
            ActionDefinition(
                name="toggle_menu",
                category="ui",
                description="Toggle a UI menu open/close",
                aliases=("menu_toggle", "ui_toggle"),
            ),
            ActionDefinition(
                name="navigate_menu",
                category="ui",
                description="Navigate UI menus with directional input",
                aliases=("menu_nav", "ui_nav", "navigate_ui"),
            ),
            ActionDefinition(
                name="scroll",
                category="ui",
                description="Scroll a UI pane",
                aliases=("scroll_ui", "scroll_menu", "page_scroll"),
            ),
            ActionDefinition(
                name="select_menu",
                category="ui",
                description="Select a UI menu item",
                aliases=("menu_select", "ui_select", "select_item"),
            ),
            ActionDefinition(
                name="confirm",
                category="ui",
                description="Confirm a UI selection",
                aliases=("accept", "ok", "enter"),
            ),
            ActionDefinition(
                name="cancel",
                category="ui",
                description="Cancel or back out of a UI prompt",
                aliases=("back", "escape", "esc"),
            ),
            ActionDefinition(
                name="open_settings",
                category="ui",
                description="Open settings menu",
                aliases=("settings_open", "menu_settings"),
            ),
            ActionDefinition(
                name="close_settings",
                category="ui",
                description="Close settings menu",
                aliases=("settings_close",),
            ),
        ]
    )
    return catalog
