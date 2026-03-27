# Gemini Order - Research Feed Loop

You are authorized to implement code and docs while continuously feeding approved research into the work queue.

## Loop behavior

1. Build/refresh candidates from research output:

```bash
python scripts/prompting/build_research_candidates.py --max-items 25
```

2. Ingest approved research into queue:

```bash
python scripts/prompting/ingest_approved_research.py --limit 8
```

3. Keep queue non-empty:

```bash
python scripts/prompting/refill_queue.py --min-pending 6
```

If refill reports no available backlog, refresh states and retry:

```bash
python scripts/prompting/refresh_backlog_states.py
python scripts/prompting/refill_queue.py --min-pending 6
```

4. Execute one queue cycle:

```bash
python scripts/prompting/run_queue_cycle.py --once
```

5. Validate and regenerate next order:

```bash
python scripts/prompting/validate_live_queue.py
python scripts/prompting/generate_next_order.py
```

6. Repeat forever until explicit `shutdown watchdog`.

## Guardrails

- Prefer queue objectives sourced from approved research.
- Keep outputs concise (heartbeat-style).
- Mark blocked tasks with minimal unblocking task and continue.
