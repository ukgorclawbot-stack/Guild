# Operator Quickstart

## Goal

Run Gemini from prompt files without manual paste context assembly.

## Steps

1. Prepare `context_pack.json` using the V1 schema.
2. Fill one template prompt with packet values.
3. Save as `gemini_prompt.md`.
4. Pipe prompt file to Gemini CLI.
5. Maintain queue items in `docs/planning/prompting/queue/WORK_ORDER_QUEUE_V1.json`.
6. Let Gemini process batches and remain in wait mode when queue is empty.

PowerShell example:

```powershell
Get-Content ".\\docs\\planning\\prompting\\packs\\2026-03-23\\gemini_prompt.md" -Raw | gemini
```

Live-batch next-order command:

```powershell
Get-Content ".\\docs\\planning\\prompting\\GEMINI_NEXT_ORDER_LIVE_BATCH.md" -Raw | gemini
```

Watchdog start command:

```powershell
Get-Content ".\\docs\\planning\\prompting\\GEMINI_ORDER_START_WATCHDOG.md" -Raw | gemini
```

Runtime-only watchdog command (prevents prompt rewriting behavior):

```powershell
Get-Content ".\\docs\\planning\\prompting\\GEMINI_ORDER_RUNTIME_ONLY_WATCHDOG.md" -Raw | gemini
```

Continuous build command (Gemini edits files and ships queue work):

```powershell
Get-Content ".\\docs\\planning\\prompting\\GEMINI_ORDER_CONTINUOUS_BUILD.md" -Raw | gemini
```

Research-fed continuous build command:

```powershell
Get-Content ".\\docs\\planning\\prompting\\GEMINI_ORDER_RESEARCH_FEED_LOOP.md" -Raw | gemini
```

On-demand continuous execution command (preferred):

```powershell
Get-Content ".\\docs\\planning\\prompting\\GEMINI_ORDER_ON_DEMAND_CONTINUOUS_EXECUTION.md" -Raw | gemini
```

Queue helper examples:

```powershell
python scripts/prompting/queue_item_helper.py list
python scripts/prompting/queue_item_helper.py set-state --work-id wpk-phasex-008 --state pending
python scripts/prompting/generate_next_order.py
python scripts/prompting/refill_queue.py --min-pending 4
python scripts/prompting/heartbeat_queue.py --once
python scripts/prompting/watchdog_loop.py --min-pending 6 --sleep-sec 20
.\scripts\prompting\status_watchdog.ps1
.\scripts\prompting\stop_watchdog.ps1
```

Research-to-queue bridge:

```powershell
python scripts/prompting/build_research_candidates.py --max-items 25
python scripts/prompting/ingest_approved_research.py --limit 8
python scripts/prompting/refresh_backlog_states.py
python scripts/prompting/sync_back_to_guild.py
```

## Recommended defaults

- Keep `token_budget` explicit.
- Keep `file_scope` minimal.
- Use continuation packets for follow-up sessions.
- Use 1-2 batches per cycle to reduce failure blast radius.
- Add new work by appending `pending` items from `WORK_ITEM_TEMPLATE_V1.json`.

## Required safety behavior

If verification fails, stop with:

- `decision: safety_stop`
- `root_cause`
- `minimal_fix_plan`
