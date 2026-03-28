# OpenCode Sandbox Extraction Summary
**Date:** March 28, 2026  
**Status:** Initial Assessment Complete

## 📊 Sandbox Content Overview

| Sandbox | .md Files | Key Finding | Value |
|---------|-----------|-------------|-------|
| **curious-moon** | 2,408 | Meta-learning specs, phase plans, extensive planning | HIGH |
| curious-knight | 0 | Empty/minimal | UNKNOWN |
| eager-knight | 2,205 | Guild audits, phase completion reports | MEDIUM |
| glowing-falcon | 2,205 | Guild integration docs | MEDIUM |
| lucky-squid | 2,205 | Operational guides | MEDIUM |
| **nimble-orchid** | 2,543 | **UI PHASE PLANNING** (3x files) + extensions | **CRITICAL** |
| witty-nebula | 2,399 | Phase integration guides | MEDIUM |

---

## 🎯 Critical Discovery: UI Phase Planning in nimble-orchid

### Files Found (Root Level - Unique to nimble-orchid)

1. **PHASE1_COMPONENT_ARCHITECTURE_UI_WIREFRAMES.md** (CRITICAL)
   - Comprehensive UI/UX design for specialized component systems
   - Design system (React 18, Tailwind CSS 3.3, Framer Motion)
   - 50+ component library spec
   - Color palettes for 3 UIs: Dionysus (Blue), Odin (Purple), Merlin (Pink)
   - Responsive design, accessibility (WCAG 2.1 AA)
   - Status: DRAFT - For Review

2. **GOAL_SPECIALIZED_COMPONENT_UIS.md** (CRITICAL)
   - Strategic vision: Personalized UIs for 3 ecosystem branches
   - **Dionysus** (Library) - Document & Knowledge Management Hub
   - **Odin** (Guild) - Workflow Orchestration & Task Suggestion Engine
   - **Merlin** - Personal Life Assistant
   - Core responsibilities and features for each UI
   - Status: Vision document

3. **IMPLEMENTATION_PLAN_SPECIALIZED_UIS.md** (CRITICAL)
   - Detailed implementation phases (Weeks 1-4+)
   - Frontend/Backend/Infrastructure tasks
   - The Three Pillars architecture
   - Specific deliverables per phase
   - Status: Planning document

4. **SPECIALIZED_UIS_QUICK_REFERENCE.md** (USEFUL)
   - Quick reference guide for specialized UIs
   - Feature checklists
   - Navigation maps

---

## 🔄 Duplicate Files Across Sandboxes

### Universal Duplicates (All Sandboxes)
- `docs/maelstrom/UI_POLISH_TODO.md` — exists in all 7
- `docs/maelstrom/` — complete identical structure in all
- `.kiro/specs/meta-learning-architecture/` — cloned template in all
- `plugins/*/MIGRATION_GUIDE.md` — identical across all plugin directories
- `docs/DESKTOP_GUI_ROADMAP.md` — found in multiple (eager-knight, others)
- `docs/maelstrom/README.md` — duplicate

### Common Duplicates in 4+ Sandboxes
- Phase quick start guides
- Governance docs
- Deployment checklists
- Integration guides

---

## 📋 Catalog by File Type

### Planning Documents (High Value)
- Phase roadmaps: ✅ curious-moon, nimble-orchid
- Lane plans A-D: ✅ curious-moon
- Memory architecture docs (30+ files): ✅ curious-moon, eager-knight
- UI planning (NEW): ✅ **nimble-orchid only**
- AI governance docs: ✅ curious-moon
- Autonomy documents: ✅ curious-moon

### Architecture & Technical Specs (Medium Value)
- CODEX task queue specs: ✅ curious-moon
- Guild system summaries: ✅ curious-moon, nimble-orchid
- Plugin architecture: ✅ multiple sandboxes
- Hive/Swarm mesh specs: ✅ curious-moon

### Execution Docs (Medium Value)
- Phase completion reports: ✅ eager-knight
- Guild audit reports: ✅ eager-knight, nimble-orchid
- Deployment checklists: ✅ all
- CI/CD runbooks: ✅ multiple

### Reference Guides (Low-Medium Value)
- Quick start guides: ✅ all
- Navigation guides: ✅ all
- Quick reference sheets: ✅ all

---

## 🎯 Integration Recommendations

### TIER 1: MUST INTEGRATE (Critical)
**UI Phase Planning** (from nimble-orchid):
- [ ] Copy 4 UI planning files to `docs/planning/UI_PHASE_PLANNING/`
- [ ] Create navigation link in PHASE_CONTINUOUS_ROADMAP.md
- [ ] Assess if UI phases (1-5) map to current Phases 2C-6
- [ ] Decision: Standalone UI vector or integrated phases?

**Meta-Learning Architecture** (from curious-moon):
- [ ] Review if .kiro/specs/ differs from main codebase
- [ ] Extract any improvements to architecture docs
- [ ] Consolidate duplicate specs

### TIER 2: SHOULD INTEGRATE (High Value)
**Memory Layer Documentation** (from curious-moon):
- [ ] 30+ memory architecture docs
- [ ] Consolidate into unified memory design doc
- [ ] Extract to `docs/architecture/MEMORY_LAYER_SPECIFICATION.md`

**Guild Integration Guides** (from nimble-orchid, curious-moon):
- [ ] Extract Guild-specific integration docs
- [ ] Update Guild federation artifacts

**Phase Completion Reports** (from eager-knight):
- [ ] Review all phase reports for lessons learned
- [ ] Consolidate into PHASE_CONTINUOUS_ROADMAP.md

### TIER 3: OPTIONAL (Medium Value)
**Duplicate Cleanup**:
- [ ] Archive duplicates from 4+ sandboxes
- [ ] Keep 1 canonical copy per file
- [ ] Update archival strategy document

**Quick Reference Guides**:
- [ ] Consolidate 20+ quick reference files
- [ ] Create unified navigation hub

---

## 📁 Sandbox Structure Summary

### Common Directory Structure (Across all 7)
```
sandbox/
├── .kiro/specs/
│   ├── meta-learning-architecture/     (identical clone)
│   ├── game-automation-maximization/
│   └── optimization-plan/
├── docs/
│   ├── planning/                       (100+ planning docs)
│   ├── api/
│   ├── deployment/
│   ├── maelstrom/                      (identical in all)
│   ├── analysis/
│   └── history/
├── plugins/
│   ├── */MIGRATION_GUIDE.md            (identical copies)
│   └── [15+ plugins]
├── Maelstrom/                          (only in nimble-orchid)
├── UAF/                                (only in nimble-orchid)
└── GuildTray/                          (only in curious-moon)
```

---

## 🚀 Next Steps (Priority Order)

### Session 1: UI Phase Planning Integration
1. ✅ Read 4 UI phase files from nimble-orchid
2. Analyze UI architecture against current Phases
3. Decide: Standalone UI vector OR integrated phases?
4. Create UI phase navigation/integration doc
5. Copy UI planning files to main codebase

### Session 2: Memory Architecture Consolidation
1. Extract 30+ memory docs from curious-moon
2. Consolidate into unified spec
3. Add to PHASE_3_KICKOFF.md (Memory Substrate)
4. Create `docs/architecture/MEMORY_LAYER.md`

### Session 3: Guild & Phase Reports Integration
1. Review Guild audit reports
2. Consolidate phase completion reports
3. Update archival strategy
4. Clean up duplicates

---

## 📊 Statistics

- **Total Sandbox Storage**: ~40-50 GB across 7 sandboxes
- **Unique Planning Docs**: ~150-200 (after deduplication)
- **Duplicate Files**: ~40+ (identical copies across 4+ sandboxes)
- **UI Planning Files**: 4 files, **CRITICAL VALUE**
- **Memory Architecture Docs**: 30+ files
- **Phase Documentation**: 100+ files
- **Plugin Specs**: 50+ files (mostly duplicates)

---

## ✅ Completion Criteria

This extraction is complete when:
1. All TIER 1 UI planning files are in main codebase ✅
2. All TIER 2 memory docs are consolidated ✅
3. Guild integration docs are updated ✅
4. Archival strategy executed ✅
5. All duplicates identified and archived ✅
6. Main codebase has unified navigation ✅

