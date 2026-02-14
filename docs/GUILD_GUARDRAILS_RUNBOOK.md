# Guild Guardrails Runbook

## Purpose
- Keep Guild submodule, protocol contracts, and cross-repo snapshot docs synchronized.
- Provide deterministic recovery commands when drift is detected.
- Preserve low-load operations in large multi-repo sessions.

## Canonical Guardrail Checks

Run from repo root (`AaroneousAutomationSuite`):

One-command:

```bash
bash scripts/check_guild_guardrails.sh
```

Machine-readable status publish:

```bash
bash scripts/publish_guild_guardrails_status.sh
```

Output artifact:
- `artifacts/interop/guild_guardrails_status.json`
- Includes lock snapshots for both `protocol_locks` (Guild) and `guildtray_protocol_locks` (GuildTray)

Expanded form:

```bash
bash scripts/check_submodule_integrity.sh
bash scripts/check_guild_protocol_lock.sh
bash scripts/check_guildtray_protocol_lock.sh
bash scripts/check_agent_repo_interop_contract.sh
bash scripts/check_guild_guardrails_status_contract.sh
bash scripts/check_subrepo_snapshot_sync.sh
```

Expected:
- all checks pass with exit code `0`
- no table drift or protocol lock mismatch

## CI Coverage

- `.github/workflows/ci.yml`
  - runs `scripts/check_submodule_integrity.sh`
- `.github/workflows/snapshot-drift-check.yml`
  - runs daily (`17 6 * * *`) and on push/PR/manual
  - initializes `guild` submodule before protocol-lock checks
  - runs unified guardrail validation:
    - `bash scripts/check_guild_guardrails.sh --emit-json artifacts/interop/guild_guardrails_status.json`
  - validates published status contract:
    - `bash scripts/check_guild_guardrails_status_contract.sh --require-artifact`
  - publishes and uploads artifact:
    - `artifacts/interop/guild_guardrails_status.json`
    - artifact name: `guild-guardrails-status`

## Drift Recovery Commands

### Snapshot Table Drift

Auto-fix both docs and re-validate:

```bash
bash scripts/check_subrepo_snapshot_sync.sh --fix
```

Optional helper alias:

```bash
bash scripts/refresh_subrepo_snapshot_tables.sh
```

Or run all guardrails with auto-fix:

```bash
bash scripts/check_guild_guardrails.sh --fix-snapshots
```

Publish JSON with optional auto-fix:

```bash
bash scripts/publish_guild_guardrails_status.sh --fix-snapshots
```

### Guild Protocol Lock Drift

After approved updates to Guild protocol docs (`guild/protocols/HUB_IO_NETWORK.md`, `guild/protocols/AGENT_INTEROP_V1.md`):

```bash
bash scripts/check_guild_protocol_lock.sh --update-lock
bash scripts/check_guild_protocol_lock.sh
```

Optional targeted lock update:

```bash
bash scripts/check_guild_protocol_lock.sh --update-lock --protocol hub_io
bash scripts/check_guild_protocol_lock.sh --update-lock --protocol agent_interop
```

### GuildTray Protocol Lock Drift

After approved updates to GuildTray protocol docs (`GuildTray/protocols/HUB_IO_NETWORK.md`, `GuildTray/protocols/AGENT_INTEROP_V1.md`):

```bash
bash scripts/check_guildtray_protocol_lock.sh --update-lock
bash scripts/check_guildtray_protocol_lock.sh
```

Optional targeted lock update:

```bash
bash scripts/check_guildtray_protocol_lock.sh --update-lock --protocol hub_io
bash scripts/check_guildtray_protocol_lock.sh --update-lock --protocol agent_interop
```

## Guild Update Procedure (Normal Path)

1. Update Guild repo content:
```bash
git -C guild add -A
git -C guild commit -m "<message>"
git -C guild push origin main
```
2. Advance parent submodule pointer:
```bash
git add guild
```
3. Re-run guardrails:
```bash
bash scripts/check_submodule_integrity.sh
bash scripts/check_guild_protocol_lock.sh
bash scripts/check_guildtray_protocol_lock.sh
bash scripts/check_agent_repo_interop_contract.sh
bash scripts/check_subrepo_snapshot_sync.sh
```
4. Commit and push parent changes:
```bash
git add .github/workflows/snapshot-drift-check.yml contracts/locks/guild_hub_io_network.lock scripts/check_guild_protocol_lock.sh scripts/check_subrepo_snapshot_sync.sh
git commit -m "<message>"
git push origin tools/opencode-autopilot
```

If `guild/protocols/AGENT_INTEROP_V1.md` changes, also stage:

```bash
git add contracts/locks/guild_agent_interop_v1.lock
```

## Rollback Procedure

Dry-run preview:

```bash
bash scripts/workspace/rollback_guild_submodule.sh
```

Apply rollback:

```bash
bash scripts/workspace/rollback_guild_submodule.sh --apply
```

## CPU Hygiene Notes

- Prefer scoped commands and explicit paths over broad workspace scans.
- Use repo-local and indexed search wrappers for large scans.
- Avoid parallel recursive scans across all repos by default.
