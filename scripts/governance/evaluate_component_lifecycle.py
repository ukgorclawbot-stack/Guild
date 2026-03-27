#!/usr/bin/env python3
"""Evaluate component lifecycle posture for the superproject."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_REGISTRY = Path("config/governance/components.json")
DEFAULT_POLICY = Path("config/governance/component_lifecycle_policy.json")
DEFAULT_JSON_OUT = Path("artifacts/diagnostics/component_lifecycle_posture.json")
DEFAULT_MARKDOWN_OUT = Path("docs/planning/COMPONENT_LIFECYCLE_POSTURE_LATEST.md")


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve(root: Path, path: Path) -> Path:
    return path if path.is_absolute() else (root / path)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Evaluate lifecycle stage posture for governance components."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root path.",
    )
    parser.add_argument(
        "--registry",
        type=Path,
        default=DEFAULT_REGISTRY,
        help="Component registry JSON path.",
    )
    parser.add_argument(
        "--policy",
        type=Path,
        default=DEFAULT_POLICY,
        help="Lifecycle policy JSON path.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=DEFAULT_JSON_OUT,
        help="JSON report output path.",
    )
    parser.add_argument(
        "--markdown-out",
        type=Path,
        default=DEFAULT_MARKDOWN_OUT,
        help="Markdown report output path.",
    )
    return parser.parse_args()


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _matches(component: dict[str, Any], rule: dict[str, Any]) -> bool:
    when = rule.get("when")
    if not isinstance(when, dict):
        return False

    for key, allowed in when.items():
        values = allowed if isinstance(allowed, list) else [allowed]
        if component.get(key) not in values:
            return False
    return True


def _evaluate_stage(
    component: dict[str, Any], policy: dict[str, Any], valid_stage_ids: set[str]
) -> tuple[str, str | None, str]:
    explicit = str(component.get("lifecycle_stage", "")).strip()
    if explicit and explicit in valid_stage_ids:
        return explicit, None, "explicit"

    for rule in policy.get("mappingRules", []):
        if isinstance(rule, dict) and _matches(component, rule):
            stage = str(rule.get("stage") or "").strip()
            if stage:
                return stage, str(rule.get("id") or "") or None, "mapped"
    return str(policy.get("defaultStage", "incubating")), None, "default"


def _stage_index(policy: dict[str, Any]) -> dict[str, dict[str, Any]]:
    index: dict[str, dict[str, Any]] = {}
    for stage in policy.get("stages", []):
        if not isinstance(stage, dict):
            continue
        sid = str(stage.get("id") or "").strip()
        if sid:
            index[sid] = stage
    return index


def _component_warning(stage: str, component: dict[str, Any]) -> list[str]:
    warnings: list[str] = []
    cid = str(component.get("id", "unknown"))
    notes = str(component.get("notes", ""))

    if stage in {"submodule_candidate", "promoting"} and not notes.strip():
        warnings.append(f"{cid}: promotion-stage component missing migration notes")

    if stage == "deprecating":
        notes_l = notes.lower()
        if (
            "remove after" not in notes_l
            and "sunset" not in notes_l
            and "replace" not in notes_l
        ):
            warnings.append(
                f"{cid}: deprecating component missing remove-after/successor note"
            )

    if stage in {"incubating", "scaffolded"} and component.get("kind") == "submodule":
        warnings.append(
            f"{cid}: submodule classified as early-stage; verify mapping rules"
        )

    return warnings


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines: list[str] = []
    lines.append("# Component Lifecycle Posture (Latest)")
    lines.append("")
    lines.append(f"Generated UTC: {payload['generatedUtc']}")
    lines.append(f"Components evaluated: {payload['componentCount']}")
    lines.append(f"Warnings: {len(payload['warnings'])}")
    lines.append("")
    lines.append("## Stage Distribution")
    lines.append("")
    lines.append("| Stage | Count |")
    lines.append("|---|---:|")
    for item in payload["stageDistribution"]:
        lines.append(f"| `{item['stage']}` | {item['count']} |")

    lines.append("")
    lines.append("## Components")
    lines.append("")
    lines.append(
        "| Component | Kind | Stability | Promotion | Stage | Source | Next action |"
    )
    lines.append("|---|---|---|---|---|---|---|")
    for row in payload["components"]:
        lines.append(
            "| `{}` | `{}` | `{}` | `{}` | `{}` | `{}` | {} |".format(
                row["id"],
                row["kind"],
                row["stability"],
                row["promotionState"],
                row["stage"],
                row["lifecycleSource"],
                row["nextAction"],
            )
        )

    attention = payload.get("attentionQueue", [])
    if attention:
        lines.append("")
        lines.append("## Attention Queue")
        lines.append("")
        for item in attention:
            lines.append(
                f"- `{item['id']}` stage=`{item['stage']}` next_action={item['nextAction']}"
            )

    if payload["warnings"]:
        lines.append("")
        lines.append("## Warnings")
        lines.append("")
        for warning in payload["warnings"]:
            lines.append(f"- {warning}")

    lines.append("")
    lines.append("## Lifecycle Cadence")
    lines.append("")
    lines.append("- Weekly: stage drift review + blocker triage")
    lines.append("- Per release: deprecation window and alias telemetry review")
    lines.append("- Monthly: promotion board and successor confirmation")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    args = parse_args()
    root = args.repo_root.resolve()
    registry_path = _resolve(root, args.registry)
    policy_path = _resolve(root, args.policy)

    if not registry_path.exists():
        raise FileNotFoundError(f"registry missing: {registry_path}")
    if not policy_path.exists():
        raise FileNotFoundError(f"policy missing: {policy_path}")

    registry = _load_json(registry_path)
    policy = _load_json(policy_path)
    stages = _stage_index(policy)
    valid_stage_ids = set(stages.keys())
    hints = policy.get("stageActionHints", {})

    rows: list[dict[str, Any]] = []
    warnings: list[str] = []
    stage_counter: Counter[str] = Counter()

    for component in registry.get("components", []):
        if not isinstance(component, dict):
            continue
        stage, rule_id, stage_source = _evaluate_stage(
            component, policy, valid_stage_ids
        )
        stage_counter[stage] += 1

        stage_meta = stages.get(stage, {})
        label = str(stage_meta.get("label", stage))
        maturity = str(stage_meta.get("maturityBand", "unknown"))
        next_action = str(
            hints.get(stage, "Review lifecycle mapping and define next gate.")
        )

        cid = str(component.get("id", "unknown"))
        cw = _component_warning(stage, component)
        warnings.extend(cw)

        rows.append(
            {
                "id": cid,
                "kind": str(component.get("kind", "")),
                "tier": str(component.get("tier", "")),
                "stability": str(component.get("stability", "")),
                "promotionState": str(component.get("promotion_state", "")),
                "stage": stage,
                "stageLabel": label,
                "maturityBand": maturity,
                "ruleMatched": rule_id,
                "lifecycleSource": stage_source,
                "nextAction": next_action,
                "warnings": cw,
            }
        )

    rows.sort(key=lambda r: (r["stage"], r["id"]))
    attention_queue = [
        {
            "id": row["id"],
            "stage": row["stage"],
            "nextAction": row["nextAction"],
        }
        for row in rows
        if row["stage"]
        in {"submodule_candidate", "promoting", "deprecating", "sunsetting"}
    ]

    payload: dict[str, Any] = {
        "schemaName": "ComponentLifecyclePosture",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "registry": str(registry_path),
        "policy": str(policy_path),
        "componentCount": len(rows),
        "stageDistribution": [
            {"stage": stage, "count": count}
            for stage, count in sorted(stage_counter.items(), key=lambda x: x[0])
        ],
        "warnings": warnings,
        "attentionQueue": attention_queue,
        "components": rows,
    }

    json_out = _resolve(root, args.json_out)
    markdown_out = _resolve(root, args.markdown_out)
    _write_json(json_out, payload)
    _write_markdown(markdown_out, payload)

    print("component-lifecycle-evaluate")
    print(f"components_evaluated: {len(rows)}")
    print(f"warnings: {len(warnings)}")
    print(f"json_report: {json_out}")
    print(f"markdown_report: {markdown_out}")
    print("status: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
