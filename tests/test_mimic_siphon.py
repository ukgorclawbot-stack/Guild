from __future__ import annotations

import asyncio
import json
import tempfile
import unittest
from pathlib import Path

from core.plugin_manifest import load_manifest
from core.mimic_siphon import siphon_feature
from plugins.mimic_siphon.plugin import register


class MimicSiphonTests(unittest.TestCase):
    def test_mimic_siphon_manifest_exposes_capability(self) -> None:
        manifest = load_manifest(Path("plugins/mimic_siphon"))

        self.assertIsNotNone(manifest)
        capability_names = [cap["name"] for cap in manifest["capabilities"]]
        self.assertIn("mimic.siphon_feature", capability_names)

    def test_siphon_feature_creates_standard_plugin_scaffold(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            plugin_root = Path(tmpdir)

            result = asyncio.run(
                siphon_feature(
                    source_description="Create a quest helper plugin",
                    target_name="Quest Helper",
                    plugin_dir=plugin_root,
                    master_adapter=False,
                )
            )

            self.assertEqual(result["status"], "success")
            plugin_path = Path(result["path"])
            self.assertTrue(plugin_path.exists())
            self.assertEqual(plugin_path.name, "mimic_quest_helper")

            manifest = json.loads(
                (plugin_path / "plugin.manifest.json").read_text(encoding="utf-8")
            )
            self.assertEqual(manifest["pluginId"], "mimic_quest_helper")
            self.assertEqual(manifest["entryPoint"], "main.py")
            self.assertTrue((plugin_path / "main.py").exists())

    def test_plugin_routes_requests_to_core_siphon_feature(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            plugin = register()

            result = asyncio.run(
                plugin.siphon_feature(
                    {
                        "source_description": "Mirror this feature into a plugin",
                        "target_name": "Mirror Tool",
                        "plugin_dir": tmpdir,
                        "master_adapter": False,
                    }
                )
            )

            self.assertEqual(result["status"], "success")
            self.assertTrue(Path(result["path"]).exists())


if __name__ == "__main__":
    unittest.main()
