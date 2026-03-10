#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from datetime import datetime
from pathlib import Path


def classify(path: Path) -> str:
    name = path.name.lower()
    if "roadmap" in name:
        return "roadmap"
    if "runbook" in name:
        return "runbook"
    if name == "index.md":
        return "index"
    if name == "agents.md":
        return "agent-guidance"
    if name.endswith(".schema.json"):
        return "contract-schema"
    if "/contracts/examples/" in str(path).replace("\\", "/").lower():
        return "contract-example"
    if name == "registry.json" and "/contracts/" in str(path).replace("\\", "/").lower():
        return "contract-registry"
    return "other"


def repo_owner(path: Path) -> str:
    p = str(path).replace("\\", "/")
    if p.startswith("Library/") or "/Library/" in p:
        return "Library"
    if p.startswith("Merlin/") or "/Merlin/" in p:
        return "Merlin"
    if p.startswith("MyFortress/") or "/MyFortress/" in p:
        return "MyFortress"
    if p.startswith("Maelstrom/") or "/Maelstrom/" in p:
        return "Maelstrom"
    if p.startswith("Workbench/") or "/Workbench/" in p:
        return "Workbench"
    if p.startswith("Guild/") or "/Guild/" in p:
        return "Guild"
    if p.startswith("AndroidApp/") or "/AndroidApp/" in p:
        return "AndroidApp"
    return "AAS"


def gather(repo_root: Path) -> list[Path]:
    first_party_roots = [
        repo_root,
        repo_root / "docs",
        repo_root / "contracts" / "schema",
        repo_root / "Library",
        repo_root / "Guild",
        repo_root / "Merlin",
        repo_root / "Maelstrom",
        repo_root / "MyFortress",
        repo_root / "Workbench",
        repo_root / "AndroidApp",
    ]

    patterns = ["*ROADMAP*.md", "RUNBOOK*.md", "INDEX.md", "AGENTS.md"]

    collected: set[Path] = set()
    for root in first_party_roots:
        if not root.exists():
            continue
        for pat in patterns:
            collected.update(root.rglob(pat))

    # explicit contract roots
    collected.update((repo_root / "contracts" / "schema").glob("*.json"))
    collected.update((repo_root / "Library" / "contracts").rglob("*.json"))

    # Avoid generated or transient roots
    filtered = [
        p for p in collected
        if p.is_file()
        and "/.git/" not in str(p).replace("\\", "/")
        and "/runs/" not in str(p).replace("\\", "/")
        and "/artifacts/" not in str(p).replace("\\", "/")
        and "/aider_repo/" not in str(p).replace("\\", "/")
        and "/_external/" not in str(p).replace("\\", "/")
        and "/_archive/" not in str(p).replace("\\", "/")
        and "/_tmp/" not in str(p).replace("\\", "/")
    ]
    return sorted(filtered)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate omni-map asset inventory")
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--date", type=str, default=datetime.now().strftime("%Y-%m-%d"))
    args = parser.parse_args()

    repo_root = args.repo_root.resolve()
    inventory_dir = repo_root / "docs" / "registry"
    inventory_dir.mkdir(parents=True, exist_ok=True)

    stamp = args.date
    csv_path = inventory_dir / f"OMNI_EXISTING_ASSETS_INVENTORY_{stamp}.csv"
    json_path = inventory_dir / f"OMNI_EXISTING_ASSETS_SUMMARY_{stamp}.json"

    files = gather(repo_root)

    rows = []
    for p in files:
        rel = p.relative_to(repo_root)
        kind = classify(rel)
        owner = repo_owner(rel)
        rows.append(
            {
                "path": str(rel).replace("\\", "/"),
                "type": kind,
                "owner": owner,
                "state": "active" if "imports/aas-floating" not in str(rel).replace("\\", "/") else "reference-only",
            }
        )

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["path", "type", "owner", "state"])
        writer.writeheader()
        writer.writerows(rows)

    by_type = Counter(r["type"] for r in rows)
    by_owner = Counter(r["owner"] for r in rows)
    summary = {
        "generatedUtc": datetime.utcnow().isoformat() + "Z",
        "total": len(rows),
        "byType": dict(sorted(by_type.items())),
        "byOwner": dict(sorted(by_owner.items())),
        "csv": str(csv_path.relative_to(repo_root)).replace("\\", "/"),
    }

    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
