# Aaroneous Automation Suite (AAS) - Integration Hub

AAS serves as the **central integration hub** for the Aaroneous Dev Library, enabling cross-project communication via **schema-validated IPC** (Inter-Process Communication). It provides a reliable, versioned contract system for components to exchange data without tight coupling.

## Start Here (10 minutes)
- **New to AAS?** Begin with `docs/START_HERE.md` for a single-path setup.
- **Want the UI?** See `dashboard/README.md` for the Mission Control dashboard.
- **Monitoring System?** See `monitoring/README.md` - Docker Compose monitoring stack for Mesh Coordinator

## Quick Start (Windows)
For a fresh Windows installation:
1. Ensure Python 3.11+ is installed.
2. Open PowerShell as Administrator and run:
```powershell
.\scripts\windows\setup_windows_env.ps1 -Full
```
3. Edit the newly created `.env` file to add your API keys.
4. Start the hub:
```powershell
.\.venv\Scripts\Activate.ps1
python hub.py
```
For more details, check out `docs/WINDOWS_SETUP.md`.

## Quick Start (Linux/macOS)
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -c constraints.txt
python scripts/aas_cli.py setup
python scripts/aas_orchestrator.py launch
python scripts/aas_cli.py health
```

**Start Monitoring** (5 minutes):
```bash
cd monitoring
docker-compose up -d
# Access: Prometheus (http://localhost:9090), Grafana (http://localhost:3000), AlertManager (http://localhost:9093)
```

Optional CLI alias:
```bash
./scripts/aas health
```
```powershell
.\scripts\aas.ps1 health
```

## Unified Ecosystem Architecture
- **AAS Hub (Python):** The central orchestrator for plugins, AI assistance, and home server management.
- **Project Maelstrom (C#):** Located in `game_manager/maelstrom`, handling memory-level state and UI automation.
- **Deimos (Python):** Located in `core/deimos`, providing advanced logic and questing capabilities.
- **DanceBot (Python):** Deprecated; archived in `plugins/_deprecated/dance_bot`.
- **IPC Backbone (C#):** File-based messaging system for cross-project data exchange.

For a detailed project index, see [docs/INDEX.md](docs/INDEX.md).

## High-Level Architecture
AAS acts as an integration hub, orchestrating multiple agents and adapters via schema-based contracts. It centralizes entry points under `eng/` and `tools/`.

### Wave 2 Consolidation (Production Ready) ✅
AAS features **3 canonical modules** providing unified APIs for batch processing, health monitoring, and game automation:

- **[core.batch_datamodel](core/batch_datamodel.py)** - Canonical batch domain entities (313 LOC, 16 tests)
- **[core.manager_health_protocol](core/manager_health_protocol.py)** - Standardized lifecycle & health patterns (474 LOC, 24 tests)
- **[core.subsystem_interfaces](core/subsystem_interfaces.py)** - Unified game automation protocols (491 LOC, 28 tests)

**Quick Start:**
```python
# Batch processing
from core.batch_datamodel import BatchResult, BatchPrediction

# Health monitoring
from core.manager_health_protocol import ManagerHealthContract, StatusPayloadBuilder

# Game automation
from core.subsystem_interfaces import DecisionEngine, GameContext
```

**Documentation:**
- 📋 [Quick Reference](WAVE_2_QUICK_REFERENCE.md) - 30-second examples
- 📖 [Migration Guide](WAVE_2_MIGRATION_GUIDE.md) - Phase-by-phase adoption
- ✅ [Validation Report](WAVE_2_FINAL_VALIDATION.md) - Test results & quality metrics
- 🗂️ [Complete Index](WAVE_2_CODE_CONSOLIDATION_INDEX.md) - Full module reference

**Status:** 68/68 tests passing (100% coverage), Phase 1 migration complete, production-ready.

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
- **Plugin Ecosystem:** Dynamic plugin discovery, auto-registration, and capability-based architecture with 30+ plugins.
- **Onboard AI Assistant:** Integrated GPT-5.2 Pro for real-time strategy and code generation.
- **Watch and Learn:** Imitation learning plugin to record and automate player actions in any game (see [Game Automation Roadmap](docs/GAME_AUTOMATION_ROADMAP.md)).
- **AAS Dev Studio:** Internal code editor and terminal for self-building capabilities.
- **IPC System:** Schema-validated messaging for reliable inter-component communication.

## Automation Pipeline (Quick Start)

Enable automation helpers via `.env`:

```bash
# Optional pipeline webhook (JSON payload)
AAS_PIPELINE_WEBHOOK_URL=https://your-webhook.example

# Auto-implement batch results
AAS_BATCH_AUTO_IMPLEMENT=true

# Roll back failed implementation writes
AAS_IMPLEMENT_ROLLBACK_ON_FAIL=true

# Git safety (branch + optional commit)
AAS_GIT_SAFETY_ENABLED=true
AAS_GIT_SAFETY_CREATE_BRANCH=true
AAS_GIT_SAFETY_COMMIT=false
```

Pipeline dashboard endpoints:

- `GET /automation/pipelines`
- `GET /automation/pipelines/{run_id}`
- `GET /automation/dashboard`

## Plugin System

AAS features a robust plugin ecosystem with automatic discovery and lifecycle management.

### Plugin Management CLI

Manage plugins with the dedicated CLI tool:

```bash
# List all discovered plugins
python scripts/plugin_cli.py list

# List with detailed information
python scripts/plugin_cli.py list --verbose

# Test a specific plugin
python scripts/plugin_cli.py test zyte_repo_discovery

# Validate plugin structure and manifests
python scripts/plugin_cli.py validate

# Show all plugin capabilities
python scripts/plugin_cli.py capabilities
```

### Plugin APIs (Hub)

The hub exposes a unified inventory + capability registry and a generic command
invocation endpoint:

```bash
# Unified inventory (local + runtime + submodules)
curl http://localhost:8000/plugins/inventory

# Inventory status
curl http://localhost:8000/plugins/status

# Capability registry
curl http://localhost:8000/capabilities

# Invoke a plugin command
curl -X POST http://localhost:8000/plugins/capability_registry/command \
  -H "Content-Type: application/json" \
  -d '{"command":"capability.registry.echo","args":{"message":"hello"}}'
```

Legacy endpoints remain for compatibility but should be migrated:
`/plugins/list`, `/registry/nodes`, `/registry/status`, `/registry/capabilities`.

### Available Plugins

Key plugins in the ecosystem:

- **zyte_repo_discovery**: GitHub repository discovery and analysis using Zyte API
- **ai_assistant**: GPT-powered coding assistant and strategy advisor
- **imitation_learning**: Record and automate game actions through ML
- **home_server**: Home automation integration (Home Assistant, IoT)
- **dev_studio**: Internal code editor and development environment
- **maelstrom**: Game automation for Wizard101 (memory editing, UI automation)
- **playwright_automation**: Browser automation for web scraping

See `plugins/` directory for full list. Each plugin includes:
- `aas-plugin.json` or `manifest.json`: Manifest with capabilities, version, dependencies
- `README.md`: Usage documentation and integration guide
- `config.schema.json` (if applicable): Configuration schema for validation

### Plugin Configuration

Configure plugins in `config.yaml`:

```yaml
plugins:
  auto_discover: true
  auto_start: true
  timeout_seconds: 30

  zyte_repo_discovery:
    enabled: true
    scheduled_discovery:
      enabled: true
      frequency: "weekly"
```

Environment-specific settings go in `.env`:

```bash
ZYTE_API_KEY=your_key_here
LINEAR_API_KEY=your_key_here
```

Validate your environment template and contract before push:

```bash
python scripts/validate_env_contract_schema.py --contract config/env-contract.json --schema config/env-contract.schema.json
python scripts/validate_env_contract.py --contract config/env-contract.json --env-file .env.example
```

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

## Docker Quick Start
Run the Hub + NATS with Docker Compose:

```bash
docker compose up --build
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
