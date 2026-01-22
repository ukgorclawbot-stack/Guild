"""Bootstrap helpers for game automation."""

from typing import Dict, List, Any
import json
import os
from loguru import logger

from core.config import AASConfig
from ..control import LocomotionController
from ..adapters.wizard import Wizard101Adapter


def build_locomotion(config: AASConfig) -> LocomotionController:
    return LocomotionController(
        wizard_speed=getattr(config, "wizard_speed", 580.0),
        logging_enabled=getattr(config, "logging_enabled", True),
    )


def build_adapter(hub: Any) -> Wizard101Adapter:
    return Wizard101Adapter(hub=hub)


def load_routes(
    routes_dir: str = "artifacts/routes",
) -> Dict[str, List[Dict[str, float]]]:
    routes: Dict[str, List[Dict[str, float]]] = {}
    if not os.path.exists(routes_dir):
        return routes

    for filename in os.listdir(routes_dir):
        if not filename.endswith(".json"):
            continue
        route_name = filename.replace(".json", "")
        path = os.path.join(routes_dir, filename)
        try:
            with open(path, "r", encoding="utf-8") as handle:
                routes[route_name] = json.load(handle)
            logger.debug(f"Loaded route: {route_name}")
        except Exception as exc:
            logger.warning(f"Failed to load route {route_name}: {exc}")

    return routes
