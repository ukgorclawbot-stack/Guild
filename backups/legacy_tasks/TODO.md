# Project Maelstrom — Consolidated To-Do

## Status Update

**Task management has been moved to AAS Hub** - See `../../AaroneousAutomationSuite/guild/ACTIVE_TASKS.md` for all cross-project tasks.

This file now contains **Project Maelstrom-specific TODOs** only (internal engine work, UI polish, vision improvements).

---

## Active Task List (Prioritized + Claimed)

Priority legend: P0 (release blocker), P1 (high), P2 (medium), P3 (low).

| ID | Priority | Task | Status | Assignee |
|---|---|---|---|---|
| MM-001 | P0 | High-DPI audit + fix clipping at 125/150/175 scaling | Blocked (needs manual UI testing) | Codex |
| MM-002 | P0 | Input Bridge hardening for focus-loss race conditions | Queued | Codex |
| MM-003 | P1 | Hub heartbeat/status reporting from Maelstrom to AAS Hub | Done | Codex |
| MM-004 | P1 | Capability handshake export (capabilities.json + gRPC GetCapabilities) | Done | Codex |
| MM-005 | P1 | OCR tuning to 95%+ HUD accuracy | Queued | Codex |
| MM-006 | P2 | Overlay HUD modernization to match dashboard theme | Queued | Codex |
| MM-007 | P2 | Template library expansion for minigame cues | Queued | Codex |
| MM-008 | P2 | SmartPlay queue status + learn-mode toggles in UI | Queued | Codex |
| MM-009 | P2 | Resource guards (health/energy/potion) + auto-pause refinement | Queued | Codex |
| MM-010 | P2 | Resource runners with auto-refill queueing | Queued | Codex |
| MM-011 | P2 | Behavior scaffolding (FSM + Behavior Tree base classes) | Queued | Codex |
| MM-012 | P2 | Local SQLite telemetry schema + run/event logging | Queued | Codex |
| MM-013 | P3 | Script cataloging (native/external/reference) + player preview rules | Queued | Codex |
| MM-014 | P2 | Complete script attribution for remaining library entries | Queued | Codex |
| MM-015 | P3 | Project Manager/Installer view consolidation + status layout cleanup | Queued | Codex |
| MM-016 | P3 | Launch Wizard101 default path probing + launcher state detection | Queued | Codex |
| MM-017 | P2 | Wiki fetch helper pipeline into wizwiki JSON cache | Queued | Codex |
| MM-018 | P3 | Convert world assets into wizwiki_zones.json + map assets | Queued | Codex |
| MM-019 | P2 | Add "Run Macro" nav entry wired to Macro Runner | Done | Codex |
| MM-020 | P2 | Fix Script Library status filter + show author/source in main list | Done | Codex |

## Completed Tasks ✅

| Task | Description | Completed By |
|-------|-------------|-------------|
| Radical UI Redesign | Implement Sidebar/Dashboard architecture | 2026-01-02 |
| Wizard101 Theme | Apply navy + gold palette across all forms | 2026-01-02 |
| UI Redesign | Complete radical UI overhaul | 2026-01-02 |
| Input Bridge | Implement snap-to-window system with focus guards | 2026-01-02 |
| Script Library | Implement manifest-based script management system | 2026-01-02 |
| Policy & Guards | Implement ExecutionPolicyManager with runtime guards | 2026-01-02 |
| Portable Build | Create portable ZIP builds without registry dependencies | 2026-01-02 |
| CI/CD Validation | Set up automated UI regression tests and secret scanning | 2026-01-02 |
| Bots | Halfang Farming, Bazaar Reagent, Pet Dance launcher | 2026-01-02 |
| Sync Indicators | Real-time window/focus/resolution monitoring | 2026-01-02 |
| BridgeCoordinator | Thin coordinator for non-UI consumers | 2026-01-10 |

---

## Engine Improvements

- [ ] **High-DPI Audit:** Fix any remaining clipping at 150% and 175% scaling
  - Test at 100%, 125%, 150%, 175% on Windows 10 and 11
  - Fix UI clipping/overflow issues
  - **Blocker for M1 Gold Release**
  - **Priority**: HIGH
  - **Estimated**: 3-5 days

- [ ] **Overlay HUD:** Modernize in-game overlay to match new Dashboard aesthetic
  - Apply wizard palette (navy + gold)
  - Modernize fonts and spacing
  - Add task status indicators
  - **Priority**: MEDIUM
  - **Estimated**: 2-3 days

- [ ] **Input Bridge Hardening:** Eliminate race conditions in focus-loss detection
  - Edge cases: window transition lag, multi-monitor focus, timer races
  - Target: <1 errant click per 100 hours (currently ~1/50 hours)
  - **Priority**: HIGH
  - **Estimated**: 5-7 days

- [ ] **OCR Tuning:** Optimize Tesseract PSM modes for HUD elements
  - Target: 95%+ accuracy on health/mana/energy/gold bars
  - Template library expansion for common HUD elements
  - **Priority**: MEDIUM
  - **Estimated**: 3-5 days

- [ ] **Template Library:** Expand `Resources/Templates` for mini-game cues
  - Capture high-quality templates for score screens, tower layout, card sequences
  - Create calibration script for player resolution/UI scale
  - **Priority**: MEDIUM
  - **Estimated**: 2-3 weeks

---

## Advanced Features

- [ ] **Behavior Scaffolding:** Implement FSM/Behavior Tree framework
  - Design state machine pattern (4-5 core methods)
  - Design behavior tree pattern (Selector, Sequence, Leaf nodes)
  - Example implementations: QuestChainFSM, BazaarFSM
  - **Priority**: MEDIUM
  - **Estimated**: 2-3 weeks

- [ ] **Local SQLite Telemetry:** Define schema for run metrics
  - RunLog table (session metadata)
  - EventLog table (timestamped events)
  - Dashboard queries for analytics
  - **Priority**: MEDIUM
  - **Estimated**: 1-2 weeks

- [ ] **Pathfinding Graph:** Implement graph-based pathfinding for common areas
  - Capture path data for Bazaar, Pet Pavilion, Commons
  - A* implementation for shortest path
  - **Priority**: LOW
  - **Estimated**: 3-4 weeks

- [ ] **Mini-Game Automation:** Tower Challenge, Hoard Hunt, Bazaar Snipe
  - Tower: Move selection based on board state
  - Hoard Hunt: Target selection (highest-value items)
  - Bazaar: Price threshold + bidding logic
  - **Priority**: LOW
  - **Estimated**: 4-6 weeks

---

## Release Readiness

**M1 Gold Freeze Status**: Active
- **Completion**: ~90%
- **Blocking Issues**:
  - High-DPI audit (150%/175%)
  - Input safety validation (need  target <1/100 hours)
  - Vision accuracy tuning (target 95%+)

**M2 Prerequisites** (Hub Integration):
- Launch arguments (`--hub-url`, `--api-key`)
- Heartbeat API (POST `/maelstrom/heartbeat`)
- Guild directory monitoring
- Plugin gating enforcement

---

## Notes

All cross-project task coordination now managed by AAS Hub. Use `../../AaroneousAutomationSuite/guild/ACTIVE_TASKS.md` for:
- Parallel processing tasks (PM-001 through PM-005)
- Hub integration tasks (AAS-300 through AAS-304)
- Sprint planning and prioritization across entire ecosystem

See [PARALLEL_PROCESSING_TASKS.md](../../lm-studio-parallel-agents/PARALLEL_PROCESSING_TASKS.md) for detailed PM-001 implementation guide.
