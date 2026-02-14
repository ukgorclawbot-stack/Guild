# Handoff: Guild Submodule Promotion (2026-02-13)

## Objective

Promote `guild/` from an in-repo directory to a standalone repository and first-class submodule while preserving AAS hub/module communication contracts, plugin allowance, and cross-repo agent interoperability.

## Scope Covered

- Parent repo: `AaroneousAutomationSuite`
- New standalone repo: `https://github.com/Aarogaming/Guild.git`
- Submodule path: `guild`
- Contract/docs alignment for IDE agent interoperability and hub I/O wiring

## Key Commits

### Parent Repo (`AaroneousAutomationSuite`)

- `a37593cb4ec139d5015e254a9c758b03c5af272d`
  - `refactor(guild): promote guild to standalone submodule and wire module comms`
- `370213796f1d524c2c95d3128ccdfb272e202d15`
  - `ci(docs): enforce handoff snapshot table sync` (follow-up guardrail in same migration window)

### Guild Repo (`Aarogaming/Guild`)

- `f9e2af8`
  - `chore: bootstrap Guild standalone repo from AAS module`
- `3f91cfd`
  - `docs: add repo-local onboarding, architecture, and interop baseline`
- `714e006`
  - `docs(protocol): stamp HUB I/O network contract version`
- `3733e18`
  - `docs(protocol): stamp agent interop contract version`

## What Was Implemented

1. Promoted `guild/` to a git submodule in the parent repo.
2. Set submodule remote to canonical GitHub URL:
   - `https://github.com/Aarogaming/Guild.git`
3. Kept Guild module contract artifacts in the standalone repo:
   - `guild/aas-module.json`
   - `guild/aas-hive.json`
   - `guild/aas-plugin.json`
4. Preserved and clarified interop documentation in Guild:
   - `guild/protocols/HUB_IO_NETWORK.md`
   - `guild/protocols/AGENT_INTEROP_V1.md`
5. Added migration guardrails in parent repo:
   - `scripts/check_submodule_integrity.sh` for URL/gitlink/SHA integrity checks
   - CI integration in `.github/workflows/ci.yml`

## Current Snapshot (as of 2026-02-13)

- Parent branch: `tools/opencode-autopilot`
- Guild gitlink in parent HEAD points to:
  - `3733e180f83b32878e29bb7990d13cb6b7a9a370`
- `.gitmodules` contains:
  - `[submodule "guild"]`
  - `path = guild`
  - `url = https://github.com/Aarogaming/Guild.git`

## Validation Performed

Run in `AaroneousAutomationSuite`:

1. `git ls-tree HEAD guild`
   - verified mode `160000` and SHA matches expected Guild commit.
2. `git submodule status --cached`
   - verified `guild` entry resolves to `3733e18...`.
3. `bash scripts/check_submodule_integrity.sh`
   - validates `.gitmodules`, gitlink mode, SHA consistency, and URL format.

## Rollback / Rehydration Path

Use:

- `scripts/workspace/rollback_guild_submodule.sh` (dry-run by default)

Apply rollback:

- `bash scripts/workspace/rollback_guild_submodule.sh --apply`

Behavior in `--apply` mode:

1. Exports current `guild/` submodule content (excluding `.git`) to backup.
2. Removes the `guild` gitlink from index and submodule section from `.gitmodules`.
3. Rehydrates `guild/` as a normal tracked directory.
4. Stages rollback changes for commit.

## Operational Notes

1. Treat `Guild` as repo-local source of truth for Guild internals and protocols.
2. Update parent pointer intentionally:
   - commit in `Guild`, then update submodule SHA in parent.
3. Keep protocol docs versioned in `Guild/protocols/` and reference them from parent coordination docs.
4. Use targeted workspace/focused-repo workflows to reduce `rg.exe` indexing pressure in large multi-repo sessions.

## Suggested Next Actions

1. Add a scheduled CI run of `scripts/check_submodule_integrity.sh` (or keep on every PR/push).
2. Add protocol version stamp/checksum handshake between hub and Guild (`HUB_IO_NETWORK.md` + runtime check).
3. Expand per-repo AGENT interoperability docs with a shared schema registry for Codex/Kiro/VS Code/OpenCode agents.

## Addendum (2026-02-13, protocol lock + scheduled guardrails)

Implemented:

1. Scheduled integrity guardrails:
   - `.github/workflows/snapshot-drift-check.yml`
   - now runs on daily cron (`17 6 * * *`) in addition to push/PR/manual.
2. Guild Hub I/O protocol stamp:
   - `guild/protocols/HUB_IO_NETWORK.md`
   - added `Protocol Version: 1.0.0`.
3. Hub-to-Guild protocol lock check:
   - `scripts/check_guild_protocol_lock.sh`
   - `contracts/locks/guild_hub_io_network.lock`
   - validates both protocol version and SHA-256 checksum.
4. CI enforcement:
   - `snapshot-drift-check` now runs `bash scripts/check_guild_protocol_lock.sh`.

Lock maintenance command:

- `bash scripts/check_guild_protocol_lock.sh --update-lock`

## Addendum (2026-02-13, operational runbook)

Implemented:

1. Added operator runbook:
   - `docs/GUILD_GUARDRAILS_RUNBOOK.md`
2. Added snapshot table refresh helper:
   - `scripts/refresh_subrepo_snapshot_tables.sh`
3. Updated snapshot references in this handoff to current Guild submodule SHA:
   - `3733e180f83b32878e29bb7990d13cb6b7a9a370`
4. Added ARIP contract linkage guardrail:
   - `scripts/check_agent_repo_interop_contract.sh`
   - wired in `.github/workflows/snapshot-drift-check.yml`
5. Updated snapshot workflow bootstrap for protocol checks:
   - `.github/workflows/snapshot-drift-check.yml`
   - initializes `guild` via `git submodule update --init --depth 1 guild`
6. Added one-command local guardrail runner:
   - `scripts/check_guild_guardrails.sh`
7. Expanded Guild protocol lock coverage:
   - `scripts/check_guild_protocol_lock.sh` now validates `hub_io` and `agent_interop`
   - added `contracts/locks/guild_agent_interop_v1.lock`
   - updated `guild/protocols/AGENT_INTEROP_V1.md` to `Protocol Version: 1.0.0`
8. Added machine-readable guardrail status publishing:
   - `scripts/publish_guild_guardrails_status.sh`
   - outputs `artifacts/interop/guild_guardrails_status.json`
9. CI now uploads guardrail status as artifact:
   - `.github/workflows/snapshot-drift-check.yml`
   - artifact name: `guild-guardrails-status`
10. Added guardrail status contract enforcement:
   - `contracts/schema/guild-guardrails-status.v1.schema.json`
   - `contracts/examples/guild-guardrails-status.v1.example.json`
   - `scripts/check_guild_guardrails_status_contract.sh`
11. Reduced CI duplicate guardrail execution:
   - `.github/workflows/snapshot-drift-check.yml` now runs unified:
   - `bash scripts/check_guild_guardrails.sh --emit-json artifacts/interop/guild_guardrails_status.json`
