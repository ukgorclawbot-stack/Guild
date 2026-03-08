from __future__ import annotations

import json
from pathlib import Path

from plugins.capability_miner.plugin import CapabilityMinerPlugin


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_capability_miner_scan_detects_candidates(tmp_path: Path):
    workspace = tmp_path
    aas_root = workspace / "AaroneousAutomationSuite"

    _write(
        aas_root / "plugins" / "existing" / "aas-plugin.json",
        json.dumps(
            {
                "name": "existing",
                "capabilities": [{"name": "cap.mined.library.already_known"}],
            }
        ),
    )

    _write(
        workspace / "Library" / "scripts" / "sample.py",
        """

def latent_function(x, y):
    \"\"\"Potential reusable helper.\"\"\"
    if x > y:
        return x - y
    return y - x


def _private_helper(z):
    return z
""",
    )

    miner = CapabilityMinerPlugin(hub=None)
    miner.workspace_root = workspace

    result = miner.scan(repos=["Library"], include_private=False, max_results=20)

    assert result["ok"] is True
    assert result["candidate_count"] >= 1
    names = {item["function_name"] for item in result["candidates"]}
    assert "latent_function" in names
    assert "_private_helper" not in names


def test_publish_catalog_writes_file(tmp_path: Path):
    workspace = tmp_path
    aas_root = workspace / "AaroneousAutomationSuite"

    _write(
        workspace / "Guild" / "core" / "ops.py",
        """

def reusable_transform(data):
    return {"ok": True, "size": len(data)}
""",
    )

    _write(
        aas_root / "plugins" / "noop" / "aas-plugin.json",
        json.dumps({"name": "noop", "capabilities": []}),
    )

    miner = CapabilityMinerPlugin(hub=None)
    miner.workspace_root = workspace

    out = workspace / "artifacts" / "cap_miner.json"
    result = miner.publish_catalog(
        repos=["Guild"],
        limit=10,
        output_path=str(out),
        register_tools=False,
    )

    assert result["ok"] is True
    assert out.exists()
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["schema"] == "aas.capability-miner.catalog.v1"
    assert payload["proposal_count"] >= 1
