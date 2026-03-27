# Autopilot Population Protocol

Purpose: auto-populate the work queue using three signal sources:

1. Guild queued/in-progress tasks
2. Approved research items
3. Omni-map lane guidance

## Command

```bash
python scripts/prompting/autopopulate_queue.py --target-pending 8 --max-add 8
```

## Inputs

- Guild board: `aas-release-pr/guild/ACTIVE_TASKS.md` (fallback: `artifacts/handoff/ACTIVE_TASKS.md`)
- Approved research: `docs/planning/prompting/research/APPROVED_RESEARCH_ITEMS.jsonl`
- Omni map: `docs/registry/OMNI_BACKMAP_MANIFEST_2026-03-09.csv`

## Output

- Appends `pending` work items to `docs/planning/prompting/queue/WORK_ORDER_QUEUE_V1.json`
- Adds metadata fields:
  - `source` (`guild` or `research`)
  - `source_id`
- Syncs completed queue deltas back into Guild intake artifacts via:
  - `python scripts/prompting/sync_back_to_guild.py`

## Dedupe rules

1. Skip if same `(source, source_id)` exists in queue.
2. Skip if normalized objective text already exists in queue.

## Lane assignment

- Research records can provide explicit lane.
- Guild tasks are lane-mapped using Omni vectors from the backmap manifest.
