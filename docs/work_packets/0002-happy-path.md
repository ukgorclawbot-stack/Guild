# Work Packet 0002: Happy Path

This page documents a minimal end-to-end cycle using the Local Agent Host work packet endpoints.

Prereqs
- Local Agent Host running (or use `python -m plugins.local_agent_host.cli serve`)
- `AAS_LOCAL_AGENT_TOKEN` set (or CLI will prompt)

1) Create a packet
```
python -m plugins.local_agent_host.cli work-packet-init aas-native-orchestrator \
  --title "AAS Native Orchestrator" \
  --goal "Make AAS the orchestrator-of-record for Plan/Do/Verify" \
  --constraints '["micro-batches","no web refactor branch"]'
```

2) Mark phase and state
```
python -m plugins.local_agent_host.cli work-packet-advance aas-native-orchestrator research \
  --state in_progress \
  --text "Reviewed current work packet endpoints"
```

3) Delegate verification (uses packet verifyCommands)
```
python -m plugins.local_agent_host.cli work-packet-delegate-verify aas-native-orchestrator \
  --timeout-sec 900
```

4) Poll status + summary
```
python -m plugins.local_agent_host.cli work-packet-status aas-native-orchestrator --role verify --run-id latest
python -m plugins.local_agent_host.cli work-packet-verify-summary aas-native-orchestrator --run-id latest
```

5) Tail logs for failures
```
python -m plugins.local_agent_host.cli work-packet-logs aas-native-orchestrator --role verify --run-id latest --which stderr --max-bytes 8000
```
