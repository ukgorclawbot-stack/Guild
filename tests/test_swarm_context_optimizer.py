from __future__ import annotations

import asyncio
import unittest
from pathlib import Path

from core.plugin_manifest import load_manifest
from core.swarm_context_optimizer import adapt_swarm_strategy_selection
from plugins.swarm_context_optimizer.plugin import register


class SwarmContextOptimizerTests(unittest.TestCase):
    def test_swarm_context_optimizer_manifest_exposes_capability(self) -> None:
        manifest = load_manifest(Path("plugins/swarm_context_optimizer"))

        self.assertIsNotNone(manifest)
        capability_names = [cap["name"] for cap in manifest["capabilities"]]
        self.assertIn("swarm.context.optimize", capability_names)

    def test_adapt_swarm_strategy_selection_returns_serialized_strategies(self) -> None:
        result = asyncio.run(
            adapt_swarm_strategy_selection(
                context_snapshot={
                    "player_hp": 75,
                    "player_mp": 40,
                    "enemies": [{"name": "blocker", "hp": 30, "power": 20}],
                    "items": [{"name": "patch", "type": "fix"}],
                    "objectives": ["clear blockers"],
                    "environment": {"mode": "ci"},
                },
                objective_specs=[
                    {"objective_type": "efficiency", "weight": 1.0},
                    {"objective_type": "safety", "weight": 0.7},
                ],
                context_changes={"threat_level": 0.5, "resource_availability": 0.6},
            )
        )

        self.assertTrue(result["ok"])
        self.assertIn("adaptation_success", result)
        self.assertGreaterEqual(len(result["strategies"]), 1)
        strategy = result["strategies"][0]
        self.assertIn("actions", strategy)
        self.assertIn("confidence", strategy)
        self.assertIn("risk_level", strategy)

    def test_plugin_routes_requests_to_core_optimizer(self) -> None:
        plugin = register()

        result = asyncio.run(
            plugin.optimize_context(
                {
                    "context_snapshot": {
                        "player_hp": 60,
                        "player_mp": 30,
                        "enemies": [{"name": "incident", "hp": 25, "power": 15}],
                    },
                    "objective_specs": [
                        {"objective_type": "efficiency", "weight": 1.0}
                    ],
                    "context_changes": {"threat_level": 0.4},
                }
            )
        )

        self.assertTrue(result["ok"])
        self.assertGreaterEqual(len(result["strategies"]), 1)


if __name__ == "__main__":
    unittest.main()
