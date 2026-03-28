# Planning Document Archival & Consolidation Strategy

**Date**: 2026-03-28  
**Status**: Active  
**Purpose**: Document the consolidation of scattered phase roadmaps and archival strategy for duplicates  
**Authority**: [PHASE_X Continuous Model](planning/PHASE_X_LONG_TERM_DEVELOPMENT_ROADMAP_2026_2027.md) → [Continuous Roadmap](PHASE_CONTINUOUS_ROADMAP.md)

---

## Executive Summary

The AAS planning ecosystem previously had **50+ planning documents** spread across multiple directories with overlapping Phase 1–6 descriptions, creating confusion and maintenance burden. This document outlines:

1. **Consolidation Completed**: Unified Phases 2C–6 into single continuous model
2. **Authority Hierarchy Established**: Clear decision-making order
3. **Archival Strategy**: How to handle old duplicate documents
4. **Migration Path**: How to transition references from old → new

---

## Problem Statement

### Before Consolidation

The planning landscape was fragmented:

- **~50 planning documents** across `docs/planning/`, `docs/history/`, `docs/analysis/`, and root directory
- **Multiple conflicting Phase definitions** (Phase 2 described in 5+ different ways)
- **No clear authority hierarchy** for which document was canonical
- **Scattered maintenance burden** with changes needed in multiple places
- **Navigation confusion** for new team members

### Key Examples of Duplication

| Phase | Conflicting Documents | Issue |
|---|---|---|
| Phase 2 | PHASE_2B_EXECUTION_PLAN.md, PHASE_2C_KICKOFF.md, docs/history/phase-2/PHASE_2_4_EXECUTION_PLAN_2026-03-04.md | Different scopes, overlapping descriptions |
| Phase 3 | PHASE_3_KICKOFF.md, PHASE_3_EXECUTION_PLAN_2026_03_09.md, docs/planning/PHASE_3_PLAN.md | Multiple "official" versions |
| Phase 4 | PHASE_4_KICKOFF.md, docs/planning/PHASE_4_ROADMAP.md | Different details, same goals |
| Phase 5 | PHASE_5_KICKOFF.md, PHASE_5_ROADMAP.md | Scattered ownership |
| Phase 6 | PHASE_6_KICKOFF.md, multiple integration roadmaps | Recently completed, needs consolidation |

---

## Solution: Consolidated Authority Model

### New Canonical Structure

```
AUTHORITY HIERARCHY
│
├─ 1. OMNIDIRECTIONAL MAP (Strategic Direction)
│   └─ [OMNIDIRECTIONAL_VECTORED_BRANCHING_ROADMAP_UNIFIED_INDEX_2026.md]
│      (Vectors, frontiers, lanes, collective intelligence archetypes)
│
├─ 2. MASTER ROADMAP SYNC (Federation Coordination)
│   └─ [MASTER_ROADMAP_SYNC.md]
│      (Delegation lanes, Q1-Q4 execution frame, cross-repo sync)
│
├─ 3. PHASE_X CONTINUOUS MODEL (Execution Stages)
│   └─ [planning/PHASE_X_LONG_TERM_DEVELOPMENT_ROADMAP_2026_2027.md]
│      (Stages 0–3, trigger-based progression, KPI gates)
│
├─ 4. LANE PLANS A–D (Implementation Pathways)
│   ├─ [planning/LANE_A_CONTRACT_DESIGN_2026-03-07.md]
│   ├─ [planning/LANE_B_PRODUCER_INTELLIGENCE_PLAN_2026-03-07.md]
│   ├─ [planning/LANE_C_RUNTIME_CONVERGENCE_PLAN_2026-03-07.md]
│   └─ [planning/LANE_D_RELIABILITY_FLYWHEEL_PLAN_2026-03-07.md]
│
├─ 5. CONSOLIDATED PHASE DOCUMENTS
│   ├─ [PHASE_CONTINUOUS_ROADMAP.md] ⭐ (NEW - Phases 2C–6 unified)
│   ├─ [PHASE_CONTINUOUS_NAVIGATION.md] ⭐ (NEW - Hub + quick reference)
│   ├─ [PHASE_2C_KICKOFF.md] (Detailed execution)
│   ├─ [PHASE_3_KICKOFF.md] (Detailed execution)
│   ├─ [PHASE_4_KICKOFF.md] (Detailed execution)
│   ├─ [PHASE_5_KICKOFF.md] (Detailed execution)
│   └─ [PHASE_6_KICKOFF.md] (Detailed execution)
│
└─ 6. OPERATIONAL RUNBOOKS & EXECUTION SURFACES
    ├─ [kernel/reliability/*] (Reliability implementations)
    ├─ [core/*] (Core infrastructure)
    ├─ [tests/*] (Test suites)
    └─ [scripts/*] (Automation scripts)
```

### New Documents Created

1. **[PHASE_CONTINUOUS_ROADMAP.md](PHASE_CONTINUOUS_ROADMAP.md)** ✅
   - Unified view of Phases 2C–6 as continuous progression
   - Shows test accumulation, lane ownership, dependencies
   - Authority hierarchy and progression rules

2. **[PHASE_CONTINUOUS_NAVIGATION.md](PHASE_CONTINUOUS_NAVIGATION.md)** ✅
   - Single entry point for all phase-related info
   - Quick reference tables
   - FAQ and file manifest
   - Contact & escalation

3. **Updated Phase Kickoffs** ✅
   - All PHASE_*_KICKOFF.md files now have navigation headers
   - Link to continuous roadmap, lane plans, and authority hierarchy

4. **Updated [docs/ROADMAP.md](ROADMAP.md)** ✅
   - New header section points to continuous roadmap
   - Strategic navigation table
   - Authority hierarchy diagram

---

## Archival Strategy

### Phase 1: Identify Candidates for Archival

Documents to archive (identified as duplicates/redundant):

#### Scattered Phase Roadmaps

| Document | Reason | Action |
|---|---|---|
| `docs/history/phase-2/PHASE_2_4_EXECUTION_PLAN_2026-03-04.md` | Superseded by PHASE_2C_KICKOFF.md | Archive |
| `docs/PHASE_3_EXECUTION_PLAN_2026_03_09.md` | Duplicate of PHASE_3_KICKOFF.md | Archive |
| `docs/planning/PHASE_4_ROADMAP.md` | Superseded by PHASE_4_KICKOFF.md | Archive |
| `docs/planning/PHASE_5_ROADMAP.md` | Superseded by PHASE_5_KICKOFF.md | Archive |
| Multiple floating phase roadmaps in `docs/planning/` | Duplicates | Archive |

#### Scattered Discovery & Planning Docs

| Document | Reason | Action |
|---|---|---|
| `docs/planning/OMNIDIRECTIONAL_DISCOVERY_ROADMAP_2026.md` | Superseded by OMNIDIRECTIONAL_VECTORED_BRANCHING_ROADMAP_UNIFIED_INDEX_2026.md | Keep (reference) |
| Various `LONG_TERM_ROADMAP_*.md` files (submodule copies) | Reference only, not authoritative | Keep (reference) |
| Historical roadmaps in `docs/history/` | Historical record | Archive to archive directory |

### Phase 2: Archive Process

**Archive Directory**: `docs/archive/planning-consolidation-2026-03-28/`

**Archive Contents**:

```
docs/archive/planning-consolidation-2026-03-28/
├── README.md
│   └─ Explains why these were archived and which documents replaced them
├── scattered-phase-roadmaps/
│   ├── PHASE_2_4_EXECUTION_PLAN_2026-03-04.md
│   ├── PHASE_3_EXECUTION_PLAN_2026_03_09.md
│   ├── PHASE_4_ROADMAP.md
│   └── [other phase roadmaps]
└── historical-records/
    ├── phase-2/
    ├── phase-3/
    └── [other historical phases]
```

**Archive README Template**:

```markdown
# Archived Planning Documents (2026-03-28)

These documents were archived as part of the Phase Roadmap Consolidation initiative.

## Why Were These Archived?

The AAS planning ecosystem had become fragmented with ~50 planning documents spread across multiple directories. To improve clarity and reduce maintenance burden, we consolidated all phases into a unified continuous model.

## What Replaced These?

- **Old scattered phase kickoffs** → [PHASE_CONTINUOUS_ROADMAP.md](../PHASE_CONTINUOUS_ROADMAP.md)
- **Old execution plans** → Individual [PHASE_X_KICKOFF.md](../) files with unified structure
- **Old discovery roadmaps** → [OMNIDIRECTIONAL_VECTORED_BRANCHING_ROADMAP_UNIFIED_INDEX_2026.md](../planning/)

## How to Find What You Need

1. **For current phase information**: [PHASE_CONTINUOUS_ROADMAP.md](../PHASE_CONTINUOUS_ROADMAP.md)
2. **For quick reference**: [PHASE_CONTINUOUS_NAVIGATION.md](../PHASE_CONTINUOUS_NAVIGATION.md)
3. **For strategic direction**: [OMNIDIRECTIONAL_VECTORED_BRANCHING_ROADMAP_UNIFIED_INDEX_2026.md](../planning/)
4. **For execution stages**: [PHASE_X_LONG_TERM_DEVELOPMENT_ROADMAP_2026_2027.md](../planning/)

## Historical Reference

If you need specific historical information from an archived document, the files are preserved here for reference.
```

### Phase 3: Update References

**Where to Update**:

1. **Cross-references in docs/** (Search for old file names)
2. **MASTER_ROADMAP_SYNC.md** (Update inventory of reviewed docs)
3. **Project management tools** (Linear, Jira, etc.)
4. **README files** (Update links)

**Before/After Examples**:

```markdown
BEFORE:
See [PHASE_3_EXECUTION_PLAN_2026_03_09.md](docs/PHASE_3_EXECUTION_PLAN_2026_03_09.md)

AFTER:
See [PHASE_3 details](docs/PHASE_CONTINUOUS_ROADMAP.md#phase-3-memory-substrate-distributed-memory-fabric)
or [PHASE_3_KICKOFF.md](PHASE_3_KICKOFF.md) for implementation details
```

### Phase 4: Cleanup (Optional - After Verification)

**Only perform cleanup after**:
- ✅ All references updated
- ✅ Archives created and verified
- ✅ Team agrees duplicate info is preserved
- ✅ Historical records secured

**Cleanup Actions** (not yet performed, requires approval):
1. Move identified duplicate files to archive
2. Update git history references (if needed)
3. Verify CI/CD not dependent on old file paths
4. Confirm no external links broken

---

## Migration Guide for Team

### If You Have Links to Old Documents

**Old Pattern**:
```markdown
[Phase 3 Plan](docs/PHASE_3_EXECUTION_PLAN_2026_03_09.md)
[Phase 4 Roadmap](docs/planning/PHASE_4_ROADMAP.md)
```

**New Pattern**:
```markdown
[Phase 3 Plan](docs/PHASE_CONTINUOUS_ROADMAP.md#phase-3-memory-substrate)
[Phase 4 Details](PHASE_4_KICKOFF.md)
[Phase 4 in Continuous Model](docs/PHASE_CONTINUOUS_ROADMAP.md#phase-4-autonomy-engine)
```

### If You're Creating New Phase Planning Docs

**Follow This Authority Order**:

1. ✅ Reference strategic direction (Omnidirectional Map)
2. ✅ Align with PHASE_X execution model (stages, KPI gates)
3. ✅ Update relevant Lane Plan
4. ✅ Update PHASE_CONTINUOUS_ROADMAP.md if phase progression changes
5. ✅ Update PHASE_CONTINUOUS_NAVIGATION.md if navigation changes
6. ✅ Do NOT create new scattered phase roadmaps—add to existing ones

---

## Documents to Keep (Strategic Authority)

These remain as canonical authority sources:

### Core Strategic

- **[OMNIDIRECTIONAL_VECTORED_BRANCHING_ROADMAP_UNIFIED_INDEX_2026.md](planning/OMNIDIRECTIONAL_VECTORED_BRANCHING_ROADMAP_UNIFIED_INDEX_2026.md)**
  - Source of direction for all 10 vectors
  - Collective intelligence archetype framework
  - Overlap matrix guidance
  - Authority: 1st in hierarchy

- **[MASTER_ROADMAP_SYNC.md](MASTER_ROADMAP_SYNC.md)**
  - Synchronization baseline for federation
  - 10 delegation lanes definition
  - Q1-Q4 execution frame
  - Authority: 2nd in hierarchy

- **[PHASE_X_LONG_TERM_DEVELOPMENT_ROADMAP_2026_2027.md](planning/PHASE_X_LONG_TERM_DEVELOPMENT_ROADMAP_2026_2027.md)**
  - Execution stages (0–3) and trigger-based progression
  - KPI gates and readiness criteria
  - Prioritization (RICE) model
  - Authority: 3rd in hierarchy

### Lane Planning

- **[LANE_A_CONTRACT_DESIGN_2026-03-07.md](planning/LANE_A_CONTRACT_DESIGN_2026-03-07.md)**
- **[LANE_A_GOVERNANCE_DECISION_MODEL_2026-03-07.md](planning/LANE_A_GOVERNANCE_DECISION_MODEL_2026-03-07.md)**
- **[LANE_B_PRODUCER_INTELLIGENCE_PLAN_2026-03-07.md](planning/LANE_B_PRODUCER_INTELLIGENCE_PLAN_2026-03-07.md)**
- **[LANE_C_RUNTIME_CONVERGENCE_PLAN_2026-03-07.md](planning/LANE_C_RUNTIME_CONVERGENCE_PLAN_2026-03-07.md)**
- **[LANE_D_RELIABILITY_FLYWHEEL_PLAN_2026-03-07.md](planning/LANE_D_RELIABILITY_FLYWHEEL_PLAN_2026-03-07.md)**

### Operational Runbooks & Execution

- All files under `kernel/reliability/`
- All files under `core/`
- All test files under `tests/`
- All implementation files under `scripts/`

---

## Implementation Timeline

### Phase 1: Immediate (2026-03-28 – 2026-04-04)

✅ **COMPLETED**:
- Create PHASE_CONTINUOUS_ROADMAP.md
- Create PHASE_CONTINUOUS_NAVIGATION.md
- Update all PHASE_*_KICKOFF.md with navigation headers
- Update docs/ROADMAP.md with strategic header
- This document (archival strategy)

### Phase 2: Verification (2026-04-04 – 2026-04-11)

- [ ] Cross-check all references to old documents
- [ ] Verify CI/CD not dependent on old paths
- [ ] Confirm external links (GitHub, etc.) working
- [ ] Get team sign-off on archival list

### Phase 3: Archive Creation (2026-04-11 – 2026-04-18)

- [ ] Create `docs/archive/planning-consolidation-2026-03-28/`
- [ ] Create README.md explaining archival
- [ ] Move identified documents to archive
- [ ] Commit archive directory to git

### Phase 4: Cleanup (Optional - Requires Approval)

- [ ] Update MASTER_ROADMAP_SYNC.md (remove archived docs)
- [ ] Remove old file paths from project (if safe)
- [ ] Update any CI/CD references
- [ ] Final verification and team communication

---

## Benefits of Consolidation

### For Team Members

- ✅ Single place to find phase information
- ✅ Clear authority hierarchy—no conflicting versions
- ✅ Navigation headers in all phase docs
- ✅ Consistent structure across phases
- ✅ Easier onboarding for new team members

### For Maintainers

- ✅ Fewer documents to update
- ✅ Clear decision rules for what goes where
- ✅ Reduced duplication burden
- ✅ Easier to add new phases
- ✅ Better traceability of changes

### For Governance

- ✅ Authority hierarchy explicitly stated
- ✅ Lane ownership clear and documented
- ✅ Trigger-based progression (no calendar confusion)
- ✅ All phases track KPI gates
- ✅ Better alignment with Federation model

---

## Document Maintenance Going Forward

### When to Update PHASE_CONTINUOUS_ROADMAP.md

- Phase status changes
- Authority references change
- Lane ownership shifts
- Progression gates move
- Major dependency changes

### When to Update Individual Phase Kickoffs

- Phase scope expands or contracts
- Test counts change significantly
- New components added
- Lane ownership changes

### When to Update PHASE_CONTINUOUS_NAVIGATION.md

- New phases added
- Progress milestones reached
- Lane details change
- Authority hierarchy updated

---

## FAQ

**Q: Why were old documents archived instead of deleted?**  
A: Archives preserve historical record and allow reference if needed. Easy to recover if a document was archived incorrectly.

**Q: Can I still view archived documents?**  
A: Yes, they'll be in `docs/archive/planning-consolidation-2026-03-28/` for reference.

**Q: What if I find a document that should have been archived but wasn't?**  
A: Create an issue in the project tracker or contact your lane owner. We can add it to the next cleanup cycle.

**Q: Does archival mean we won't update old plans anymore?**  
A: Correct. All updates go to the canonical sources:
- [PHASE_CONTINUOUS_ROADMAP.md](PHASE_CONTINUOUS_ROADMAP.md)
- Individual [PHASE_*_KICKOFF.md](../PHASE_*_KICKOFF.md) files
- Lane plans in [docs/planning/LANE_*.md](planning/)

**Q: How do I create a new phase roadmap?**  
A: Don't create a new scattered document. Instead:
1. Add to [PHASE_CONTINUOUS_ROADMAP.md](PHASE_CONTINUOUS_ROADMAP.md)
2. Create a [PHASE_X_KICKOFF.md](../PHASE_X_KICKOFF.md) with detailed execution
3. Update the relevant [Lane Plan](planning/)
4. Update [PHASE_CONTINUOUS_NAVIGATION.md](PHASE_CONTINUOUS_NAVIGATION.md)

---

## Contact & Escalation

- **Phase consolidation questions**: Check [PHASE_CONTINUOUS_NAVIGATION.md](PHASE_CONTINUOUS_NAVIGATION.md#contact--escalation)
- **Archive access requests**: Contact your lane owner
- **Authority hierarchy disputes**: Escalate to [PHASE_X governance cadence](planning/PHASE_X_LONG_TERM_DEVELOPMENT_ROADMAP_2026_2027.md#8-governance-cadence-continuous--event-driven)

---

**Last Updated**: 2026-03-28 (Archival Strategy Document)

[← Back to Continuous Roadmap](PHASE_CONTINUOUS_ROADMAP.md) | [Navigation Hub →](PHASE_CONTINUOUS_NAVIGATION.md)
