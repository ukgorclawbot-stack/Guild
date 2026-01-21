# Project Maelstrom — Next 100 Tasks

This backlog expands beyond the current 20-item list in `docs/TODO.md`. IDs continue from MM-020.
Hub-side or cross-repo dependencies are noted in the Task column.

Progress:
- Completed: MM-032, MM-033, MM-034, MM-036, MM-037, MM-038, MM-039, MM-041, MM-042, MM-043, MM-044, MM-045, MM-047, MM-049, MM-050, MM-051, MM-052, MM-053, MM-054, MM-065, MM-069.

## P0 — Release Blockers (MM-021..MM-035)

| ID | Priority | Task |
|---|---|---|
| MM-021 | P0 | High-DPI audit: Main shell (dashboard, sidebar, status ribbon) at 125/150/175% |
| MM-022 | P0 | High-DPI audit: Settings form at 125/150/175% |
| MM-023 | P0 | High-DPI audit: Manage Scripts form at 125/150/175% |
| MM-024 | P0 | High-DPI audit: Plugin Manager + Installer surfaces at 125/150/175% |
| MM-025 | P0 | High-DPI audit: dialogs (GitHub import/install, warnings) at 125/150/175% |
| MM-026 | P0 | Fix clipping/spacing from DPI audit (apply minimal layout fixes) |
| MM-027 | P0 | Input bridge: eliminate focus-loss race (window transition lag) |
| MM-028 | P0 | Input bridge: multi-monitor focus guard to prevent stray clicks |
| MM-029 | P0 | SmartPlay auto-pause correctness under focus loss + resume logic |
| MM-030 | P0 | OCR tuning: PSM modes for health/mana/energy/gold HUD |
| MM-031 | P0 | Expand HUD template library for critical bars/counters |
| MM-032 | P0 | Hub: add `/maelstrom/heartbeat` endpoint + store latest payload |
| MM-033 | P0 | Hub: gRPC client consumes `manifest_json` and heartbeat stream |
| MM-034 | P0 | Align Hub command registry with Maelstrom capabilities manifest |
| MM-035 | P0 | Update release readiness report post DPI/Input/OCR work |

## P1 — Integration + Stability (MM-036..MM-070)

| ID | Priority | Task |
|---|---|---|
| MM-036 | P1 | Heartbeat payload: include guards summary + zone label |
| MM-037 | P1 | Heartbeat payload: include policy snapshot (profile/mode/path/loaded UTC) |
| MM-038 | P1 | Guild outbox: versioned heartbeat schema + retention cleanup |
| MM-039 | P1 | Hub: persist last heartbeat per client for health view |
| MM-040 | P1 | Hub UI: show heartbeat-based status in ribbon when available |
| MM-041 | P1 | gRPC ExecuteCommand: support `start_bot`/`stop_bot`/`pause_bot` mappings |
| MM-042 | P1 | gRPC ExecuteCommand: add `run_script` for script path/name |
| MM-043 | P1 | gRPC GetConfig: include policy snapshot + live guard state |
| MM-044 | P1 | gRPC SetConfig: allow resource guard thresholds + save settings |
| MM-045 | P1 | gRPC SetConfig: enable/disable audio recognizer toggle |
| MM-046 | P1 | Preflight guard: potion/energy checks before script start |
| MM-047 | P1 | Dashboard: SmartPlay queue summary (count/status) |
| MM-048 | P1 | Settings: learn-mode profile toggles + seek/avoid flags |
| MM-049 | P1 | Dashboard: SmartPlay status card (paused/running/blocked) |
| MM-050 | P1 | Dashboard: add “Run Macro” quick action button |
| MM-051 | P1 | Settings: add Macro Recorder launch entry |
| MM-052 | P1 | Macro Runner: add “Open Macros Folder” button |
| MM-053 | P1 | Script Library: add tooltips for source/author/credits |
| MM-054 | P1 | Script Library: filter by type (native/external/reference) |
| MM-055 | P1 | Script Library: show detailed metadata panel (source/author/credits) |
| MM-056 | P1 | Script Library: update status indicator when upstream changed |
| MM-057 | P1 | Script Library: add default feed fallback + retry flow |
| MM-058 | P1 | Script metadata: cache resolved repo info (owner/repo/tag) |
| MM-059 | P1 | Packaged releases: embed full library by default |
| MM-060 | P1 | Launcher: detect Wizard101 default paths before prompting |
| MM-061 | P1 | Launcher: detect launcher state (login/patch/play) |
| MM-062 | P1 | Status ribbon: display launcher state when present |
| MM-063 | P1 | Overlay HUD: align fonts/colors with dashboard palette |
| MM-064 | P1 | Overlay HUD: show sync/guards/zone labels |
| MM-065 | P1 | Settings: resource guard thresholds UI (health/energy/potion) |
| MM-066 | P1 | Resource guard: auto-queue potion refill run |
| MM-067 | P1 | Resource guard: energy gating for pet/bazaar tasks |
| MM-068 | P1 | Audio cue mapping UI (enable/disable cues) |
| MM-069 | P1 | Run history panel: show last 10 events with timestamps |
| MM-070 | P1 | Update MAELSTROM_COMMAND_REGISTRY.md to reflect manifest + gRPC |

## P2 — Features + UX (MM-071..MM-100)

| ID | Priority | Task |
|---|---|---|
| MM-071 | P2 | FSM base class for SmartPlay behaviors |
| MM-072 | P2 | Behavior Tree nodes (Selector/Sequence/Leaf) |
| MM-073 | P2 | Example QuestChainFSM implementation |
| MM-074 | P2 | Example BazaarFSM implementation |
| MM-075 | P2 | Unit tests for FSM/BehaviorTree transitions |
| MM-076 | P2 | Persist SmartPlay queue to disk + reload on launch |
| MM-077 | P2 | SmartPlay task import/export (JSON) |
| MM-078 | P2 | SQLite telemetry schema (RunLog/EventLog) |
| MM-079 | P2 | Telemetry writer for run start/stop/guard events |
| MM-080 | P2 | Telemetry viewer panel in Settings |
| MM-081 | P2 | Logging redaction for sensitive fields |
| MM-082 | P2 | Toggle to disable telemetry and purge logs |
| MM-083 | P2 | Template calibration wizard (ROI preview per resolution) |
| MM-084 | P2 | Minigame template library: Tower Challenge |
| MM-085 | P2 | Minigame template library: Hoard Hunt |
| MM-086 | P2 | Calibration per resolution for templates |
| MM-087 | P2 | WizWiki cache refresh workflow (offline data) |
| MM-088 | P2 | Convert world assets to `wizwiki_zones.json` |
| MM-089 | P2 | Map routes: Bazaar/Pet Pavilion/Commons |
| MM-090 | P2 | Pathfinding graph for Commons/Bazaar |
| MM-091 | P2 | Resource runner: reagents + wooden chests |
| MM-092 | P2 | Resource-aware gating (energy/mana/potions) |
| MM-093 | P2 | Overlay HUD mini-mode toggle |
| MM-094 | P2 | Design samples export to `Scripts/.cache/design_samples` |
| MM-095 | P2 | Player preview mode: refine hide/show rules |
| MM-096 | P2 | Add script type tags to manifests (native/external/reference) |
| MM-097 | P2 | Complete attribution for remaining scripts |
| MM-098 | P2 | Project Manager: portable ZIP option |
| MM-099 | P2 | Project Manager: install/update error logging |
| MM-100 | P2 | Project Manager: version check before launch |

## P3 — Backlog / Research (MM-101..MM-120)

| ID | Priority | Task |
|---|---|---|
| MM-101 | P3 | Minigame automation: Tower Challenge pilot |
| MM-102 | P3 | Minigame automation: Hoard Hunt pilot |
| MM-103 | P3 | Minigame automation: Bazaar snipe pilot |
| MM-104 | P3 | Audio cue triggers for combat/boss fights |
| MM-105 | P3 | Advanced OCR for non-standard fonts |
| MM-106 | P3 | Script hot-reload without app restart |
| MM-107 | P3 | Overlay HUD: hotkey/help overlay |
| MM-108 | P3 | Task learning: capture player inputs into macros |
| MM-109 | P3 | Offline WizWiki extraction pipeline (no runtime scraping) |
| MM-110 | P3 | Knowledge surfacing panel (guides/monster behavior) |
| MM-111 | P3 | Script curation/rating UI (read-only) |
| MM-112 | P3 | Marketplace bridge link to Hub-managed listings |
| MM-113 | P3 | Seek/avoid routing using offline data |
| MM-114 | P3 | Unify execution bridge (script runner + SmartPlay + guards) |
| MM-115 | P3 | Resource runs: auto-refill routing (health/mana/potions) |
| MM-116 | P3 | Adaptive resolution support beyond 1280x720 |
| MM-117 | P3 | Localization groundwork for UI labels |
| MM-118 | P3 | Accessibility pass (font scaling + contrast) |
| MM-119 | P3 | Safe mode startup (disable plugins/scripts) |
| MM-120 | P3 | Audit bundled scripts for obsolete/replace candidates |
