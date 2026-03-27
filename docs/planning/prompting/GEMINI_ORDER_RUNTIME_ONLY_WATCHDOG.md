# Gemini Order - Runtime Only Watchdog

This is an instruction-only runtime order.

## Hard rules

1. Do not edit files.
2. Do not propose refactors.
3. Do not rewrite any prompt/protocol docs.
4. Do not end the session while watchdog is active.

## Execute exactly this command in foreground

```bash
python scripts/prompting/watchdog_loop.py --min-pending 6 --sleep-sec 20
```

## Session behavior

1. Keep the command running.
2. Emit only terse heartbeat lines from runtime output.
3. If interrupted by error, print one-line failure cause and immediately retry the same command.
4. Only stop when operator sends explicit `shutdown watchdog`.
