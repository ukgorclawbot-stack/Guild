# AAS CI Status Dashboard

**Date**: March 9, 2026  
**Purpose**: Unified visibility across all repository CI workflows  
**Update Frequency**: Live (badges update automatically)

---

## Repository Status

| Repository | env-template-check | Main CI | Last Deployment | Links |
|------------|-------------------|---------|-----------------|-------|
| [**Workbench**](https://github.com/Aarogaming/Workbench) | ![env-check](https://github.com/Aarogaming/Workbench/actions/workflows/env-template-check.yml/badge.svg) | ![ci](https://github.com/Aarogaming/Workbench/actions/workflows/ci.yml/badge.svg?branch=main) | main @ eb6463b | [Actions](https://github.com/Aarogaming/Workbench/actions) · [Issues](https://github.com/Aarogaming/Workbench/issues) |
| [**Library**](https://github.com/Aarogaming/Library) | ⏳ [PR #7](https://github.com/Aarogaming/Library/pull/7) | ![ci](https://github.com/Aarogaming/Library/actions/workflows/ci.yml/badge.svg?branch=main) | [feat/omni-v0.12.0](https://github.com/Aarogaming/Library/tree/feat/omnidirectional-discovery-v0.12.0) @ 6a7befe | [Actions](https://github.com/Aarogaming/Library/actions) · [PR #7](https://github.com/Aarogaming/Library/pull/7) |
| [**Maelstrom**](https://github.com/Aarogaming/Maelstrom) | ![env-check](https://github.com/Aarogaming/Maelstrom/actions/workflows/env-template-check.yml/badge.svg) | ![ci](https://github.com/Aarogaming/Maelstrom/actions/workflows/ci.yml/badge.svg?branch=main) | main @ 9a50317 | [Actions](https://github.com/Aarogaming/Maelstrom/actions) · [Issues](https://github.com/Aarogaming/Maelstrom/issues) |
| [**Guild**](https://github.com/Aarogaming/Guild) | ![env-check](https://github.com/Aarogaming/Guild/actions/workflows/env-template-check.yml/badge.svg) | ![ci](https://github.com/Aarogaming/Guild/actions/workflows/ci.yml/badge.svg?branch=main) | main @ 6acb9a35 | [Actions](https://github.com/Aarogaming/Guild/actions) · [Issues](https://github.com/Aarogaming/Guild/issues) |
| **opencode** | 🔒 Local only | N/A | [aas/autopilot](../../_external/opencode) @ b4060ad | [Patch file](../../opencode-env-validation.patch) |

---

## Common Failure Patterns

1. **Contract/schema drift** → run both validators locally:
   - `python scripts/validate_env_contract_schema.py --contract config/env-contract.json --schema config/env-contract.schema.json`
   - `python scripts/validate_env_contract.py --contract config/env-contract.json --env-file .env.example`
2. **Duplicate env keys** → remove duplicates from `.env.example`
3. **Regex mismatch** → adjust placeholder values or contract patterns
4. **Workflow overlap** → concurrency is enabled to auto-cancel stale runs

---

## Related Docs

- `docs/planning/OMNIDIRECTIONAL_DISCOVERY_ROADMAP_2026.md`
- `docs/patterns/ENV_VALIDATION_PATTERN.md`
