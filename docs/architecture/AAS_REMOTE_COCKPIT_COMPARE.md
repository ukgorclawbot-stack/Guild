# AAS vs Remote Android Command Controller

## A) Executive Summary
- AAS already has a strong control-plane base: `core/managers/hub.py` composes web API, events, approvals, local-agent lifecycle, and agent gateway services.
- AAS already has a practical Local Hub candidate: `plugins/local_agent_host/server.py` (HTTP/WS API, queue, runtime-unit supervisor, work-packet lifecycle, logs/traces).
- AAS already has event transport pieces: `core/event_bus.py`, `core/ws_manager.py`, `/ws/events`, and NATS bridge support in `core/comm/nats_event_bridge.py`.
- AAS already has contract discipline and schema registry: `contracts/schema/*` + `contracts/contracts.json`, including `WorkPacket`, `RuntimeUnit*`, `EventEnvelope`, and `AgentEnvelope`.
- AAS already has approval primitives and endpoints: `core/approval_manager.py` + `/approvals/*` in `core/web_server.py`.
- Android already exists and is non-trivial: Mission Control shell + Merlin chat + websocket streaming + offline command outbox (`CommandOutboxWorker`).
- Biggest architectural mismatch: orchestration state is split across TaskManager/Guild board, Blackboard sessions, and Local Agent Host work packets; there is no single canonical job/event model for remote cockpit control.
- Biggest missing reliability primitive: no dedicated durable job-event store with append-only event history and deterministic replay for remote jobs.
- Biggest missing security primitive: no first-class device pairing + signed request protocol for Android-to-hub trust bootstrap.
- Fastest path to Remote Cockpit v0.1: evolve `plugins/local_agent_host` into canonical Local Hub, add SQLite job/event log + WS job stream, then map Android UI to job threads/approvals/artifacts.

## B) Current Repo Map (High-Level)
- `core/`: Main AAS control-plane runtime (hub managers, web server, event bus, auth, agent gateway, capability routing, DB).
  Key entrypoints: `core/managers/hub.py`, `core/web_server.py`, `core/event_bus.py`, `core/agent_gateway.py`, `core/ipc_server.py`.
- `plugins/`: Runtime plugin ecosystem; includes the strongest Local Hub candidate in `plugins/local_agent_host/`.
  Key entrypoints: `plugins/local_agent_host/plugin.py`, `plugins/local_agent_host/server.py`, `plugins/local_agent_host/runtime_units.py`.
- `contracts/`: JSON Schema contracts and registry.
  Key entrypoints: `contracts/contracts.json`, `contracts/schema/work-packet.v1.schema.json`, `contracts/schema/event-envelope.v1.schema.json`.
- `AndroidApp/`: Existing Android client with status UI, Mission Control shell, Merlin chat, and offline retry worker.
  Key entrypoints: `AndroidApp/app/src/main/java/com/aaroneous/MainActivity.kt`, `AndroidApp/app/src/main/java/com/aaroneous/MissionControlActivity.kt`, `AndroidApp/app/src/main/java/com/aaroneous/merlin/MerlinChatViewModel.kt`.
- `scripts/`: Operational launch/control scripts.
  Key entrypoints: `scripts/aas_orchestrator.py`, `scripts/aas_cli.py`, `scripts/workspace/search_indexed.sh`.
- `tools/`: Agent adapters and orchestration helpers.
  Key entrypoints: `tools/opencode_adapter/opencode_adapter.py`, `tools/parallel_agents/parallel_runner.py`.
- `queue/`: Discovery queue conventions (`NEW -> CLAIMED -> DONE/FAILED/BLOCKED`) for pipeline work items.
  Key entrypoint: `queue/README.md`.
- `mcp_server_local/`: Local MCP server scaffold.
  Key entrypoints: `mcp_server_local/server.py`, `core/integrations/mcp_client.py`.
- `guild/`: Guild task-board workflows and artifacts; currently one of multiple orchestration/state surfaces.
  Key entrypoints: `guild/ACTIVE_TASKS.md` patterns and related scripts.
- `Maelstrom/`: Sub-repo domain implementation (game automation feature plane).
  Entrypoint from AAS side: gRPC bridge integration in `core/ipc_server.py` and IPC conventions in `docs/ipc/IPC_CONVENTIONS.md`.
- `MaelstromToolkit/` (external reference): not present as a top-level folder in this repo snapshot; referenced in `docs/ipc/IPC_CONVENTIONS.md` as optional validator/toolkit path from Project Maelstrom.

## C) Components That Already Match the Remote Cockpit Design

### 1) Local Hub Runtime Surface (strong match)
- Paths: `plugins/local_agent_host/server.py`, `plugins/local_agent_host/runtime_units.py`, `plugins/local_agent_host/queue_client.py`, `plugins/local_agent_host/plugin.py`.
- What it does: Serves HTTP/WS API, queues commands to disk, runs supervised runtime units, persists per-unit metadata/logs, manages work packets and traces.
- Mapping: `Local Hub`, `Agents runtime`, `Artifacts/logs`, `Partial event/log stream`.

### 2) Hub Composition Layer (strong match)
- Paths: `core/managers/hub.py`, `hub.py`, `scripts/aas_orchestrator.py`, `scripts/aas_cli.py`.
- What it does: Wires local agent manager, approvals, agent gateway, event bus, IPC bridge, capability router, web API, startup/shutdown orchestration.
- Mapping: `Local Hub orchestrator`.

### 3) Web API + Streaming Entry Surface (strong match)
- Paths: `core/web_server.py`, `core/ws_manager.py`.
- What it does: FastAPI app with broad endpoint surface, `/ws/events`, `/ws/agents`, approvals routes, local-agent lifecycle routes, and coordination routes.
- Mapping: `Remote control API`, `Live log/event feed transport`, `Approval UI backend`.

### 4) Event Bus + Envelope Model (strong match)
- Paths: `core/event_bus.py`, `core/comm/envelope.py`, `core/comm/nats_event_bridge.py`.
- What it does: Structured event envelopes, in-process publish/subscribe, websocket sink, optional NATS fan-out/in.
- Mapping: `Event stream backbone`, `Audit/event transport primitive`.

### 5) Contracts + Registry (strong match)
- Paths: `contracts/contracts.json`, `contracts/schema/work-packet.v1.schema.json`, `contracts/schema/work-packet-status-result.v1.schema.json`, `contracts/schema/runtime-unit-*.json`, `contracts/schema/event-envelope.v1.schema.json`, `contracts/schema/agent-envelope.v1.schema.json`.
- What it does: Contract-first schema governance with indexed registry and examples.
- Mapping: `Contracts layer`.

### 6) Agent Gateway + Multi-Transport Delivery (strong match)
- Paths: `core/agent_gateway.py`, `core/web_server.py` (`/ws/agents`, `/agents/*`), `tools/parallel_agents/parallel_runner.py`, `tools/opencode_adapter/opencode_adapter.py`.
- What it does: Agent envelopes, check-in/heartbeat, inbound/outbound queues, WS/HTTP/file/git/bus transport support; practical bridge to tool runners.
- Mapping: `CLI/IDE agents` and `agent dispatch fabric`.

### 7) Approval Primitives (match, minimal)
- Paths: `core/approval_manager.py`, `core/web_server.py` (`/approvals`, `/approvals/request`, `/approvals/{id}/approve|reject`).
- What it does: Request/approve/reject lifecycle with persistence to `artifacts/approvals.json` and event/ws notification.
- Mapping: `Approval workflow core`.

### 8) Existing Android Edge Client (match, partial to desired UX)
- Paths: `AndroidApp/app/src/main/java/com/aaroneous/MainActivity.kt`, `MissionControlActivity.kt`, `merlin/MerlinChatViewModel.kt`, `merlin/HttpMerlinRepository.kt`, `merlin/CommandOutboxWorker.kt`.
- What it does: Mobile status view, Mission Control web shell, websocket chat stream, offline command replay queue.
- Mapping: `Android UI foundation`, `Offline-first primitives`.

## D) Partial Matches / Adaptation Targets
- `plugins/local_agent_host/server.py` work-packet and queue model exists but is not a canonical event-sourced job engine.
  Adaptation: introduce append-only `job_events` store and derive packet state from events.
- `core/task_manager.py` + Guild board and `core/blackboard_orchestrator.py` + local-agent work packets are parallel state systems.
  Adaptation: converge on one `RemoteJob` aggregate and keep others as adapters.
- `core/db_manager.py` + `core/db_models.py` persist tasks/events/plugins, but not cockpit-grade job stream/replay semantics.
  Adaptation: add dedicated job/event tables (or separate SQLite DB) and strict ordering/idempotency keys.
- `core/approval_manager.py` is functional but lightweight (JSON file, no explicit role-policy engine).
  Adaptation: move approvals to DB-backed records with policy evaluation per action type.
- `core/security/auth.py` supports token/OIDC scopes but not device pairing + signed request proof chain.
  Adaptation: add pairing challenge flow and per-device signing keys.
- `core/web_server.py` has many useful APIs but no unified `/jobs/*` remote cockpit contract surface.
  Adaptation: add cohesive job-centric endpoints and keep legacy endpoints as compatibility wrappers.
- `core/protocol_manager.py` calls `HandoffRepository`, while `core/db_repositories.py` exposes `GuildRepository` for handoff records.
  Adaptation: fix repository naming/aliasing drift before building remote handoff summaries on top.
- Android UI already has websocket + offline outbox, but not “chat thread per job + approvals + artifact viewer” model.
  Adaptation: add job-thread domain model and map existing networking to `/jobs/*` and `/jobs/{id}/events`.

### Best Insertion Points (Recommended Reuse)
- `plugins/local_agent_host/server.py`: make this the canonical `Local Hub` runtime surface (jobs, execution, artifacts, traces).
- `plugins/local_agent_host/runtime_units.py`: keep as process supervisor/executor backend for CLI/IDE adapters.
- `core/web_server.py`: keep as northbound API gateway; add cohesive `/jobs/*` and unified WS event channels.
- `core/managers/hub.py`: keep as composition root for job service, approvals, agent gateway, and persistence wiring.
- `core/event_bus.py` + `core/ws_manager.py`: reuse for in-process publish + websocket fanout of job events.
- `core/approval_manager.py`: reuse semantics, migrate storage/policy to DB-backed job approvals.
- `core/agent_gateway.py`: reuse for CodeX/Sixth/Cline bridge transport and queue dispatch.
- `contracts/schema/work-packet*.json` + `contracts/contracts.json`: evolve into canonical remote job contracts to avoid greenfield schema churn.

## E) Missing Pieces (Delta List)
- Device pairing & signed requests: **Missing** as a first-class end-to-end protocol.
- WebSocket streaming events/logs: **Partially present** (`/ws/events`, local-agent `/ws`), but missing unified job-scoped stream contract.
- Durable job/event store (SQLite acceptable): **Missing** as a dedicated append-only job/event log with replay.
- Job/Plan/Event/Result contracts for remote control: **Partially present** (`WorkPacket`, `RuntimeUnit*`, `EventEnvelope`) but missing canonical remote cockpit schemas.
- Approval workflow primitives: **Partially present** (request/approve/reject), missing richer policy/roles/audit semantics.
- Agent adapters (VS Code agent queue bridge; CLI runner wrapper): **Partially present** (`agent_gateway`, `parallel_runner`, `opencode_adapter`) but no canonical adapters for CodeX/Sixth/Cline queue protocol.
- Android client: **Present**, but not yet modeled as job-thread cockpit UX.
- Clean handoff summary generator tied to job state: **Partially present** (`/work/packet/verify-summary`, `/work/packet/terminal-outcome`, `HandoffUtility`), not yet automatic per canonical job lifecycle.

## F) Recommended Minimal Implementation Plan (Remote Cockpit v0.1)
1. Freeze `plugins/local_agent_host` as the execution core and define it as the canonical Local Hub runtime for v0.1.
2. Add `RemoteJob` and `JobEvent` schemas in `contracts/schema/` using current `WorkPacket` fields as seed.
3. Register those schemas in `contracts/contracts.json` and add example fixtures.
4. Implement SQLite job/event store (`core/db_manager.py` extension or `core/job_store.py`) with append-only `job_events` and `jobs` projection.
5. Wrap existing work-packet transitions in event writes (create, note, delegate, verify, state-change, completion).
6. Add deterministic projection/replay function: rebuild job state from `job_events` only.
7. Expose cohesive API in `core/web_server.py`: `POST /jobs`, `GET /jobs`, `GET /jobs/{id}`, `POST /jobs/{id}/approve`, `GET /jobs/{id}/artifacts`.
8. Add unified WS stream endpoint (or channel on existing `/ws/events`) for job-scoped events/log lines: `jobs.<job_id>.*`.
9. Map existing approval manager into job actions (execute/delegate/finalize gates) and persist approvals in DB.
10. Keep compatibility shims from current `/work/packet/*` endpoints to new job service until clients migrate.
11. Implement CLI/IDE adapter wrappers as explicit job executors: `codex`, `sixth`, `cline`, `vscode-task`, each producing standardized events.
12. Route adapter execution through existing `agent_gateway` where possible to avoid duplicate transport code.
13. Add artifact convention per job (`artifacts/jobs/<job_id>/`) and write logs/results there from runtime units.
14. Add handoff summary generation endpoint from projected state + artifact index (build on verify-summary/terminal-outcome logic).
15. Implement Android job list/thread screens using existing app architecture (ViewModel + WorkManager + websocket).
16. Reuse `CommandOutboxWorker` pattern for offline `POST /jobs` compose-and-sync.
17. Add Android approvals panel and artifact viewer bound to `/jobs/{id}/events` + `/jobs/{id}/artifacts`.
18. Add device pairing bootstrap endpoint and per-device signing key registration.
19. Enforce signed request verification + scope checks on job mutation endpoints.
20. Add integration tests: create job offline, sync, execute adapter, stream logs, approve, resume/replay after restart.
21. Cut v0.1 scope here; defer advanced policy engine and cross-device conflict resolution to v0.2.

## G) Evidence Appendix

### G1) Index Queries Run (via centralized index)
- Query script: `bash scripts/workspace/search_indexed.sh -Query "<term>"`.
- Query terms file: `artifacts/architecture_report/query_terms.txt`.
- Full captured hits: `artifacts/architecture_report/index_query_hits.txt`.
- Terms executed: `handoff`, `tasklist`, `queue`, `job`, `runner`, `orchestrator`, `dispatcher`, `ipc`, `bridge`, `message bus`, `event`, `events`, `pubsub`, `websocket`, `ws`, `fastapi`, `uvicorn`, `flask`, `grpc`, `signalr`, `http server`, `endpoint`, `router`, `artifacts`, `--out`, `output_dir`, `audit`, `log`, `loguru`, `sqlite`, `database`, `event_store`, `contracts`, `schemas`, `registry`, `manifest`, `pydantic`, `android`, `mobile`, `compose`, `codex`, `sixth`, `cline`, `vscode`, `agent`, `mcp`.
- Representative top hits from indexed results:
  - `handoff` -> `core/protocol_manager.py`
  - `queue` -> `core/ipc_command_queue.py`, `plugins/local_agent_host/queue_client.py`
  - `websocket` -> `core/ws_manager.py`, `AndroidApp/.../HttpMerlinRepository.kt`
  - `fastapi` -> `core/web_server.py`, `plugins/local_agent_host/server.py`
  - `grpc` -> `core/ipc_server.py`, `core/ipc/protos/bridge_pb2_grpc.py`
  - `sqlite` / `database` -> `core/db_manager.py`, `core/db_integration.py`
  - `contracts` -> `contracts/README.md`, `contracts/contracts.json`
  - `android` -> `AndroidApp/app/src/main/...`
  - `agent` / `mcp` -> `core/agent_gateway.py`, `mcp_server_local/server.py`, `core/integrations/mcp_client.py`
  - `--out` section in captured index report returned no hits.

### G2) Key Files Opened/Read
- Core/hub/server/event: `core/managers/hub.py`, `hub.py`, `core/web_server.py`, `core/event_bus.py`, `core/ws_manager.py`, `core/coordination/routes.py`, `core/agent_gateway.py`, `core/capability_router.py`, `core/ipc_server.py`, `core/ipc_command_queue.py`, `core/security/auth.py`, `core/approval_manager.py`, `core/local_agent_manager.py`, `core/blackboard_orchestrator.py`.
- Local hub candidate: `plugins/local_agent_host/README.md`, `plugins/local_agent_host/plugin.py`, `plugins/local_agent_host/server.py`, `plugins/local_agent_host/runtime_units.py`, `plugins/local_agent_host/queue_client.py`.
- Contracts/persistence: `contracts/README.md`, `contracts/contracts.json`, `contracts/schema/work-packet*.json`, `contracts/schema/runtime-unit*.json`, `contracts/schema/event-envelope.v1.schema.json`, `contracts/schema/agent-envelope.v1.schema.json`, `core/db_manager.py`, `core/db_models.py`, `core/db_repositories.py`, `core/protocol_manager.py`.
- Android: `AndroidApp/README.md`, `AndroidApp/docs/README.md`, `AndroidApp/app/build.gradle.kts`, `AndroidApp/app/src/main/java/com/aaroneous/MainActivity.kt`, `MainViewModel.kt`, `MissionControlActivity.kt`, `aas/OpenCodeApiClient.kt`, `merlin/MerlinChatViewModel.kt`, `merlin/HttpMerlinRepository.kt`, `merlin/CommandOutboxWorker.kt`.
- Agent adapter surfaces: `tools/opencode_adapter/README.md`, `tools/parallel_agents/README.md`, `tools/parallel_agents/parallel_runner.py`, `mcp_server_local/README.md`, `core/integrations/mcp_client.py`.

### G3) Lightweight Folder Listings Produced
- Top-level roots listing (`find . -maxdepth 1 -mindepth 1 -type d`).
- Focused root map confirmation for: `core`, `plugins`, `contracts`, `queue`, `AndroidApp`, `docs`, `scripts`, `tools`, `mcp_server_local`, `guild`, `Maelstrom`, `Library`, `Merlin`, `MyFortress`, `Workbench`.
- Depth-limited directory sampling (`find . -maxdepth 2 ...`) with heavy dirs excluded where possible.
