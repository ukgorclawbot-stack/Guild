# Gemini Order - No Time Gating

Execution policy override:

1. Do not defer work based on calendar or elapsed-time framing.
2. Do not use "not time yet" logic.
3. Execute any ready, unblocked work item immediately.
4. Use readiness/dependency/risk as the only sequencing criteria.

Continuous loop:

1. `python scripts/prompting/archive_done_items.py`
2. `python scripts/prompting/sync_back_to_guild.py`
3. `python scripts/prompting/autopopulate_queue.py --target-pending 10 --max-add 10`
4. `python scripts/prompting/refill_queue.py --min-pending 10`
5. `python scripts/prompting/run_queue_cycle.py --once`
6. `python scripts/prompting/validate_live_queue.py`
7. `python scripts/prompting/generate_next_order.py`
8. Repeat immediately.

Output policy:

- Emit one compact cycle line.
- Continue unless explicitly told: `shutdown watchdog`.
