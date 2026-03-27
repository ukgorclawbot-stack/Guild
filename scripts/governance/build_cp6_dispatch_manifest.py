#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PROMPT_SECTION_BY_REPO: dict[str, str] = {
    "AaroneousAutomationSuite": "## Prompt: AAS Lane (Lane A)",
    "Maelstrom": "## Prompt: Maelstrom Lane (Lane B)",
    "Library": "## Prompt: Library Lane (Lane C)",
    "guild": "## Prompt: Guild Lane (Lane D)",
    "MyFortress": "## Prompt: MyFortress Lane (Lane E)",
    "Workbench": "## Prompt: Workbench Lane (Lane F)",
    "Merlin": "## Prompt: Merlin Lane (Lane G)",
    "AndroidApp": "## Prompt: AndroidApp Lane (Lane H)",
}

LANE_BY_REPO: dict[str, str] = {
    "AaroneousAutomationSuite": "A",
    "Maelstrom": "B",
    "Library": "C",
    "guild": "D",
    "MyFortress": "E",
    "Workbench": "F",
    "Merlin": "G",
    "AndroidApp": "H",
}

EXPECTED_ARTIFACT_BY_REPO: dict[str, str] = {
    "AaroneousAutomationSuite": "artifacts/diagnostics/composition_maelstrom_cp6_collector_status.json",
    "Maelstrom": "Maelstrom/docs/research/CHIMERA_V2_CP6_RUNTIME_ALIAS_DRAIN_STATUS_2026-02-17.md",
    "Library": "Library/docs/source-of-truth/chimera/CHIMERA_V2_CP6_CONTRACT_RETIREMENT_READINESS_STATUS_2026-02-17.md",
    "guild": "guild/artifacts/guild/roadmap/CHIMERA_V2_CP6_DELEGATION_ORCHESTRATION_STATUS_2026-02-17.json",
    "MyFortress": "MyFortress/docs/policy/CHIMERA_V2_CP6_POLICY_DIRECT_VERIFICATION_STATUS_2026-02-17.md",
    "Workbench": "Workbench/docs/research/CHIMERA_V2_CP6_OPERATOR_CUTOVER_DRILL_STATUS_2026-02-17.md",
    "Merlin": "Merlin/docs/research/CHIMERA_V2_CP6_PLANNER_ORCHESTRATION_STATUS_2026-02-17.md",
    "AndroidApp": "AndroidApp/docs/research/CHIMERA_V2_CP6_MOBILE_CUTOVER_READINESS_STATUS_2026-02-17.md",
}


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve(root: Path, maybe_rel: Path) -> Path:
    if maybe_rel.is_absolute():
        return maybe_rel
    return root / maybe_rel


def _extract_text_fence(document: str, heading: str) -> str:
    lines = document.splitlines()
    try:
        start_idx = next(i for i, line in enumerate(lines) if line.strip() == heading)
    except StopIteration as exc:
        raise ValueError(f"Missing heading: {heading}") from exc

    fence_start = None
    for i in range(start_idx + 1, len(lines)):
        if lines[i].strip().startswith("## ") and fence_start is None:
            break
        if lines[i].strip() == "```text":
            fence_start = i + 1
            break
    if fence_start is None:
        raise ValueError(f"Missing ```text fence after heading: {heading}")

    fence_end = None
    for i in range(fence_start, len(lines)):
        if lines[i].strip() == "```":
            fence_end = i
            break
    if fence_end is None:
        raise ValueError(f"Unclosed code fence after heading: {heading}")

    return "\n".join(lines[fence_start:fence_end]).strip() + "\n"


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines: list[str] = []
    lines.append("# Composition + Maelstrom CP6 Dispatch Manifest (Latest)")
    lines.append("")
    lines.append(f"Generated UTC: {payload['generatedUtc']}")
    lines.append(f"Wave ID: `{payload['waveId']}`")
    lines.append(f"Prompt pack: `{payload['promptPack']}`")
    lines.append("")
    lines.append("| Repo | Lane | Prompt file | Expected artifact | Status |")
    lines.append("|---|---|---|---|---|")
    for row in payload["repos"]:
        lines.append(
            "| "
            f"{row['repo']} | {row['lane']} | `{row['promptFile']}` | "
            f"`{row['expectedArtifact']}` | `{row['status']}` |"
        )
    lines.append("")
    lines.append("## Dispatch Commands")
    lines.append("")
    lines.append(
        "- `python3 scripts/governance/build_cp6_dispatch_manifest.py --print-prompts`"
    )
    lines.append(
        "- `python3 scripts/governance/collect_composition_maelstrom_cp6_status.py`"
    )
    _write_text(path, "\n".join(lines) + "\n")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build CP6 per-repo dispatch prompt manifest and queue files."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root path.",
    )
    parser.add_argument(
        "--wave-id",
        default="CP6-ORCHESTRATION-WAVE-2026-02-17",
        help="Wave id for dispatch artifacts.",
    )
    parser.add_argument(
        "--prompt-pack",
        type=Path,
        default=Path("docs/planning/COMPOSITION_MAELSTROM_CP6_PROMPTS_2026-02-17.md"),
        help="CP6 prompt pack markdown path.",
    )
    parser.add_argument(
        "--manifest-json",
        type=Path,
        default=Path("artifacts/orchestration/cp6_dispatch_manifest.json"),
        help="Dispatch manifest JSON output path.",
    )
    parser.add_argument(
        "--manifest-md",
        type=Path,
        default=Path(
            "docs/planning/COMPOSITION_MAELSTROM_CP6_DISPATCH_MANIFEST_LATEST.md"
        ),
        help="Dispatch manifest markdown output path.",
    )
    parser.add_argument(
        "--prompt-dir",
        type=Path,
        default=Path("artifacts/orchestration/cp6/prompts"),
        help="Per-repo prompt output directory.",
    )
    parser.add_argument(
        "--inbox-dir",
        type=Path,
        default=Path("artifacts/orchestration/cp6/inbox"),
        help="File-bus inbox output directory.",
    )
    parser.add_argument(
        "--api-payload-dir",
        type=Path,
        default=Path("artifacts/orchestration/cp6/api_payloads"),
        help="API payload stub output directory.",
    )
    parser.add_argument(
        "--print-prompts",
        action="store_true",
        help="Print all per-repo prompts to stdout after generation.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.repo_root.resolve()
    prompt_pack_path = _resolve(root, args.prompt_pack)
    prompt_pack = prompt_pack_path.read_text(encoding="utf-8")

    shared_header = _extract_text_fence(
        prompt_pack, "## Shared Header (prepend to each prompt)"
    )

    repos: list[dict[str, Any]] = []
    printed_prompts: list[str] = []
    for repo, heading in PROMPT_SECTION_BY_REPO.items():
        lane_prompt = _extract_text_fence(prompt_pack, heading)
        prompt_text = f"{shared_header}\n{lane_prompt}"

        prompt_file_rel = args.prompt_dir / f"{repo}_CP6_PROMPT.txt"
        inbox_file_rel = args.inbox_dir / repo / "TASK_CP6_PROMPT.txt"
        api_payload_rel = args.api_payload_dir / f"{repo}_cp6_payload.json"
        expected_artifact = EXPECTED_ARTIFACT_BY_REPO[repo]

        _write_text(_resolve(root, prompt_file_rel), prompt_text)
        _write_text(_resolve(root, inbox_file_rel), prompt_text)
        _write_json(
            _resolve(root, api_payload_rel),
            {
                "waveId": args.wave_id,
                "repo": repo,
                "lane": LANE_BY_REPO[repo],
                "objective": "CP6 Cross-Repo Orchestration Wave",
                "prompt": prompt_text,
                "expectedArtifact": expected_artifact,
            },
        )

        repos.append(
            {
                "repo": repo,
                "lane": LANE_BY_REPO[repo],
                "promptFile": str(prompt_file_rel).replace("\\", "/"),
                "inboxFile": str(inbox_file_rel).replace("\\", "/"),
                "apiPayloadFile": str(api_payload_rel).replace("\\", "/"),
                "expectedArtifact": expected_artifact,
                "status": "pending_dispatch",
            }
        )
        printed_prompts.append(f"### {repo}\n\n```text\n{prompt_text}```\n")

    payload = {
        "schemaName": "CompositionMaelstromCP6DispatchManifest",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "waveId": args.wave_id,
        "promptPack": str(args.prompt_pack).replace("\\", "/"),
        "repos": repos,
    }

    manifest_json = _resolve(root, args.manifest_json)
    manifest_md = _resolve(root, args.manifest_md)
    _write_json(manifest_json, payload)
    _write_markdown(manifest_md, payload)

    print("cp6-dispatch-manifest")
    print(f"manifest_json: {manifest_json}")
    print(f"manifest_markdown: {manifest_md}")
    print(f"repos: {len(repos)}")
    if args.print_prompts:
        print("\n".join(printed_prompts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
