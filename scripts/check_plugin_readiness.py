from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class ManifestInfo:
    name: str
    path: Path
    manifest_type: str
    entry: Optional[str]
    entry_exists: bool
    raw: Dict[str, Any]


def _read_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _normalize_capabilities(raw: Any) -> List[str]:
    if not raw:
        return []
    if isinstance(raw, list):
        result: List[str] = []
        for item in raw:
            if isinstance(item, dict):
                name = item.get("name")
            else:
                name = str(item).strip()
            if name:
                result.append(name)
        return result
    return []


def _entry_from_manifest(raw: Dict[str, Any]) -> Optional[str]:
    return raw.get("entry") or raw.get("entry_point") or raw.get("path")


def _entry_exists(plugin_dir: Path, entry: Optional[str]) -> bool:
    if not entry:
        return False
    if ":" in entry and "/" not in entry and "\\" not in entry:
        return True
    return (plugin_dir / entry).exists()


def _load_manifest_info(plugin_dir: Path) -> List[ManifestInfo]:
    infos: List[ManifestInfo] = []
    aas_manifest = plugin_dir / "aas-plugin.json"
    if aas_manifest.exists():
        raw = _read_json(aas_manifest)
        entry = _entry_from_manifest(raw)
        infos.append(
            ManifestInfo(
                name=raw.get("name") or plugin_dir.name,
                path=aas_manifest,
                manifest_type="aas-plugin.json",
                entry=entry,
                entry_exists=_entry_exists(plugin_dir, entry),
                raw=raw,
            )
        )
    for candidate in ("plugin.manifest.json", "manifest.json"):
        path = plugin_dir / candidate
        if not path.exists():
            continue
        raw = _read_json(path)
        entry = _entry_from_manifest(raw) or "plugin.py"
        infos.append(
            ManifestInfo(
                name=raw.get("name") or plugin_dir.name,
                path=path,
                manifest_type=path.name,
                entry=entry,
                entry_exists=_entry_exists(plugin_dir, entry),
                raw=raw,
            )
        )
    return infos


def _detect_drift(infos: List[ManifestInfo]) -> List[str]:
    if len(infos) < 2:
        return []
    baseline = infos[0]
    baseline_caps = set(_normalize_capabilities(baseline.raw.get("capabilities")))
    drifts: List[str] = []
    for info in infos[1:]:
        if (baseline.raw.get("name") or baseline.name) != (
            info.raw.get("name") or info.name
        ):
            drifts.append(f"name mismatch ({baseline.path.name} vs {info.path.name})")
        if baseline.raw.get("version") != info.raw.get("version"):
            drifts.append(
                f"version mismatch ({baseline.path.name} vs {info.path.name})"
            )
        if baseline.raw.get("description") != info.raw.get("description"):
            drifts.append(
                f"description mismatch ({baseline.path.name} vs {info.path.name})"
            )
        if _entry_from_manifest(baseline.raw) != _entry_from_manifest(info.raw):
            drifts.append(f"entry mismatch ({baseline.path.name} vs {info.path.name})")
        info_caps = set(_normalize_capabilities(info.raw.get("capabilities")))
        if baseline_caps != info_caps:
            drifts.append(
                f"capabilities mismatch ({baseline.path.name} vs {info.path.name})"
            )
    return drifts


def _should_skip(plugin_dir: Path) -> bool:
    name = plugin_dir.name
    if name.startswith(".") or name.startswith("_") or name == "__pycache__":
        return True
    return False


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate plugin manifests and entry points."
    )
    parser.add_argument(
        "--root",
        default="plugins",
        help="Root directory containing plugin folders.",
    )
    parser.add_argument(
        "--fail-on-drift",
        action="store_true",
        help="Exit non-zero if drift is detected between manifests.",
    )
    args = parser.parse_args()

    root = Path(args.root)
    if not root.exists():
        print(f"[ERROR] Plugin root not found: {root}")
        return 1

    missing_entries: List[Tuple[str, str, str]] = []
    drift_reports: List[str] = []
    scanned = 0

    for plugin_dir in sorted(root.iterdir()):
        if not plugin_dir.is_dir() or _should_skip(plugin_dir):
            continue
        infos = _load_manifest_info(plugin_dir)
        if not infos:
            continue
        scanned += 1
        for info in infos:
            if not info.entry_exists:
                missing_entries.append(
                    (plugin_dir.name, info.manifest_type, info.entry or "<missing>")
                )
        drift = _detect_drift(infos)
        if drift:
            for item in drift:
                drift_reports.append(f"{plugin_dir.name}: {item}")

    print(f"[INFO] Scanned {scanned} plugin directories.")

    if missing_entries:
        print("[ERROR] Missing manifest entry points:")
        for plugin, manifest_type, entry in missing_entries:
            print(f"  - {plugin} ({manifest_type} -> {entry})")
    else:
        print("[OK] All manifest entry points resolved.")

    if drift_reports:
        print("[WARN] Manifest drift detected:")
        for item in drift_reports:
            print(f"  - {item}")

    if missing_entries:
        return 1
    if drift_reports and args.fail_on_drift:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
