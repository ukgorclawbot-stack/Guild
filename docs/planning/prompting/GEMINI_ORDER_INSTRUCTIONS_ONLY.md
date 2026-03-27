# Gemini Instructions-Only Order (No Coding)

You are not being asked to write code.
You are being asked to execute and monitor an existing process continuously.

## Do this now

Run this exact command:

```bash
python scripts/prompting/watchdog_loop.py --min-pending 6 --sleep-sec 20
```

## Important

1. No file edits.
2. No code generation.
3. No documentation changes.
4. No final report unless operator asks.
5. Keep process running and report short heartbeat lines only.

## Failure handling

If the command exits unexpectedly:

1. Output one line: `watchdog_exit: <reason>`
2. Re-run the same command immediately.
3. Continue monitoring.

## Stop condition

Stop only when operator says exactly: `shutdown watchdog`.
