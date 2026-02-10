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
- GET  /work/packet/get/{packet_id}
- GET  /work/packet/list
- POST /work/packet/note
- POST /work/packet/delegate/runtime
- POST /work/packet/delegate/runtime-auto
- POST /work/packet/verify
- POST /work/packet/state
- GET  /work/packet/status/{packet_id}
- GET  /work/packet/logs/{packet_id}
- GET  /work/packet/verify-summary/{packet_id}

Query params (common)
- `role=<role>` filters delegations by `extensions.role`
- `runId=<id>` filters delegations by `extensions.runId`
- `runId=latest` selects the newest `runId` seen for the filtered role
- POST /work/packet/advance
- POST /work/packet/delegate/verify

CLI (optional)
- `python -m plugins.local_agent_host.cli work-packet-*`

Persistence
- By default packets are stored under `artifacts/local_agent/work_packets/`.
- Override with `AAS_LOCAL_AGENT_WORK_PACKETS_DIR`.
