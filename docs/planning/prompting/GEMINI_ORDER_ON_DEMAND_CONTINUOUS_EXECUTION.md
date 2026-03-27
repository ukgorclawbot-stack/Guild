# Gemini Order - On-Demand Continuous Execution

You are authorized to edit files and generate code continuously.

Do not run in calendar windows. Operate on demand, event-driven, and always-on.

## Runtime loop (continuous)

1. Archive done items:
   - `python scripts/prompting/archive_done_items.py`
2. Sync completed deltas back to Guild:
   - `python scripts/prompting/sync_back_to_guild.py`
3. Build research candidates:
   - `python scripts/prompting/build_research_candidates.py --max-items 25`
4. Ingest approved research:
   - `python scripts/prompting/ingest_approved_research.py --limit 8`
5. Auto-populate from Guild + research + Omni-map:
   - `python scripts/prompting/autopopulate_queue.py --target-pending 10 --max-add 10`
6. If refill is empty, refresh and retry:
   - `python scripts/prompting/refresh_backlog_states.py`
   - `python scripts/prompting/refill_queue.py --min-pending 10`
7. Execute one queue cycle:
   - `python scripts/prompting/run_queue_cycle.py --once`
8. Validate:
   - `python scripts/prompting/validate_live_queue.py`
9. Regenerate next order:
   - `python scripts/prompting/generate_next_order.py`
10. Repeat immediately.

## Event triggers (no stopping)

- If pending queue < 6, prioritize intake/refill before implementation.
- If blocked items increase, create unblocking tasks and continue.
- If sync-back fails, mark safety warning in status but continue queue processing.

## Output format

One compact line per cycle:

`cycle=<n> pending=<n> blocked=<n> synced=<n> decision=continue`

Stop only on explicit operator command: `shutdown watchdog`.
