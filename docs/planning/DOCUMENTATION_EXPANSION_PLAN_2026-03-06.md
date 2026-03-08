# AAS Documentation Expansion & Modernization Plan

**Date**: March 6, 2026  
**Status**: Research Complete - Ready for Execution  
**Scope**: AaroneousAutomationSuite 8-Repo Ecosystem  
**Owner**: Documentation Task Force

---

## Executive Summary

The AaroneousAutomationSuite has **extensive planning infrastructure** with 70+ planning documents, 20+ memory layer designs, multiple roadmaps (4787+ lines), and cross-repo coordination artifacts. However, systematic expansion and modernization are needed to address:

- **Fragmentation**: Planning docs scattered across 8 repos with inconsistent cross-linking
- **Staleness**: Some phase markers outdated, deprecation markers lack formal workflow
- **Discovery**: No centralized registry mapping 70+ planning docs to each other
- **Automation**: Limited automated validation of planning doc consistency
- **Integration**: Weak bridging between repo-specific roadmaps and master plans

This plan establishes a **phased approach** to expand, integrate, and modernize documentation infrastructure while maintaining operational continuity.

---

## Current State Assessment

### Strengths

✅ **Comprehensive Coverage**
- 70+ planning documents in `docs/planning/`
- Unified 4787-line ROADMAP.md with 5-phase structure
- Library long-term roadmap (323 lines) with fail-closed execution contracts
- 8-repo release strategy with coordination contracts

✅ **Strong Foundations**
- Template system (`CODEX_MINI_PRD_TEMPLATE.md`)
- Research-first scaffolding system
- Contract validation infrastructure
- Agent interop protocol (V1)

✅ **Active Maintenance**
- Recent updates (2026-02-15, 2026-03-03, 2026-03-06)
- Multiple completion certificates
- Governance task exports
- Component lifecycle tracking

### Gaps Identified

🔴 **Critical Gaps**
1. No cross-repo documentation registry or dependency graph
2. Missing automated consistency checks for planning docs
3. Inconsistent phase numbering across repos (Phases 0-6 scattered)
4. Weak integration bridges between 8 repo roadmaps
5. No formal deprecation workflow for outdated planning docs

🟡 **Medium Priority Gaps**
1. AGENTS.md files (15) lack standardized cross-references to planning docs
2. Limited scaffolding for roadmap/planning doc generation
3. No validation gates for planning doc updates (unlike contracts)
4. Unclear ownership boundaries for cross-repo planning artifacts

🟢 **Low Priority Gaps**
1. Documentation testing strategy not as mature as code testing
2. Version control for planning docs less strict than schemas
3. Discovery index for implemented features → planning docs

---

## Expansion Strategy

## Phase E0: Foundation & Registry (Weeks 1-2)

**Objective**: Establish centralized documentation registry and baseline audit

### Deliverables

1. **Cross-Repo Documentation Registry** (`docs/registry/DOCUMENTATION_REGISTRY.json`)
   ```json
   {
     "planning_docs": [
       {
         "path": "docs/planning/ARCH_RESTRUCTURE_ROADMAP.md",
         "repo": "AAS",
         "category": "architecture",
         "phase": "Phase 0-3",
         "status": "active",
         "dependencies": ["DECISIONS.md", "PHASE_0_HYGIENE_RUNBOOK.md"],
         "last_updated": "2026-02-10",
         "owner": "Core Team"
       }
     ],
     "roadmaps": [...],
     "scaffolding": [...],
     "deprecated": [...]
   }
   ```

2. **Documentation Dependency Graph** (visual + machine-readable)
   - Bidirectional link map between all planning docs
   - Orphan detection (unreferenced docs)
   - Circular dependency warnings
   - Phase alignment visualization

3. **Baseline Audit Report** (`docs/registry/BASELINE_AUDIT_2026-03-06.md`)
   - Complete inventory of 70+ planning docs + 8 roadmaps
   - Deprecation markers audit
   - Phase consistency check
   - Cross-reference validation

### Validation Gates
```bash
python scripts/validate_doc_registry.py
python scripts/check_doc_dependencies.py
python scripts/audit_phase_alignment.py
```

---

## Phase E1: Templates & Scaffolding (Weeks 3-4)

**Objective**: Expand scaffolding system for documentation generation

### Deliverables

1. **Roadmap Template** (`docs/templates/ROADMAP_TEMPLATE.md`)
   - Standardized structure for repo-specific roadmaps
   - Phase numbering conventions
   - Cross-repo dependency declarations
   - Update frequency and ownership fields

2. **Phase Execution Runbook Template** (`docs/templates/PHASE_RUNBOOK_TEMPLATE.md`)
   - Based on existing `PHASE_0_HYGIENE_RUNBOOK.md` pattern
   - Includes: objectives, deliverables, validation gates, exit criteria
   - Integration with task tracking (Linear/GitHub Issues)

3. **Integration Guide Template** (`docs/templates/INTEGRATION_GUIDE_TEMPLATE.md`)
   - Cross-repo coordination patterns
   - Contract-based integration checklist
   - Handoff protocols (extending AHP)

4. **Documentation Scaffolding Script** (`scripts/scaffold_planning_doc.py`)
   ```python
   # Usage: python scripts/scaffold_planning_doc.py --type roadmap --repo Library
   # Generates: Library/docs/ROADMAP.md from template with repo-specific context
   ```

### Validation Gates
```bash
python scripts/validate_templates.py
python scripts/test_scaffolding_generation.py
```

---

## Phase E2: Automation & Validation (Weeks 5-6)

**Objective**: Implement automated consistency and quality checks

### Deliverables

1. **Documentation Validation Scripts**
   - `scripts/validate_planning_docs.py`
     - Check internal links (markdown references)
     - Validate phase numbering consistency
     - Detect broken cross-repo references
     - Check ownership assignments
   
   - `scripts/validate_roadmap_timelines.py`
     - Verify timeline math (week counts, dependencies)
     - Check phase ordering consistency
     - Validate milestone declarations
   
   - `scripts/check_deprecation_markers.py`
     - Audit deprecated document flags
     - Check migration guide existence
     - Validate sunset timelines

2. **CI Integration** (`.github/workflows/validate-docs.yml`)
   ```yaml
   name: Validate Documentation
   on: [push, pull_request]
   jobs:
     validate:
       - run: python scripts/validate_planning_docs.py
       - run: python scripts/validate_roadmap_timelines.py
       - run: python scripts/check_deprecation_markers.py
       - run: python scripts/validate_doc_registry.py
   ```

3. **Pre-commit Hooks**
   - Auto-update last_modified timestamps
   - Check for broken internal links before commit
   - Enforce template compliance for new planning docs

### Validation Gates
```bash
pytest tests/test_doc_validation.py
eng/validate-docs.ps1  # New script modeled on validate-contracts.ps1
```

---

## Phase E3: Integration Bridges (Weeks 7-8)

**Objective**: Create bridging documents connecting fragmented planning artifacts

### Deliverables

1. **8-Repo Coordination Matrix** (`docs/coordination/8_REPO_COORDINATION_MATRIX.md`)
   | Repo | Current Phase | Dependencies | Integration Points | Owner |
   |------|---------------|--------------|-------------------|-------|
   | AAS | Phase 2 (40%) | Library, Maelstrom | gRPC, Task Manager | Core |
   | Library | Phase L1 | Guild, AAS | Component Registry | Library Team |
   | Guild | Phase G0 | Library, Workbench | Lifecycle Events | Guild Core |
   | ... | ... | ... | ... | ... |

2. **Phase Alignment Map** (`docs/coordination/PHASE_ALIGNMENT_MAP.md`)
   - Visual timeline showing how repo phases interconnect
   - Dependency chains (e.g., Library L0 → Guild G0 → AAS Phase 3)
   - Critical path analysis
   - Parallel execution opportunities

3. **Capability Discovery Index** (`docs/coordination/CAPABILITY_DISCOVERY_INDEX.md`)
   - Links planning docs to implemented features
   - Status tracking (planned → in-progress → complete)
   - Auto-generated from codebase scanning + planning docs

4. **Integration Runbook** (`docs/coordination/INTEGRATION_RUNBOOK.md`)
   - Standard procedures for cross-repo changes
   - Contract update workflows
   - Coordinated release sequences
   - Rollback protocols

### Validation Gates
```bash
python scripts/validate_coordination_matrix.py
python scripts/check_phase_dependencies.py
python scripts/generate_capability_index.py
```

---

## Phase E4: Governance & Lifecycle (Weeks 9-10)

**Objective**: Establish documentation lifecycle management and ownership

### Deliverables

1. **Documentation Governance Policy** (`docs/governance/DOCUMENTATION_GOVERNANCE.md`)
   - Ownership model (per-repo vs cross-repo)
   - Update cadence (weekly/monthly/quarterly)
   - Review and approval workflows
   - Deprecation and archival procedures

2. **Deprecation Workflow** (`docs/governance/DEPRECATION_WORKFLOW.md`)
   - Formal process for marking docs deprecated
   - Migration guide requirements
   - Sunset timeline (30/60/90 days)
   - Archival location (`docs/archive/`)

3. **Documentation Update Procedures** (`docs/governance/UPDATE_PROCEDURES.md`)
   - When to update ROADMAP vs planning docs
   - Cross-repo notification requirements
   - Version control best practices
   - Backward compatibility rules

4. **Ownership Registry** (`docs/registry/OWNERSHIP_REGISTRY.json`)
   ```json
   {
     "docs/planning/ARCH_RESTRUCTURE_ROADMAP.md": {
       "primary_owner": "Core Team",
       "reviewers": ["Architecture Board"],
       "update_frequency": "monthly",
       "last_review": "2026-02-10"
     }
   }
   ```

### Validation Gates
```bash
python scripts/validate_ownership_assignments.py
python scripts/check_review_due_dates.py
python scripts/audit_governance_compliance.py
```

---

## Phase E5: Expansion & New Documents (Weeks 11-12)

**Objective**: Create missing documents identified in gap analysis

### Priority-Ranked New Documents

#### High Priority (Must Have)
1. **Cross-Repo Integration Guides** (8 documents)
   - `docs/integration/AAS_LIBRARY_INTEGRATION.md`
   - `docs/integration/AAS_MAELSTROM_INTEGRATION.md`
   - `docs/integration/LIBRARY_GUILD_INTEGRATION.md`
   - `docs/integration/GUILD_WORKBENCH_INTEGRATION.md`
   - etc.

2. **Missing Phase Runbooks**
   - `docs/planning/PHASE_1_FOUNDATION_RUNBOOK.md`
   - `docs/planning/PHASE_2_AUTOMATION_RUNBOOK.md`
   - `docs/planning/PHASE_3_INTELLIGENCE_RUNBOOK.md`

3. **Agent-Planning Cross-References**
   - Update 15 AGENTS.md files with standardized planning doc references
   - Create `docs/agents/AGENT_PLANNING_INTEGRATION.md`

#### Medium Priority (Should Have)
4. **Testing Strategy for Planning Docs**
   - `docs/testing/DOCUMENTATION_TESTING_STRATEGY.md`
   - Parallel to contract testing approach

5. **Scaffolding Extension Docs**
   - `docs/scaffolding/DOCUMENTATION_GENERATION.md`
   - `docs/scaffolding/ROADMAP_GENERATION.md`

6. **Version Control Guidelines**
   - `docs/governance/PLANNING_DOC_VERSIONING.md`
   - When to version vs when to update in-place

#### Low Priority (Nice to Have)
7. **Feature Implementation Tracking**
   - `docs/tracking/FEATURE_IMPLEMENTATION_INDEX.md`
   - Links planned features to PRs/commits

8. **Historical Archive Index**
   - `docs/archive/ARCHIVE_INDEX.md`
   - Searchable index of deprecated docs with context

### Validation Gates
```bash
python scripts/validate_new_documents.py
python scripts/check_template_compliance.py
```

---

## Implementation Timeline

### Week-by-Week Breakdown

**Note**: Timelines below represent **target completion dates**, not enforced start dates. Early completion is strongly encouraged. Phases can overlap and run in parallel where dependencies allow.

| Complete By | Phase | Deliverables | Validation |
|-------------|-------|--------------|------------|
| Week 1 | E0.1 | Doc Registry (JSON) | validate_doc_registry.py |
| Week 2 | E0.2 | Dependency Graph + Baseline Audit | check_doc_dependencies.py |
| Week 3 | E1.1 | Templates (Roadmap, Runbook, Integration) | validate_templates.py |
| Week 4 | E1.2 | Scaffolding Scripts | test_scaffolding_generation.py |
| Week 5 | E2.1 | Validation Scripts (links, timelines, deprecation) | pytest tests/test_doc_validation.py |
| Week 6 | E2.2 | CI Integration + Pre-commit Hooks | eng/validate-docs.ps1 |
| Week 7 | E3.1 | 8-Repo Matrix + Phase Map | validate_coordination_matrix.py |
| Week 8 | E3.2 | Capability Index + Integration Runbook | generate_capability_index.py |
| Week 9 | E4.1 | Governance Policy + Deprecation Workflow | validate_ownership_assignments.py |
| Week 10 | E4.2 | Update Procedures + Ownership Registry | audit_governance_compliance.py |
| Week 11 | E5.1 | High-Priority New Docs (Integration, Runbooks) | validate_new_documents.py |
| Week 12 | E5.2 | Agent Cross-References + Med/Low Priority Docs | check_template_compliance.py |

**Acceleration Opportunity**: Phases E0-E2 can run concurrently with staggered starts. Aim to complete all phases 1-2 weeks ahead of target.

---

## Risk Management

### Critical Risks

1. **Documentation Drift During Expansion**
   - **Risk**: Active development continues while we reorganize docs
   - **Mitigation**: Phase E0 quickly establishes registry; frequent syncs with active branches

2. **Cross-Repo Coordination Overhead**
   - **Risk**: 8 repos means 8x coordination cost
   - **Mitigation**: Start with 2-3 most connected repos (AAS, Library, Guild); expand incrementally

3. **Breaking Existing Workflows**
   - **Risk**: Changes to doc structure break agent references or CI
   - **Mitigation**: Maintain backward compatibility; use redirects/aliases; phased rollout

### Medium Risks

4. **Ownership Ambiguity**
   - **Risk**: Unclear who approves changes to cross-repo docs
   - **Mitigation**: Explicit ownership registry in Phase E4

5. **Validation Script Maintenance**
   - **Risk**: New scripts become stale or brittle
   - **Mitigation**: Include in CI; treat scripts as first-class code with tests

6. **Template Rigidity**
   - **Risk**: Templates too strict, stifle creativity
   - **Mitigation**: Templates are guidelines, not mandates; escape hatches allowed

---

## Success Metrics

### Quantitative Metrics

- **Coverage**: 100% of planning docs in registry by Week 2
- **Link Health**: <2% broken internal links by Week 6
- **Phase Consistency**: 100% phase alignment across repos by Week 8
- **Deprecation Clarity**: 0 unmarked deprecated docs by Week 10
- **New Doc Adoption**: 8 integration guides + 3 phase runbooks by Week 12

### Qualitative Metrics

- **Developer Experience**: "Easier to find relevant planning docs" (survey)
- **Cross-Repo Collaboration**: "Clearer handoff protocols" (team feedback)
- **Documentation Confidence**: "Planning docs are trustworthy and up-to-date" (agent feedback)

---

## Design Decisions & Rationale

### Decided Approaches (Locked In)

1. **Deprecation Policy**: Archive in `docs/archive/` with redirect links
   - **Rationale**: Preserves historical context, enables rollback if needed, maintains broken link safety

2. **Agent Instructions Integration**: AGENTS.md files will link to curated planning docs
   - **Rationale**: Improves agent context without overwhelming; max 5-7 key links per AGENTS.md

3. **Validation Strictness**: Warn-then-block approach
   - **Phase E2**: CI warnings only (non-blocking)
   - **Phase E4+**: CI blocks on failures after governance rules established
   - **Rationale**: Allows initial adoption without friction, hardens after patterns proven

4. **Template Enforcement**: Tiered requirement model
   - **Required**: Roadmaps, phase runbooks, integration guides
   - **Recommended**: Governance docs, architectural decisions
   - **Optional**: Research explorations, brainstorming notes
   - **Rationale**: Balances consistency with creative freedom

5. **Cross-Repo Ownership**: Single-threaded ownership with review matrix
   - **Model**: Each doc has one primary owner (repo-aligned), but cross-repo reviews required for integration docs
   - **Rationale**: Clear accountability without bottlenecks; conflicts resolved by owner with reviewer input

---

## Next Steps

### Immediate Actions (Starting Now)

**Status**: ✅ Approved - Single stakeholder (user), single worker (agent)  
**Phase E0 Owner**: Assigned to current agent  
**Start Date**: March 6, 2026

1. ✅ **Stakeholder approval** - Granted
2. ✅ **Phase E0 owner assigned** - Current agent
3. ⏭️ **Begin Phase E0 execution immediately**
4. ⏭️ **Create `docs/registry/` directory** in AAS repo
5. ⏭️ **Run initial audit of planning docs**

### Phase E0 Execution (In Progress)

**Target**: Complete by Week 1 (March 13, 2026) - aim for earlier completion

1. ⏭️ Run initial audit of `docs/planning/README.md` (70+ docs)
2. ⏭️ Begin building `DOCUMENTATION_REGISTRY.json` manually
3. ⏭️ Set up dependency tracking tool (JSON + simple graph)
4. ⏭️ Draft baseline audit report template
5. ⏭️ Identify quick wins (easy broken links to fix)

---

## Appendix: Document Inventory

### Key Planning Documents (Subset)

**AAS Main Repo**
- `docs/planning/README.md` - Planning index (70+ docs)
- `docs/ROADMAP.md` - Unified roadmap (4787 lines)
- `docs/INDEX.md` - Master index
- `docs/planning/DECISIONS.md` - Architecture decisions
- `docs/planning/ARCH_RESTRUCTURE_ROADMAP.md` - Restructure plan
- `docs/planning/CODEX_MINI_PRD_TEMPLATE.md` - PRD template
- `docs/planning/RESEARCH_FIRST_SCAFFOLDING_SYSTEM.md` - Scaffolding system
- 20+ memory layer docs (`MEMORY_*.md`)
- 15+ AI scaffolding docs (`AI_*.md`, `SELF_*.md`)

**Library Repo**
- `Library/ARCHITECTURE.md` - Module structure
- `Library/INDEX.md` - Coordination surface (137 lines)
- `Library/docs/source-of-truth/LONG_TERM_DEVELOPMENT_ROADMAP.md` - Long-term plan
- `Library/docs/source-of-truth/MULTI_PHASE_PLAN.md` - Phased execution
- `Library/docs/source-of-truth/IDP_PIPELINE.md` - IDP workflow
- `Library/docs/source-of-truth/ROLLOUT_CHECKLIST.md` - Rollout procedures

**Cross-Repo**
- `docs/8_REPO_RELEASE_STRATEGY_SUMMARY_2026-03-03.md` - 8-repo strategy
- `docs/ECOSYSTEM_UNIFIED_RELEASE_PLAN_2026-03-03.md` - Unified plan (715h)
- `docs/IMPLEMENTATION_GUIDE_8_REPOS_2026-03-03.md` - Implementation guide
- `docs/RELEASE_COORDINATION_CONTRACT_2026-03-03.md` - Coordination contract

### Agent Instructions
- 15 `AGENTS.md` files across repos
- `docs/AGENTS.md` - AAS main agent guide
- `Library/AGENTS.md` - Library agent guide
- etc.

---

## Conclusion

This plan establishes a **systematic, phased approach** to expanding and modernizing AAS documentation infrastructure. By executing Phases E0-E5 over 12 weeks, we will:

1. ✅ Centralize documentation discovery with a cross-repo registry
2. ✅ Automate consistency checks and validation
3. ✅ Bridge fragmentation between 8 repos with integration guides
4. ✅ Establish governance for sustainable documentation maintenance
5. ✅ Fill critical gaps with high-priority new documents

**The result**: A robust, discoverable, and maintainable planning documentation ecosystem that supports the growing AAS platform and its 8-repo coordination needs.

**Recommended Next Action**: Approve this plan and assign Phase E0 owner to begin Week 1 audit and registry creation.

---

## Forethought: Anticipating Challenges

### Likely Friction Points

1. **Registry Maintenance Burden**
   - **Problem**: Manual registry updates after every doc change become tedious
   - **Mitigation Plan**: Automate via git hooks (pre-commit scan for new .md files in docs/)
   - **Fallback**: Weekly batch updates acceptable if automation proves complex

2. **Template Resistance**
   - **Problem**: Developers may resist "bureaucratic" templates for exploratory docs
   - **Mitigation Plan**: Clear tiered enforcement (required vs optional), showcase value with examples
   - **Fallback**: Pilot with 2-3 repos first, adjust based on feedback before ecosystem-wide rollout

3. **Cross-Repo Sync Complexity**
   - **Problem**: 8 repos = 8 potential drift sources for shared planning concepts
   - **Mitigation Plan**: Canonical docs in AAS/docs with repo-specific views/links; git submodules if needed
   - **Fallback**: Accept eventual consistency; quarterly sync reviews

4. **Validation Script Bitrot**
   - **Problem**: Scripts stop working as doc formats evolve
   - **Mitigation Plan**: Treat validation scripts as first-class code with tests and maintenance SLOs
   - **Fallback**: Manual validation checklists as backup if automation breaks

5. **Ownership Ambiguity at Boundaries**
   - **Problem**: Guild/Library integration docs unclear which repo owns
   - **Mitigation Plan**: Explicit ownership declaration in doc frontmatter; tie-breaking rule (older repo owns)
   - **Fallback**: Co-ownership model with required dual-approval for changes

### Optimization Opportunities

1. **Leverage Existing Patterns**
   - Contract validation (`eng/validate-contracts.ps1`) → adapt for doc validation
   - Agent interop protocol versioning → apply to planning doc versioning
   - Component lifecycle index → similar structure for doc lifecycle

2. **Tool Reuse**
   - Capability miner plugin → adapt for doc capability extraction
   - Guardrail checks → extend to doc hygiene checks
   - Discovery engine → index planning docs alongside code

3. **Future Extensions**
   - AI-assisted doc generation from planning templates
   - Automated roadmap sync between master and repo-specific views
   - Planning doc search engine with semantic understanding

---

**Document Status**: Research & Planning Complete  
**Execution Status**: Ready to Begin (awaiting initiation)  
**Next Milestone**: Phase E0 completion (target: 2 weeks, potentially faster)  
**Review Cadence**: After each phase completion + final retrospective
