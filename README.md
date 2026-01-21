# Aaroneous Automation Suite (AAS) - Integration Hub

AAS serves as the **central integration hub** for the Aaroneous Dev Library, enabling cross-project communication via **schema-validated IPC** (Inter-Process Communication). It provides a reliable, versioned contract system for components to exchange data without tight coupling.

## Unified Ecosystem Architecture
- **AAS Hub (Python):** The central orchestrator for plugins, AI assistance, and home server management.
- **Project Maelstrom (C#):** Located in `game_manager/maelstrom`, handling memory-level state and UI automation.
- **Deimos (Python):** Located in `core/deimos`, providing advanced logic and questing capabilities.
- **DanceBot (Python):** Deprecated; archived in `plugins/_deprecated/dance_bot`.
- **IPC Backbone (C#):** File-based messaging system for cross-project data exchange.

For a detailed project index, see [docs/INDEX.md](docs/INDEX.md).

## High-Level Architecture
AAS acts as an integration hub, orchestrating multiple agents and adapters via schema-based contracts. It centralizes entry points under `eng/` and `tools/`.

### Canonical Models & Capabilities
- Canonical model scope and taxonomy: `Library/ARCHITECTURE.md`
- Capability provider inventory: `Library/CAPABILITY_INVENTORY.md`

### Contracts
- All contracts are defined in `contracts/`.
- Schemas use JSON Schema (draft 2020-12) and live in `contracts/schema/`.
- Examples for validation live in `contracts/examples/`.
- Contract registry: `contracts/contracts.json`.

### Orchestration & IPC
- Scripts in `eng/` manage contract validation, IPC routing, consumer loops, and orchestration.
- Adapters and agent priorities are configured in `tools/`.

### Redundancy & Divide-and-Conquer
- Multiple agents/adapters can process contracts in parallel.
- Agent priority and plugin registry are managed in `tools/opencode_adapter/adapter_config.json` and `tools/master_adapter/adapter_registry.json`.

### Extending AAS
- To add a new contract: create schema and example, update `contracts/contracts.json`.
- To add a new adapter: register in `tools/master_adapter/adapter_registry.json`.
- See [docs/adapter_extensibility.md](docs/adapter_extensibility.md) for a step-by-step guide.

### Integration Testing
- See [tests/orchestration_integration_test.md](tests/orchestration_integration_test.md) for orchestration test template and instructions.

### Best Practices
- Prefer additive/backwards-compatible contract changes.
- Validate all contract examples in CI.
- Centralize entry points and avoid ad-hoc scripts.

## Key Features
- **Resilient Configuration:** Type-safe validation with Pydantic and secure local secret management.
- **Autonomous Handoff Protocol (AHP):** A seamless development loop between Linear, ChatGPT 5.2 Pro, and Sixth.
- **Onboard AI Assistant:** Integrated GPT-5.2 Pro for real-time strategy and code generation.
- **Watch and Learn:** Imitation learning plugin to record and automate player actions in any game (see [Game Automation Roadmap](docs/GAME_AUTOMATION_ROADMAP.md)).
- **AAS Dev Studio:** Internal code editor and terminal for self-building capabilities.
- **IPC System:** Schema-validated messaging for reliable inter-component communication.

## Getting Started
1. Validate contracts: `eng/validate-contracts.ps1`
2. Orchestrate contract processing: `eng/opencode_orchestrate.ps1`
3. IPC routing: `eng/ipc-router.ps1`, `eng/ipc-consumer-loop.ps1`, `eng/ipc-claim.ps1`

## Dependency Management
Install dependencies with a shared lock for reproducible builds:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -c constraints.txt
```

Refresh the lock to the latest versions within safe bounds:

```powershell
.\eng\upgrade-deps.ps1 -RunTests
```

## Launch Hub
Use the orchestrator to pre-stage dependencies (LM Studio, Docker, network) and start
the Hub with runtime registry support:

```powershell
python scripts/aas_orchestrator.py launch
```

Runtime discovery is available at `/.well-known/aas-runtime` once the Hub is up.
The unified launcher + Mission Control UI is served at `/` (view toggle for Classic vs Unified).
Bootstrap preflight data is available at `/.well-known/aas-bootstrap`.
The launcher UI shows the Merlin Gate Sequence before transitioning into Mission Control.

## IPC Quick Start

### Launch Router
```powershell
.\eng/ipc-router.ps1  # Continuous routing
```

### Add Consumer
```powershell
.\eng/ipc-consumer-loop.ps1 -Channel commands -ConsumerId myWorker
```

### Validate Contracts
```powershell
.\eng\validate-contracts.ps1
```

See [docs/ipc/IPC_CONVENTIONS.md](docs/ipc/IPC_CONVENTIONS.md) for full IPC guide.

## Project Maelstrom (Game Automation)
The Wizard101/Maelstrom game automation stack has been split into its own repo: https://github.com/Aarogaming/AutoWizard101.git. Use that project for game-side bots, server, and toolkit; AAS will integrate via plugins/APIs when needed.

## Game Learning Initiative 🎮🧠

AAS is evolving toward **autonomous game learning** through behavioral cloning and reinforcement learning.

**Current Status**: Foundation built, training pipeline in development  
**Goal**: AI agent that "watches" gameplay and learns to replicate complex behaviors  
**Timeline**: 9-12 months to working policy

### Quick Links
- 📋 [Full Roadmap](docs/GAME_AUTOMATION_ROADMAP.md) - 6-phase plan with technical details
- 🛠️ [Integration Guide](docs/GAME_LEARNING_INTEGRATION.md) - For developers implementing features
- 📊 [Status Tracker](docs/GAME_LEARNING_STATUS.md) - Current progress and next steps

### What Works Today
- ✅ Record gameplay sessions (state + actions)
- ✅ Vision-based UI analysis (GPT-4o)
- ✅ Real-time game state streaming (gRPC)
- ✅ Pre-built automation bots
