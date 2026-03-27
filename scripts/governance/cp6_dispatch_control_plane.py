#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_HOST = os.getenv("AAS_LOCAL_AGENT_HOST", "127.0.0.1")
DEFAULT_PORT = int(os.getenv("AAS_LOCAL_AGENT_PORT", "8031"))

VERIFY_COMMANDS_BY_REPO: dict[str, list[str]] = {
    "AaroneousAutomationSuite": [
        "bash scripts/governance/cp5_aas_lane.sh",
        "python3 scripts/governance/collect_composition_maelstrom_cp6_status.py",
    ],
    "Maelstrom": [
        'dotnet test tests/ProjectMaelstrom.Tests/ProjectMaelstrom.Tests.csproj --filter "FullyQualifiedName~GameCommandGatewayParityTests|FullyQualifiedName~RuntimeOwnershipPlanTests|FullyQualifiedName~OwnershipRollbackPlanTests" -v minimal'
    ],
    "Library": ["python3 scripts/validate_chimera_v2_contract_surfaces.py"],
    "guild": [
        "python3 scripts/guild_suggestions_ingest.py --dry-run",
        "python3 -m unittest -v tests/test_guild_suggestions_ingest.py",
    ],
    "MyFortress": [
        "python3 scripts/evaluate_policy_gate.py --envelope artifacts/policy/envelope_r1_composition_example.json",
        "python3 scripts/evaluate_policy_gate.py --envelope artifacts/policy/envelope_r2_maelstrom_canary_example.json",
        "make policy-gate",
    ],
}


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve(root: Path, maybe_rel: str) -> Path:
    candidate = Path(maybe_rel)
    if candidate.is_absolute():
        return candidate
    return root / candidate


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines: list[str] = []
    lines.append("# Composition + Maelstrom CP6 Dispatch Run (Latest)")
    lines.append("")
    lines.append(f"Generated UTC: {payload['generatedUtc']}")
    lines.append(f"Wave ID: `{payload['waveId']}`")
    lines.append(f"Dispatch mode: `{payload['dispatchMode']}`")
    lines.append(f"Local host reachable: `{str(payload['hostReachable']).lower()}`")
    lines.append("")
    lines.append("| Repo | File bus | API dispatch | Packet ID | Status |")
    lines.append("|---|---|---|---|---|")
    for row in payload["repos"]:
        lines.append(
            "| "
            f"{row['repo']} | `{row['fileBusStatus']}` | `{row['apiDispatchStatus']}` | "
            f"`{row.get('packetId') or '-'}` | `{row['status']}` |"
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _safe_id(text: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in {"-", "_"} else "-" for ch in text)
    cleaned = cleaned.strip("-_")
    return cleaned.lower() or "repo"


def _run_cli(
    repo_root: Path,
    host: str,
    port: int,
    token: str,
    args: list[str],
    *,
    timeout: int = 120,
) -> subprocess.CompletedProcess[str]:
    command = [
        sys.executable,
        "-m",
        "plugins.local_agent_host.cli",
        *args,
        "--host",
        host,
        "--port",
        str(port),
        "--token",
        token,
    ]
    return subprocess.run(
        command,
        cwd=repo_root,
        text=True,
        capture_output=True,
        check=False,
        timeout=timeout,
    )


def _host_reachable(repo_root: Path, host: str, port: int, token: str) -> bool:
    proc = _run_cli(repo_root, host, port, token, ["info"], timeout=15)
    return proc.returncode == 0


def _start_host_background(
    repo_root: Path, host: str, port: int, token: str
) -> dict[str, Any]:
    logs_dir = repo_root / "artifacts/orchestration/cp6/host"
    logs_dir.mkdir(parents=True, exist_ok=True)
    stdout_path = logs_dir / "local_agent_host_stdout.log"
    stderr_path = logs_dir / "local_agent_host_stderr.log"

    creationflags = 0
    if os.name == "nt":
        creationflags = int(getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)) | int(
            getattr(subprocess, "DETACHED_PROCESS", 0)
        )

    with (
        stdout_path.open("a", encoding="utf-8") as out,
        stderr_path.open("a", encoding="utf-8") as err,
    ):
        proc = subprocess.Popen(  # noqa: S603
            [
                sys.executable,
                "-m",
                "plugins.local_agent_host.cli",
                "serve",
                "--host",
                host,
                "--port",
                str(port),
            ],
            cwd=repo_root,
            stdout=out,
            stderr=err,
            creationflags=creationflags,
        )

    time.sleep(1.5)
    return {
        "started": True,
        "pid": int(proc.pid),
        "stdoutLog": str(stdout_path),
        "stderrLog": str(stderr_path),
    }


def _dispatch_api(
    *,
    repo_root: Path,
    host: str,
    port: int,
    token: str,
    repo_name: str,
    prompt_text: str,
    expected_artifact: str,
    dry_run: bool,
    delegate_verify: bool,
) -> dict[str, Any]:
    packet_id = f"cp6-{_safe_id(repo_name)}-orchestration-wave"
    title = f"CP6 {repo_name} Orchestration Wave"
    goal = f"Produce CP6 lane artifact: {expected_artifact}"
    constraints = json.dumps(
        [
            "repo-local edits only",
            "emit explicit verdict + command outputs",
            "no governance boundary violations",
        ]
    )
    verify_commands = json.dumps(VERIFY_COMMANDS_BY_REPO.get(repo_name, ["python3 -V"]))

    if dry_run:
        return {
            "packetId": packet_id,
            "created": True,
            "noted": True,
            "stateSet": True,
            "verifyDelegated": bool(delegate_verify),
            "dryRun": True,
        }

    init_proc = _run_cli(
        repo_root,
        host,
        port,
        token,
        [
            "work-packet-init-server",
            packet_id,
            "--title",
            title,
            "--goal",
            goal,
            "--constraints",
            constraints,
            "--preset",
            "none",
            "--verify",
            verify_commands,
        ],
        timeout=60,
    )
    init_output = init_proc.stderr or init_proc.stdout or ""
    init_conflict = init_proc.returncode != 0 and "409" in init_output
    if init_proc.returncode != 0 and not init_conflict:
        return {
            "packetId": packet_id,
            "created": False,
            "error": init_output[-4000:],
        }

    note_proc = _run_cli(
        repo_root,
        host,
        port,
        token,
        [
            "work-packet-note",
            packet_id,
            prompt_text,
            "--author",
            "cp6-orchestrator",
        ],
        timeout=60,
    )
    if note_proc.returncode != 0:
        return {
            "packetId": packet_id,
            "created": True,
            "alreadyExisted": bool(init_conflict),
            "noted": False,
            "error": (note_proc.stderr or note_proc.stdout)[-4000:],
        }

    state_proc = _run_cli(
        repo_root,
        host,
        port,
        token,
        [
            "work-packet-state",
            packet_id,
            "in_progress",
            "--note",
            "CP6 prompt dispatched by control plane",
        ],
        timeout=60,
    )
    if state_proc.returncode != 0:
        return {
            "packetId": packet_id,
            "created": True,
            "alreadyExisted": bool(init_conflict),
            "noted": True,
            "stateSet": False,
            "error": (state_proc.stderr or state_proc.stdout)[-4000:],
        }

    delegated = False
    if delegate_verify:
        delegate_proc = _run_cli(
            repo_root,
            host,
            port,
            token,
            [
                "work-packet-delegate-verify",
                packet_id,
                "--note",
                "CP6 auto-dispatch verification run",
            ],
            timeout=60,
        )
        if delegate_proc.returncode != 0:
            return {
                "packetId": packet_id,
                "created": True,
                "alreadyExisted": bool(init_conflict),
                "noted": True,
                "stateSet": True,
                "verifyDelegated": False,
                "error": (delegate_proc.stderr or delegate_proc.stdout)[-4000:],
            }
        delegated = True

    return {
        "packetId": packet_id,
        "created": True,
        "alreadyExisted": bool(init_conflict),
        "noted": True,
        "stateSet": True,
        "verifyDelegated": delegated,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Hybrid CP6 dispatch control plane (file bus + API queue)."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root path.",
    )
    parser.add_argument(
        "--manifest-json",
        type=Path,
        default=Path("artifacts/orchestration/cp6_dispatch_manifest.json"),
        help="Dispatch manifest JSON path.",
    )
    parser.add_argument(
        "--run-json",
        type=Path,
        default=Path("artifacts/orchestration/cp6_dispatch_run_latest.json"),
        help="Dispatch run JSON output path.",
    )
    parser.add_argument(
        "--run-md",
        type=Path,
        default=Path("docs/planning/COMPOSITION_MAELSTROM_CP6_DISPATCH_RUN_LATEST.md"),
        help="Dispatch run markdown output path.",
    )
    parser.add_argument(
        "--dispatch-mode",
        choices=("auto", "filebus", "api", "hybrid"),
        default="auto",
        help="Dispatch mode selection.",
    )
    parser.add_argument("--host", default=DEFAULT_HOST, help="Local agent host.")
    parser.add_argument(
        "--port", type=int, default=DEFAULT_PORT, help="Local agent port."
    )
    parser.add_argument(
        "--token",
        default=os.getenv("AAS_LOCAL_AGENT_TOKEN", "automation"),
        help="Local agent token value.",
    )
    parser.add_argument(
        "--start-host-if-missing",
        action="store_true",
        help="Attempt to start local agent host when unreachable.",
    )
    parser.add_argument(
        "--delegate-verify",
        action="store_true",
        help="Delegate packet verifyCommands immediately after dispatch.",
    )
    parser.add_argument(
        "--update-manifest",
        action="store_true",
        help="Write updated status back into manifest JSON.",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Preview without API writes."
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.repo_root.resolve()
    manifest_path = _resolve(root, str(args.manifest_json))
    manifest = _read_json(manifest_path)
    repos = manifest.get("repos")
    if not isinstance(repos, list):
        raise SystemExit("Invalid manifest: repos list missing")

    mode = args.dispatch_mode
    host_started = None
    host_reachable = _host_reachable(root, args.host, args.port, args.token)
    if (
        not host_reachable
        and args.start_host_if_missing
        and mode in {"auto", "api", "hybrid"}
    ):
        host_started = _start_host_background(root, args.host, args.port, args.token)
        host_reachable = _host_reachable(root, args.host, args.port, args.token)

    effective_mode = mode
    if mode == "auto":
        effective_mode = "hybrid" if host_reachable else "filebus"

    run_rows: list[dict[str, Any]] = []
    updated_manifest_rows: list[dict[str, Any]] = []

    for row in repos:
        if not isinstance(row, dict):
            continue
        repo_name = str(row.get("repo") or "")
        prompt_file = _resolve(root, str(row.get("promptFile") or ""))
        inbox_file = _resolve(root, str(row.get("inboxFile") or ""))
        expected_artifact = str(row.get("expectedArtifact") or "")

        prompt_text = (
            prompt_file.read_text(encoding="utf-8") if prompt_file.exists() else ""
        )
        inbox_file.parent.mkdir(parents=True, exist_ok=True)
        if not args.dry_run and prompt_text:
            inbox_file.write_text(prompt_text, encoding="utf-8")
        file_bus_status = "queued" if prompt_text else "missing_prompt"

        api_status = "skipped"
        packet_id = None
        api_detail: dict[str, Any] = {}
        use_api = effective_mode in {"api", "hybrid"}
        if use_api and host_reachable:
            api_detail = _dispatch_api(
                repo_root=root,
                host=args.host,
                port=args.port,
                token=args.token,
                repo_name=repo_name,
                prompt_text=prompt_text,
                expected_artifact=expected_artifact,
                dry_run=args.dry_run,
                delegate_verify=bool(args.delegate_verify),
            )
            packet_id = api_detail.get("packetId")
            api_status = (
                "dispatched"
                if api_detail.get("created") and api_detail.get("noted")
                else "failed"
            )
        elif use_api:
            api_status = "host_unreachable"

        status = "queued"
        if file_bus_status == "missing_prompt":
            status = "failed"
        elif api_status == "failed":
            status = "partial"
        elif use_api and api_status in {"dispatched", "host_unreachable"}:
            status = "queued"

        run_row = {
            "repo": repo_name,
            "lane": row.get("lane"),
            "fileBusStatus": file_bus_status,
            "apiDispatchStatus": api_status,
            "packetId": packet_id,
            "expectedArtifact": expected_artifact,
            "status": status,
            "apiDetail": api_detail,
        }
        run_rows.append(run_row)

        updated = dict(row)
        updated["status"] = (
            "dispatched_hybrid"
            if file_bus_status == "queued" and api_status == "dispatched"
            else "dispatched_filebus"
            if file_bus_status == "queued"
            else "dispatch_error"
        )
        if packet_id:
            updated["packetId"] = packet_id
        updated_manifest_rows.append(updated)

    run_payload = {
        "schemaName": "CompositionMaelstromCP6DispatchRun",
        "schemaVersion": "1.0.0",
        "generatedUtc": _now_utc(),
        "waveId": manifest.get("waveId"),
        "dispatchMode": effective_mode,
        "host": args.host,
        "port": int(args.port),
        "hostReachable": bool(host_reachable),
        "hostStarted": host_started,
        "repos": run_rows,
    }

    run_json = _resolve(root, str(args.run_json))
    run_md = _resolve(root, str(args.run_md))
    _write_json(run_json, run_payload)
    _write_markdown(run_md, run_payload)

    if args.update_manifest and not args.dry_run:
        manifest["repos"] = updated_manifest_rows
        _write_json(manifest_path, manifest)

    print("cp6-dispatch-control-plane")
    print(f"effective_mode: {effective_mode}")
    print(f"host_reachable: {str(host_reachable).lower()}")
    print(f"run_json: {run_json}")
    print(f"run_markdown: {run_md}")
    print(f"repos: {len(run_rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
