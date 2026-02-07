# Merlin Shadow Training (Code Sessions)

This pipeline captures coding activity, builds a dataset, and optionally publishes to Maelstrom IPC for training and replay.

## 1) Enable local agent logging
Set environment variables before starting the local agent host:

```
AAS_LOCAL_AGENT_LOG_ENABLED=true
AAS_LOCAL_AGENT_LOG_DIR=artifacts/local_agent/logs
AAS_LOCAL_AGENT_LOG_PAYLOADS=false
AAS_LOCAL_AGENT_LOG_MAX_PAYLOAD_CHARS=4000
```

Optional redaction:
```
AAS_LOCAL_AGENT_LOG_REDACT_KEYS=authorization,token,api_key,secret,password,passwd,key
AAS_LOCAL_AGENT_LOG_REDACT_PATTERNS=(sk-[a-zA-Z0-9]+)|(ghp_[a-zA-Z0-9]+)
```

## 2) Enable VS Code session logging
The `extensions/aas-bridge` extension writes session events to `artifacts/merlin/events` by default.

Recommended settings:
- `aasBridge.session.enabled`: true
- `aasBridge.session.captureCommandInputs`: true
- `aasBridge.session.captureFileContents`: false (enable only if you want full file snapshots)
- `aasBridge.session.redactPatterns`: add secret patterns

## 3) Build the dataset
Run the session builder to merge logs into a dataset file:

```
python tools/merlin_session_builder.py   --events-dir artifacts/merlin/events   --events-dir artifacts/local_agent/logs   --output artifacts/merlin/datasets/merlin_events.jsonl   --summary artifacts/merlin/datasets/merlin_summary.json
```

## 4) Emit to Maelstrom IPC (optional)
```
python tools/merlin_session_builder.py   --events-dir artifacts/merlin/events   --events-dir artifacts/local_agent/logs   --emit-ipc
```

## 5) Live stream to Maelstrom (near real-time)
Stream new log entries into IPC while you work:

```
python tools/merlin_session_streamer.py --events-dir artifacts/merlin/events --events-dir artifacts/local_agent/logs
```

## 6) Run streamer as a Windows task
Keep the streamer running across logons:

```
powershell -ExecutionPolicy Bypass -File scripts/windows/register_merlin_streamer_task.ps1 -RunNow
```

## 7) Run streamer in background (no admin)
Start and stop without scheduled tasks:

```
powershell -ExecutionPolicy Bypass -File scripts/windows/start_merlin_streamer_background.ps1

powershell -ExecutionPolicy Bypass -File scripts/windows/stop_merlin_streamer_background.ps1
```

## 8) Tail IPC output (validation)
Validate events are arriving in Maelstrom IPC:

```
python tools/maelstrom_ipc_tail.py --ipc-root artifacts/ipc --channel events --box inbox
```

## 9) Autopilot (approval-gated)
Generate a plan from recent events and execute only when approved:

```
python tools/merlin_autopilot.py   --events-dir artifacts/merlin/datasets/merlin_events.jsonl   --goal "Update the build pipeline docs"   --plan-out artifacts/merlin/datasets/autopilot_plan.json

python tools/merlin_autopilot.py   --plan-file artifacts/merlin/datasets/autopilot_plan.json   --approve   --results-out artifacts/merlin/datasets/autopilot_results.json
```

## Notes
- Use `X-Merlin-Session-Id` to correlate events across tools.
- Start in shadow mode and require confirmation for automation.
- Fine-tuning is optional; you can start with retrieval on the dataset file.
