<!-- NEXT_AGENT_PROMPT_BEGIN -->
# AAS Stabilization Handoff (Next Agent)

Date: 2026-02-13
Owner handoff point: 2026-02-13T00:28:22-05:00

## Objective
- Keep AAS orchestration stable on Windows + WSL with low-load, scoped repo operations.
- Continue using `scripts/run_headless_safe.ps1` as the primary entry point.
- Canonical runbook: `docs/AAS_WSL_STABILIZATION_RUNBOOK.md`
- Canonical boundaries/protocol: `docs/AAS_CONTROL_PLANE_ALIGNMENT.md`

## Current Repo State (AAS)
- Modified:
  - `plugins/local_agent_host/server.py`
  - `scripts/start_local_agent.ps1`
  - `tools/opencode_autopilot/autopilot.py`
- Untracked:
  - `scripts/run_headless_safe.ps1`

## What Was Implemented
- Added wrapper: `scripts/run_headless_safe.ps1`
  - Applies conservative env defaults:
    - `AAS_LOCAL_AGENT_ROOTS` scoped to:
      - `C:\Dev library\AaroneousAutomationSuite`
      - `C:\Dev library\AaroneousAutomationSuite\Maelstrom`
    - `AAS_LOCAL_AGENT_MAX_LIST_ENTRIES=500`
    - `AAS_LOCAL_AGENT_MAX_READ_BYTES=1500000`
    - `AAS_LOCAL_AGENT_MAX_OUTPUT_CHARS=80000`
    - `AAS_LOCAL_AGENT_QUEUE_POLL_SEC=1.5`
    - `AAS_LOCAL_AGENT_TUNNEL_ENABLED=false`
  - Stops prior host, starts local agent, validates status, writes logs.
  - Runs Maelstrom bootstrap dry-run always, then optional execute.
  - Optional bounded autopilot (`-RunAutopilot`) with local-agent mode.
- Supporting fixes already applied:
  - `scripts/start_local_agent.ps1`: pip install output redirection hardened.
  - `plugins/local_agent_host/server.py`: shell env hardening for Git/PATHEXT on Windows.
  - `tools/opencode_autopilot/autopilot.py`: dirty checks ignore submodules.

## Latest Validated Run
- Command:
  - `C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\Dev library\AaroneousAutomationSuite\scripts\run_headless_safe.ps1" -ExecuteBootstrap`
- Timestamp:
  - `20260213T002822`
- Summary:
  - `logs/run_headless_safe_20260213T002822_summary.txt`
- Health:
  - `logs/run_headless_safe_20260213T002822_health.json` -> `{"status":"ok"}`
- System info:
  - `logs/run_headless_safe_20260213T002822_system_info.json`
  - Key values:
    - `host=127.0.0.1`
    - `port=8036`
    - `allowed_roots=[AAS, Maelstrom]`
    - `max_list_entries=500`
    - `max_read_bytes=1500000`
    - `max_output_chars=80000`
    - `queue.poll_interval=1.5`
    - `tunnel_enabled=false`

## Recent Artifact Paths (latest run)
- `logs/run_headless_safe_20260213T002822.log`
- `logs/run_headless_safe_20260213T002822_stop_local_agent.log`
- `logs/run_headless_safe_20260213T002822_local_agent_status.log`
- `logs/run_headless_safe_20260213T002822_health.json`
- `logs/run_headless_safe_20260213T002822_system_info.json`
- `logs/run_headless_safe_20260213T002822_bootstrap_dry_run.log`
- `logs/run_headless_safe_20260213T002822_bootstrap_execute.log`
- `logs/repo_alignment_20260213T002822/bottom-up-dry-run.csv`
- `logs/repo_alignment_20260213T002822/bottom-up-execute.csv`

## Known Behavior / Guardrails
- Autopilot is intentionally bounded and may skip with dirty worktree:
  - `autopilot_reason=skipped: dirty worktree`
- Do not use broad recursive scans over upper `/mnt/c` directories.
- Keep repo discovery scoped to explicit roots and low depth.
- Keep execution single-threaded/minimal concurrency.

## Next Safe Commands
1. Standard stable cycle:
   - `C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\Dev library\AaroneousAutomationSuite\scripts\run_headless_safe.ps1" -ExecuteBootstrap`
2. Optional bounded autopilot cycle:
   - `C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\Dev library\AaroneousAutomationSuite\scripts\run_headless_safe.ps1" -ExecuteBootstrap -RunAutopilot -AutopilotTimeBudgetMin 3`

## Quick Verification Checklist For Next Agent
- Confirm latest summary path exists under `logs/run_headless_safe_*_summary.txt`.
- Confirm `/health` is `ok`.
- Confirm `/system/info` still reports scoped roots and conservative limits.
- Confirm bottom-up dry-run and execute CSV logs were written for the new timestamp.

## Sub-Repo Entry Map Snapshot
- Source of truth: `docs/AAS_CONTROL_PLANE_ALIGNMENT.md` (`Sub-Repo Entry Map` section)

| Repo | Local Governance/Index Entry | Pinned Submodule SHA |
|---|---|---|
| `AndroidApp` | `README.md`, `docs/README.md`, `docs/README_INDEX_POINTER.md`, `docs/GATE_GOVERNANCE_POINTER.md` | `4d0db0902cb12e3257cbe26eb4f0bbe627cca9ca` |
| `Library` | `README.md`, `INDEX.md`, `docs/README.md`, `docs/GATE_GOVERNANCE_POINTER.md` | `b617774286feb6b224466794dbe32c5d79c93674` |
| `Maelstrom` | `docs/repo-alignment/README.md` | `fd2f0d92993b2f7f719a0f76776082d95453a4c2` |
| `Merlin` | `README.md`, `docs/protocols/README.md`, `docs/GATE_GOVERNANCE_POINTER.md` | `45231255dfedfdfb27a4ec73a333f5be3300fbbf` |
| `MyFortress` | `README.md`, `docs/README.md`, `docs/GATE_GOVERNANCE_POINTER.md` | `a76b72af6a132b87ceb3440ab61175e2121a3cba` |
| `Workbench` | `README.md`, `docs/README.md`, `docs/GATE_GOVERNANCE_POINTER.md` | `4b8fdac570facdc2faa39c0d950d0d645ed0b6f9` |

Refresh command:
```bash
./scripts/print_subrepo_snapshot.sh
git ls-tree HEAD AndroidApp Library Maelstrom Merlin MyFortress Workbench
```
<!-- NEXT_AGENT_PROMPT_END -->
<!-- NEXT_AGENT_PROMPT_END -->
