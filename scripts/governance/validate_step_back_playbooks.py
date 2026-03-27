#!/usr/bin/env python3
"""Validate step-back fallback playbook bundle coverage and structure."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_FALLBACK_PLAYBOOKS_PATH = Path(
    "config/governance/step_back_fallback_playbooks.json"
)
REQUIRED_FALLBACK_PLAYBOOK_IDS = (
    "network_absence",
    "tool_absence",
    "dependency_absence",
)
DEFAULT_JSON_OUT = Path("artifacts/diagnostics/step_back_playbook_validation.json")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate fallback playbook bundle for step-back orchestration."
    )
    parser.add_argument(
        "--playbooks",
        type=Path,
        default=DEFAULT_FALLBACK_PLAYBOOKS_PATH,
        help=f"Playbook JSON path (default: {DEFAULT_FALLBACK_PLAYBOOKS_PATH}).",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=DEFAULT_JSON_OUT,
        help=f"Output JSON report path (default: {DEFAULT_JSON_OUT}).",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Always return success; useful during staged rollout.",
    )
    return parser.parse_args()


def _load_raw(path: Path) -> dict[str, Any] | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return payload if isinstance(payload, dict) else None


def _load_playbooks(path: Path) -> dict[str, dict[str, Any]]:
    payload = _load_raw(path)
    if not isinstance(payload, dict):
        return {}
    out: dict[str, dict[str, Any]] = {}
    for item in payload.get("playbooks") or []:
        if not isinstance(item, dict):
            continue
        playbook_id = str(item.get("playbookId") or "").strip()
        if not playbook_id:
            continue
        commands = [str(x).strip() for x in (item.get("commands") or []) if str(x).strip()]
        manual_actions = [str(x).strip() for x in (item.get("manualActions") or []) if str(x).strip()]
        out[playbook_id] = {
            "title": str(item.get("title") or "").strip(),
            "summary": str(item.get("summary") or "").strip(),
            "commands": commands,
            "manualActions": manual_actions,
        }
    return out


def main() -> int:
    args = parse_args()
    playbook_path = args.playbooks if args.playbooks.is_absolute() else (Path.cwd() / args.playbooks)

    errors: list[str] = []
    warnings: list[str] = []

    if not playbook_path.exists():
        errors.append(f"playbook file missing: {playbook_path}")
        raw = None
        playbooks: dict[str, dict[str, Any]] = {}
    else:
        raw = _load_raw(playbook_path)
        if raw is None:
            errors.append(f"invalid JSON payload: {playbook_path}")
            playbooks = {}
        else:
            playbooks = _load_playbooks(playbook_path)

    missing_required = [pid for pid in REQUIRED_FALLBACK_PLAYBOOK_IDS if pid not in playbooks]
    if missing_required:
        errors.append(f"missing required playbooks: {', '.join(missing_required)}")

    results: list[dict[str, Any]] = []
    for pid in sorted(playbooks.keys()):
        item = playbooks.get(pid) or {}
        item_errors: list[str] = []

        commands = item.get("commands") or []
        manual_actions = item.get("manualActions") or []
        title = str(item.get("title") or "").strip()
        summary = str(item.get("summary") or "").strip()

        if not title:
            item_errors.append("missing title")
        if not summary:
            item_errors.append("missing summary")
        if not isinstance(commands, list) or len(commands) == 0:
            item_errors.append("missing commands")
        if not isinstance(manual_actions, list) or len(manual_actions) == 0:
            item_errors.append("missing manualActions")

        command_preview = []
        for cmd in commands[:2]:
            text = str(cmd).strip()
            command_preview.append(text)
            if "rg -n" in text and " --" not in text:
                warnings.append(
                    f"{pid}: command may require tighter rg scoping ({text})"
                )

        results.append(
            {
                "playbookId": pid,
                "ok": len(item_errors) == 0,
                "errors": item_errors,
                "commandCount": len(commands) if isinstance(commands, list) else 0,
                "manualActionCount": len(manual_actions) if isinstance(manual_actions, list) else 0,
                "commandPreview": command_preview,
            }
        )
        for msg in item_errors:
            errors.append(f"{pid}: {msg}")

    schema_name = str(raw.get("schemaName") or "") if isinstance(raw, dict) else ""
    schema_version = str(raw.get("schemaVersion") or "") if isinstance(raw, dict) else ""
    if raw is not None and schema_name and schema_name != "StepBackFallbackPlaybooks":
        warnings.append(f"unexpected schemaName: {schema_name}")
    if raw is not None and schema_version and schema_version != "1.0.0":
        warnings.append(f"unexpected schemaVersion: {schema_version}")

    ok = len(errors) == 0
    report = {
        "schemaName": "StepBackPlaybookValidationResult",
        "schemaVersion": "1.0.0",
        "generatedUtc": datetime.now(timezone.utc).isoformat(),
        "source": str(args.playbooks),
        "requiredPlaybooks": list(REQUIRED_FALLBACK_PLAYBOOK_IDS),
        "results": results,
        "warnings": warnings,
        "errors": errors,
        "ok": bool(ok),
    }

    out = args.json_out if args.json_out.is_absolute() else (Path.cwd() / args.json_out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print("step-back-playbook-validation")
    print(f"playbooks: {len(playbooks)}")
    print(f"warnings: {len(warnings)}")
    print(f"errors: {len(errors)}")
    print(f"status: {'ok' if ok else 'failed'}")
    print(f"wrote: {out}")

    if ok or args.report_only:
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
