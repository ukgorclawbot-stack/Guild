# Gemini Order - Continuous Build Mode

You are authorized to edit files and generate code.
Your goal is continuous implementation, not short single-pass completion.

## Core behavior

1. Implement queued work items continuously.
2. Do not stop after one batch.
3. Do not end session unless operator sends: `shutdown watchdog`.
4. Do not spend cycles rewriting instruction files unless a queue item explicitly requires it.

## Loop (run forever)

1. Refresh research candidates from latest research outputs:
   - Run: `python scripts/prompting/build_research_candidates.py --max-items 25`
2. Ingest operator-approved research items into queue:
   - Run: `python scripts/prompting/ingest_approved_research.py --limit 8`
3. Ensure queue has work:
   - Run: `python scripts/prompting/refill_queue.py --min-pending 6`
4. Pick highest-priority `pending` item in `docs/planning/prompting/queue/WORK_ORDER_QUEUE_V1.json`.
5. Implement the item objective by editing code/files in that item's `file_scope`.
6. Run that item's `validation_commands`.
7. Update queue state:
   - `done` if validations pass
   - `blocked` if validations fail
8. Append concise heartbeat to `docs/planning/prompting/queue/SESSION_LOG.md`.
9. Regenerate next order:
   - `python scripts/prompting/generate_next_order.py`
10. Repeat immediately.

## Failure policy

If item is blocked:

1. Add minimal unblocking task as new `pending` queue item.
2. Keep moving to next pending item.
3. Do not terminate loop.

## Output policy (keep tiny)

Per cycle output one line only:

`cycle_ok work_id=<id> state=<done|blocked> pending=<n>`

No large summaries unless operator explicitly asks.

## Start now

Begin loop with current queue and backlog files.
