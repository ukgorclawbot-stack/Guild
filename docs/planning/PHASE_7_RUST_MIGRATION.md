# Phase 7: Core Daemon Rust Migration

## Goal
Transition the core AAS backend orchestration (currently `hub.py`) from Python into a compiled Rust daemon to improve latency, stability, and distribution.

## Strategic Approach
1. **Hybrid Operation:** The Rust daemon will take over the HTTP/WebSocket serving and IPC routing first, while delegating complex tasks (LLM interactions, PyTorch ML models) to a secondary Python worker via gRPC.
2. **Tauri Integration:** The existing `dashboard/src-tauri` workspace will be expanded into a unified `aas-core` workspace that contains both the Desktop UI and the headless daemon.

## Milestones

### Milestone 1: Core Web & Websocket Extraction
- Rewrite the `FastAPI` server and `ws_manager` logic into `axum` (Rust).
- Ensure the Rust daemon can read `.env` and `config.yaml` identically to Python.
- *Outcome:* The Mission Control UI talks directly to a Rust process on port 8000.

### Milestone 2: IPC Backbone Rewrite
- Move the file-based / ZeroMQ IPC logic into Rust.
- Rust acts as the central router for messages between `Project Maelstrom` (C#), the Python AI worker, and the UI.
- *Outcome:* Sub-millisecond IPC routing.

### Milestone 3: Python as a Service
- Refactor the remaining Python logic (Langchain/LLM, imitation learning wrappers) into a standalone `ml_worker.py` script.
- The Rust daemon spawns `ml_worker.py` as a subprocess on boot and communicates via standard gRPC.
- *Outcome:* Python memory/GIL limitations no longer block the core supervisor loop.

## Next Actions
- [ ] Initialize `crates/aas-daemon` alongside `dashboard/src-tauri`.
- [ ] Migrate `core/config.py` logic to Rust `serde` structures.
- [ ] Stand up a barebones `axum` server mirroring the `/health` and `/status` endpoints.
