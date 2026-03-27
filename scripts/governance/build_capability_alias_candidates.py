#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _tokenize_capability(capability: str) -> List[str]:
    return re.findall(r"[a-z0-9]+", capability.lower())


def _format_hint(capability: str) -> str:
    value = capability.strip()
    if re.fullmatch(r"[a-z0-9]+(\.[a-z0-9]+)+", value):
        return "dot_canonical_like"
    if re.fullmatch(r"[a-z0-9]+(_[a-z0-9]+)+", value):
        return "snake_case"
    if " " in value:
        return "spaced_words"
    if re.fullmatch(r"[A-Za-z0-9]+", value):
        return "single_token_or_camel"
    return "mixed"


def _suggest_canonical(capability: str) -> Tuple[str, float, str]:
    value = capability.strip()
    tokens = _tokenize_capability(value)
    if not tokens:
        return "unknown.capability", 0.2, "No alphanumeric tokens found; fallback alias."

    suggested = ".".join(tokens)
    hint = _format_hint(value)

    if hint == "dot_canonical_like" and value == suggested:
        return suggested, 0.45, "Already dot-form; keep as candidate for canonical review."
    if hint in {"snake_case", "spaced_words"}:
        return suggested, 0.9, "Direct separator normalization to dot-form."
    if hint == "single_token_or_camel":
        return suggested, 0.75, "Lowercase normalization for single/camel token form."
    return suggested, 0.65, "Mixed-form normalization with punctuation collapse."


def _load_payload(path: Path) -> Dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SystemExit(f"error: input report not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise SystemExit(f"error: invalid JSON in input report: {exc}") from exc
    if not isinstance(payload, dict):
        raise SystemExit("error: input report payload must be a JSON object")
    return payload


def build_candidates(
    payload: Dict[str, Any],
    *,
    max_candidates: int,
) -> Dict[str, Any]:
    unmapped = payload.get("unmapped_examples", [])
    if not isinstance(unmapped, list):
        raise SystemExit("error: unmapped_examples must be a JSON array")

    grouped: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {
            "occurrenceCount": 0,
            "components": set(),
            "manifests": set(),
        }
    )

    for row in unmapped:
        if not isinstance(row, dict):
            continue
        capability = str(row.get("capability", "")).strip()
        if not capability:
            continue
        entry = grouped[capability]
        entry["occurrenceCount"] += 1
        component = str(row.get("component", "")).strip()
        manifest = str(row.get("manifest", "")).strip()
        if component:
            entry["components"].add(component)
        if manifest:
            entry["manifests"].add(manifest)

    candidates: List[Dict[str, Any]] = []
    for capability, details in grouped.items():
        suggested, confidence, rationale = _suggest_canonical(capability)
        candidates.append(
            {
                "capability": capability,
                "suggestedCanonical": suggested,
                "confidence": round(float(confidence), 2),
                "formatHint": _format_hint(capability),
                "occurrenceCount": int(details["occurrenceCount"]),
                "components": sorted(str(x) for x in details["components"]),
                "manifests": sorted(str(x) for x in details["manifests"]),
                "rationale": rationale,
            }
        )

    candidates.sort(
        key=lambda row: (
            -int(row.get("occurrenceCount", 0)),
            str(row.get("capability", "")).lower(),
        )
    )
    candidates = candidates[: max(0, int(max_candidates))]

    return {
        "schemaName": "CapabilityAliasCandidates",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "sourceReport": payload.get(
            "sourceReport",
            "artifacts/diagnostics/governance_capability_naming_validation.json",
        ),
        "unmappedCount": int(payload.get("unmapped_non_canonical", len(grouped))),
        "candidateCount": len(candidates),
        "candidates": candidates,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Build deterministic alias-candidate proposals from capability naming "
            "validation diagnostics."
        )
    )
    parser.add_argument(
        "--input-json",
        default="artifacts/diagnostics/governance_capability_naming_validation.json",
        help="Capability naming validation report JSON path.",
    )
    parser.add_argument(
        "--json-out",
        default="artifacts/diagnostics/capability_alias_candidates.json",
        help="Alias candidate output JSON path.",
    )
    parser.add_argument(
        "--max-candidates",
        type=int,
        default=500,
        help="Maximum number of candidate rows to emit (default: 500).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    in_path = Path(args.input_json).resolve()
    out_path = Path(args.json_out).resolve()

    payload = _load_payload(in_path)
    result = build_candidates(payload, max_candidates=args.max_candidates)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    print("capability-alias-candidates")
    print(f"input: {in_path}")
    print(f"unmapped_count: {result.get('unmappedCount', 0)}")
    print(f"candidate_count: {result.get('candidateCount', 0)}")
    print(f"output: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
