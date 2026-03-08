# AAS Project Index

This index provides a quick reference for the streamlined AAS architecture.

## Core Application (`core/`)
- **`core/managers/`**: Unified core managers.
    - `tasks.py`: Task orchestration (FCFS 2.0).
    - `workspace.py`: Hygiene and defragmentation.
    - `artifacts.py`: Shared storage abstraction.
    - `batch.py`: OpenAI Batch API operations.
    - `protocol.py`: Standard `ManagerProtocol`.
    - `adapters/`: API adapters (Linear, etc.).
- **`core/agents/`**: Agentic logic and workflows.
- **`core/config/`**: Configuration management (RCS).
- **`core/database/`**: Data persistence (SQLAlchemy).
- **`core/ipc/`**: gRPC bridge to Project Maelstrom.
- **`core/plugins/`**: Plugin base classes.

## Plugin Ecosystem (`plugins/`)
- **`ai_assistant/`**: AI research and assistance.
- **`deimos/`**: Wizard101 utility suite.
- **`_deprecated/dance_bot/`**: Wizard101 DanceBot integration (deprecated).
- **`dev_studio/`**: Visual scripting and audits.
- **`home_assistant/`**: Home automation bridge.
- **`home_server/`**: Local service monitoring.
- **`imitation_learning/`**: RL agent logic.
- **`ngrok_plugin/`**: Tunnel management.
- **`sysadmin/`**: System utilities.
- **`gitkraken/`**: GitKraken integration.

## Supporting Files
- **`artifacts/`**: Runtime outputs (ignored by default; only a small allowlist is tracked).
- **`docs/`**: Comprehensive documentation.
    - `START_HERE.md`: Single-path quick start to run the Hub
    - **v1.0.0 Release Planning (8-Repo Ecosystem - NEW):**
        - `8_REPO_RELEASE_STRATEGY_SUMMARY_2026-03-03.md`: **START HERE** - Executive summary of entire 8-repo release strategy
        - `ECOSYSTEM_UNIFIED_RELEASE_PLAN_2026-03-03.md`: Master orchestration strategy (715h, 8 weeks, all 8 repos coordinated)
        - `IMPLEMENTATION_GUIDE_8_REPOS_2026-03-03.md`: Step-by-step template for all 8 repo owners (loose ends analysis, planning, sign-off)
        - `RELEASE_CALENDAR_8_REPOS_2026-03-03.md`: 8-week timeline with milestones, daily standups, weekly syncs
        - `RELEASE_COORDINATION_CONTRACT_2026-03-03.md`: Binding agreement for all 8 repos (commitments, dependencies, sign-off process)
        - `MASTER_COORDINATOR_CHECKLIST_2026-03-03.md`: Day-to-day checklist for release orchestration (dailies, weeklies, phase transitions, release day)
    - **Library v1.0.0 Release Planning (Reference - See Library/docs/):**
        - Library/docs/CLEAN_RELEASE_USER_SUMMARY_2026-03-03.md - Library recommendation to proceed
        - Library/docs/LOOSE_ENDS.md - 8 Library incomplete projects
        - Library/docs/CLEAN_RELEASE_PLAN_2026-03-03.md - Library detailed 4-week plan (100h)
        - Library/docs/RELEASE_EXECUTION_SUMMARY_2026-03-03.md - Library go/no-go matrix
        - Library/docs/RELEASE_TACTICAL_CHECKLIST_2026-03-03.md - Library task checklist
    - `planning/README.md`: Macro restructure planning index (decisions, roadmap, runbooks)
    - `planning/EXPONENTIAL_GROWTH_ROADMAP_2026_2031.md`: **5-year exponential growth strategy (750% acceleration)** - Strategic vision!
    - `guild/ROADMAP.md`: **Master roadmap (guild-wide)** - Start here!
    - `ROADMAP.md`: Repo roadmap (synced from guild master)
    - `GAME_AUTOMATION_ROADMAP.md`: ML/RL learning pipeline (Phase 1-6, detailed)
    - `DESKTOP_GUI_ROADMAP.md`: Native desktop app implementation (5-week plan)
    - `AUTOMATION_ROADMAP.md`: Batch processing & task automation pipeline
    - `ROADMAP_INTEGRATION.md`: **NEW** - Automated task generation from roadmaps
    - `GAME_LEARNING_INTEGRATION.md`: Developer integration guide for ML components
    - `GAME_LEARNING_STATUS.md`: Current status & quick reference for game learning
    - `SECURITY_GUIDELINES.md`: **NEW** - Security best practices & credential management
    - `AI_AGENT_GUIDELINES.md`: Agent collaboration protocols
    - `AGENT_REPO_INTEROP_PROTOCOL.md`: Repo-scoped inter-agent session and handoff protocol
    - `GUILD_GUARDRAILS_RUNBOOK.md`: Guild submodule/protocol/snapshot drift operations runbook
    - `AGENTS.md`: Quick reference for AI assistants
    - `DIVIDE_AND_CONQUER_CANDIDATES.md`: Decomposition targets shortlist
    - `GAME_AUTOMATION_FUNCTIONS.md`: Game automation callable functions
    - `GAME_AUTOMATION_DECOMPOSITION.md`: Game automation capability split notes
    - `LM_STUDIO_SETUP.md`: LM Studio local agent wiring
    - `COMPATIBILITY_MATRIX.md`: Capability-to-provider compatibility snapshot
    - `CAPABILITY_RUNNER_SPEC.md`: Standardized capability invocation behavior
    - `CONTRACT_TOOLING.md`: Contract-first validation tooling and CI hooks
    - `deployment/AAS_INSTALLABLE_EXECUTABLE_ROADMAP.md`: Windows installer and patch-channel rollout plan
    - `deployment/OMNIDIRECTIONAL_STAGING_RUNBOOK_2026-03-08.md`: Lane B/C/D telemetry staging checklist
    - `OMNIDIRECTIONAL_STAGING_VERIFICATION_COMPLETE_2026_03_08.md`: Staging verification report (5/5 checks passed)
    - `PHASE_3_8_QUICK_START_TASKS_8_10.md`: Production deployment tasks #8-#10 (Prometheus/Grafana/Production)
- **`constraints.txt`**: Locked dependency set for reproducible installs
- **`scripts/`**: Utility scripts and unified CLI.
    - `pre-commit-security-check.ps1`: **NEW** - Pre-commit security scanner
    - `check_guild_guardrails.sh`: One-command Guild guardrail verification
    - `publish_guild_guardrails_status.sh`: Emits machine-readable guardrail status JSON
    - `check_guild_guardrails_status_contract.sh`: Validates guardrail status schema/registry/artifact linkage
- **`eng/upgrade-deps.ps1`**: Refresh dependency lock to latest within bounds
- **`scripts/aas_orchestrator.py`**: Preflight + dependency staging launcher (recommended)
- **`public/index.html`**: Unified Launcher + Mission Control UI (Merlin Gate Sequence + view toggle)
- **`handoff/`**: Active task tracking (Markdown view).

## Launcher UI
- **URL**: `http://127.0.0.1:8000/` (Unified launcher + Mission Control)
- **View Toggle**: Unified vs Classic (launcher-only hidden)
- **Preflight Data**: `/.well-known/aas-bootstrap`
- **Runtime Discovery**: `/.well-known/aas-runtime`
- **Health Checks**: `/health` (cached), `/health/raw` (uncached)
- **Screenshot**: `docs/images/launcher_ui.svg` (placeholder)

## Key Entry Points
- **CLI**: `python scripts/aas_cli.py`
- **Hub**: `core/managers/__init__.py`
- **Config**: `core/config/manager.py`

- [Local Agent Access](LOCAL_AGENT_ACCESS.md)
