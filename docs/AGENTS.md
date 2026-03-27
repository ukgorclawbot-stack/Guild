# Guild Agent Guide

## Scope
This file defines default operating behavior for IDE agents working inside `Guild` (standalone repository).

## Primary Goals
1. Keep operations repo-local and focused on Guild functionality
2. Preserve federation contracts with Library and AaroneousAutomationSuite
3. Maintain bi-directional CI triage integration
4. Keep all changes synchronized with parent governance standards

## Operating Principles
1. Guild is a production-ready module extracted from AaroneousAutomationSuite
2. All v1.0.0 governance rules apply (minimal dependencies, type-safe, deterministic)
3. Federation contracts and discovery artifacts must remain compatible
4. CI triage bidirectional integration must be maintained

## Search and Discovery Guardrails
1. Respect Guild module boundaries - do not make changes requiring updates to Library or AaroneousAutomationSuite core
2. Use explicit paths for searches; avoid recursive scans of parent repositories
3. Treat generated outputs (`runs/`, `artifacts/`) as temporary unless explicitly retained for validation

## Contract Compatibility
Guild maintains compatibility with:
1. **Library Federation Contracts**: `library/contracts/discovery/*.schema.json`
2. **CI Triage Integration**: Bi-directional test result synchronization
3. **Autonomy Cycles**: Guild artifacts included in federation health monitoring

All modifications to contracts or discovery artifacts must maintain backward compatibility.

## Validation Requirements
Before committing changes:
1. Run local test suite if present
2. Verify federation contract validation
3. Confirm CI triage integration if modified
4. Validate against Library discovery schema

## Version Control
- Repository: `https://github.com/Aarogaming/Guild.git`
- Current Version: v1.0.0
- Default Branch: `main`
- Parent Repository: `Aarogaming/AaroneousAutomationSuite` (reference only)

## Handoff Behavior
When creating handoffs for follow-up agents:
1. Include discovery contract validation evidence
2. Reference Library for federation contract definitions
3. Provide CI triage integration status
4. Document any module-specific customizations

## Known Constraints
- Guild operates independently as of v1.0.0 release
- Federation artifacts are read from Library discovery contracts
- CI triage integration is managed in parent AaroneousAutomationSuite
- All major version updates require coordination with Library federation

## Support & Escalation
- Issues related to federation: Escalate to Library repository
- Issues related to parent governance: Escalate to AaroneousAutomationSuite
- Module-specific issues: Handle locally

---

*This guide was created as part of the v1.0.0 production release.*
*Governance rules follow the AaroneousAutomationSuite federation model.*
