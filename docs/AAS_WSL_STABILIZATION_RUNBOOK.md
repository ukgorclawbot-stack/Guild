# AAS Windows + WSL Stabilization Runbook

## Purpose
- Provide a low-load, repeatable workflow for AAS orchestration.
- Keep repo discovery scoped to explicit roots.
- Avoid high-CPU parent-directory traversals on `/mnt/c`.

## Canonical Entry Point
- Script: `scripts/run_headless_safe.ps1`
- Primary safe command:
```powershell
C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\Dev library\AaroneousAutomationSuite\scripts\run_headless_safe.ps1" -ExecuteBootstrap
```
- Optional bounded autopilot command:
```powershell
C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\Dev library\AaroneousAutomationSuite\scripts\run_headless_safe.ps1" -ExecuteBootstrap -RunAutopilot -AutopilotTimeBudgetMin 3
```

## Enforced Safe Defaults
- `AAS_LOCAL_AGENT_ROOTS` limited to:
  - `C:\Dev library\AaroneousAutomationSuite`
  - `C:\Dev library\AaroneousAutomationSuite\Maelstrom`
- `AAS_LOCAL_AGENT_MAX_LIST_ENTRIES=500`
- `AAS_LOCAL_AGENT_MAX_READ_BYTES=1500000`
- `AAS_LOCAL_AGENT_MAX_OUTPUT_CHARS=80000`
- `AAS_LOCAL_AGENT_QUEUE_POLL_SEC=1.5`
- `AAS_LOCAL_AGENT_TUNNEL_ENABLED=false`

## Latest Known-Good Validation
- Timestamp: `20260213T002822`
- Summary log: `logs/run_headless_safe_20260213T002822_summary.txt`
- Health log: `logs/run_headless_safe_20260213T002822_health.json` (`{"status":"ok"}`)
- System info log: `logs/run_headless_safe_20260213T002822_system_info.json`
- Alignment logs:
  - `logs/repo_alignment_20260213T002822/bottom-up-dry-run.csv`
  - `logs/repo_alignment_20260213T002822/bottom-up-execute.csv`

## Quick Resume Steps
1. Run the primary safe command.
2. Find latest summary:
```bash
ls -1t logs/run_headless_safe_*_summary.txt | head -n 1
```
3. Verify health:
```bash
cat logs/run_headless_safe_<timestamp>_health.json
```
4. Verify limits and roots:
```bash
cat logs/run_headless_safe_<timestamp>_system_info.json
```
5. Confirm execute CSV exists:
```bash
ls logs/repo_alignment_<timestamp>/bottom-up-execute.csv
```

## Expected Behavior
- Local agent host is restarted cleanly each run.
- `/health` returns `ok`.
- `/system/info` shows scoped roots and conservative limits.
- Maelstrom bootstrap runs dry-run first, then execute.
- Autopilot is optional and bounded; on dirty worktree it may skip by design.

## Guardrails
- Do not run broad recursive scans outside explicit repo roots.
- Prefer explicit paths and small depth for discovery.
- Keep concurrency minimal.
- Prioritize stability over speed.

## Transition Artifacts
- Active transition handoff:
  - `.aas/alignment/HANDOFF_NEXT_AGENT_2026-02-13.md`
- Maelstrom alignment scaffold docs:
  - `Maelstrom/docs/repo-alignment/README.md`
