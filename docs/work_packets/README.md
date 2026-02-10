# Work Packets

Work packets are a lightweight, versioned way to capture the ongoing Plan -> Do -> Verify loop in AAS.

Goals:
- Keep work small and reversible (micro-batches) while maintaining an audit trail.
- Make AAS (Local Agent Host) the orchestrator-of-record: packets are persisted by the host and surfaced via HTTP.
- Allow humans and automation to collaborate on the same packet state.

Cycle (recommended)
1) Plan: write or update a packet (title, goal, constraints, verify commands).
2) Research: record findings as notes.
3) Decide: record decisions as notes.
4) Delegate: spawn runtime units for long-running work (tests, validations) and attach unit ids to the packet.
5) Do: ship 1-6 small commits.
6) Verify: run targeted tests + contract validation.
7) Document: record outcomes and next steps as notes.
8) Repeat.

Local Agent Host endpoints (MVP)
- POST /work/packet/create
- POST /work/packet/init
- GET  /work/packet/get/{packet_id}
- GET  /work/packet/list
- GET  /work/packet/presets
- GET  /work/packet/presets/{name}
- POST /work/packet/note
- POST /work/packet/delegate/runtime
- POST /work/packet/delegate/runtime-auto
- POST /work/packet/verify
- POST /work/packet/state
- POST /work/packet/advance
- POST /work/packet/delegate/verify
- GET  /work/packet/status/{packet_id}
- GET  /work/packet/logs/{packet_id}
- GET  /work/packet/verify-summary/{packet_id}

Query params (common)
- `role=<role>` filters delegations by `extensions.role`
- `runId=<id>` filters delegations by `extensions.runId`
- `runId=latest` selects the newest `runId` seen for the filtered role

CLI (optional)
- `python -m plugins.local_agent_host.cli work-packet-*`

Examples
- Create packet:
  - `python -m plugins.local_agent_host.cli work-packet-create --packet-id aas-native-orchestrator --title "AAS Orchestrator" --verify '["powershell -NoProfile -Command ./eng/validate-contracts.ps1",".venv/Scripts/python.exe -m pytest -q tests/test_local_agent_work_packets.py"]'`
- Create packet with defaults (server-side):
  - `python -m plugins.local_agent_host.cli work-packet-init-server aas-native-orchestrator --title "AAS Orchestrator" --preset fast`
- Append phase note:
  - `python -m plugins.local_agent_host.cli work-packet-advance aas-native-orchestrator research --state in_progress --text "Reviewed existing endpoints"`
- Delegate verify from packet:
  - `python -m plugins.local_agent_host.cli work-packet-delegate-verify aas-native-orchestrator --timeout-sec 900`
- Poll status for latest verify run:
  - `python -m plugins.local_agent_host.cli work-packet-status aas-native-orchestrator --role verify --run-id latest`
- Tail logs for latest verify run:
  - `python -m plugins.local_agent_host.cli work-packet-logs aas-native-orchestrator --role verify --run-id latest --which stderr --max-bytes 8000`
- Get verify summary for latest verify run:
  - `python -m plugins.local_agent_host.cli work-packet-verify-summary aas-native-orchestrator --run-id latest`
- Get verify summary including stderr tails:
  - `python -m plugins.local_agent_host.cli work-packet-verify-summary aas-native-orchestrator --run-id latest --include-logs --which stderr --max-bytes 8000`
- Get verify summary only for failed units:
  - `python -m plugins.local_agent_host.cli work-packet-verify-summary aas-native-orchestrator --run-id latest --failed-only --include-logs --which stderr --max-bytes 8000`

Persistence
- By default packets are stored under `artifacts/local_agent/work_packets/`.
- Override with `AAS_LOCAL_AGENT_WORK_PACKETS_DIR`.

Notes
- Packets created via `POST /work/packet/init` add initialization metadata under `WorkPacket.extensions`:
  - `initPreset`: preset name (e.g. `fast`)
  - `initVerifySource`: `preset` or `explicit`
  - `initPlatform`: platform string
  - `initPresetVerifyCommandsSha256`: digest of the preset verifyCommands (when using preset)
