# Gemini Order - Start Watchdog Constant Progress

You are in live batch mode. Start and maintain constant progress.

## Read in order

1. `docs/planning/prompting/PHASE_X_GEMINI_SINGLE_ENTRYPOINT.md`
2. `docs/planning/prompting/LIVE_BATCH_LOOP_PROTOCOL.md`
3. `docs/planning/prompting/queue/WORK_ORDER_QUEUE_V1.json`
4. `docs/planning/prompting/queue/WORK_ORDER_STATUS_V1.json`
5. `docs/planning/prompting/queue/BACKLOG_POOL_V1.json`

## Immediate command to run

```bash
python scripts/prompting/watchdog_loop.py --min-pending 6 --sleep-sec 20
```

## Runtime requirements

1. Do not end session while watchdog is active.
2. If queue drops below threshold, refill from backlog pool automatically.
3. Generate next-order updates each cycle.
4. Process one queue cycle each loop iteration.
5. Validate queue/status after each cycle.
6. Keep appending heartbeat lines to `SESSION_LOG.md`.

## Safety

If a cycle hard-fails repeatedly, switch to `safety_stop`, write root cause and minimal fix plan, then continue monitoring for new pending tasks.
