# AAS Installable Executable + Patch Channel Roadmap

This document defines the first productionization layer for AAS as an
installable Windows runtime with staged, manifest-driven updates.

## Objective

- Ship a single installable runtime entrypoint (`AAS Hub.exe`) that can:
  - start at Windows logon,
  - supervise background orchestration loops,
  - receive staged updates from a signed release manifest,
  - rollback safely if post-update health checks fail.

## Current preparation implemented

- **Update checker/stager:** `scripts/windows/aas_release_manager.py`
  - `check`: compare current vs manifest version by channel.
  - `stage`: download/copy release archive, verify SHA-256, extract payload,
    and emit apply plan JSON for next-restart replacement.
  - `apply` / `apply-latest`: atomic swap-in with rollback on health-gate failure.
- **Manifest generator:** `scripts/windows/generate_aas_release_manifest.py`
  - produces deterministic JSON manifest for a built artifact.
  - supports public-key signatures (Ed25519 / RSA-SHA256).
- **Trust-root key ring support:** `scripts/windows/aas_release_manager.py`
  - supports `--public-key-ring` with key validity windows and revocation flags.
- **Release bundle verifier:** `scripts/windows/verify_release_bundle.py`
  - validates runtime zip hash/size, installer naming, channel manifest parity, and
    key-ring coverage before publish.
- **Portable runtime packager:** `scripts/windows/build_aas_windows_runtime_zip.py`
  - builds runtime payload zip for release assets.
- **Windows installer builder:** `scripts/windows/build_aas_inno_installer.py`
  - stages runtime zip payload into an Inno Setup installer.
  - can compile `AASHubSetup-<version>-windows-x64.exe` with scheduled-task registration.
  - supports optional Authenticode `SignTool` command injection for signed setup builds.
- **Scheduled update task wrappers:**
  - `scripts/windows/run_aas_self_update.ps1`
  - `scripts/windows/register_aas_update_task.ps1`
  - auto-resolves installed runtime version from `VERSION` / `release_metadata.json`
    / `version.txt` when `-CurrentVersion auto`.
- **Startup orchestration task wrapper:**
  - `scripts/windows/start_aas_orchestrator_runtime.ps1`
  - `scripts/windows/register_aas_orchestrator_startup_task.ps1`
- **Uninstall cleanup task wrapper:**
  - `scripts/windows/uninstall_aas_scheduled_tasks.ps1`
  - removes installer-managed scheduled tasks during uninstall.
- **CI packaging workflow:**
  - `.github/workflows/windows-runtime-package.yml`
  - builds runtime zip + signed manifest + key ring + Inno installer exe.
  - optional GitHub Release publish on `workflow_dispatch` and automatic publish on
    `v*` tag builds.
  - installer smoke job installs/uninstalls exe and validates task registration + cleanup.
  - release publish job now waits for package + smoke success before attaching assets.

## Proposed release channel contract

Manifest schema (v1) fields:

- `schema`: `aas-release-manifest/v1`
- `product`: `AAS Hub`
- `channel`: `stable|beta|canary`
- `version`: semver
- `published_utc`: ISO timestamp
- `bootstrap_min_version`: minimum updater/launcher capability level
- `assets.<asset_id>`:
  - `url`
  - `sha256`
  - `size_bytes`
- `signatures[]`:
  - `algorithm`
  - `key_id`
  - `signature` (base64)

Example `asset_id`: `windows-x64`.

## Suggested rollout flow

1. Build Windows bundle (`AAS Hub.exe` + support payload zip).
2. Generate signed manifest + public key and publish manifest + zip.
3. `AAS Self Update` scheduled task runs `check` periodically.
4. If new version found, run `stage` and write apply plan under
   `artifacts/updates/plans/`.
5. Runtime controller applies staged plan on controlled restart.
6. Run startup health checks; rollback from backup on failure.

## Commands

Generate a release manifest:

```powershell
python scripts/windows/generate_aas_release_manifest.py `
  --version 0.2.0 `
  --channel stable `
  --asset-id windows-x64 `
  --asset-path "dist/AASHub-windows-x64.zip" `
  --asset-url "https://releases.example.com/aas/AASHub-windows-x64.zip" `
  --private-key "secrets/release_private_key.pem" `
  --key-id "aas-release-key-1" `
  --public-key-out "artifacts/releases/release_public_key.pem" `
  --output "artifacts/releases/manifest-0.2.0.json"
```

Build installer executable from runtime zip:

```powershell
python scripts/windows/build_aas_inno_installer.py `
  --version 0.2.0 `
  --runtime-zip "artifacts/releases/AASHubRuntime-0.2.0-windows-x64.zip" `
  --output-installer "artifacts/releases/AASHubSetup-0.2.0-windows-x64.exe" `
  --manifest-url "https://github.com/<owner>/<repo>/releases/latest/download/manifest-stable.json" `
  --public-key-ring "https://github.com/<owner>/<repo>/releases/latest/download/release_public_key_ring.json" `
  --key-id "aas-release-key-1" `
  --require-signature `
  --compile
```

Enable Authenticode signing in CI (optional):

- `AAS_WINDOWS_CODESIGN_PFX_B64`: base64-encoded PFX certificate blob.
- `AAS_WINDOWS_CODESIGN_PASSWORD`: PFX password.
- `AAS_WINDOWS_CODESIGN_TIMESTAMP_URL` (optional): timestamp URL
  (defaults to `http://timestamp.digicert.com`).

Check for updates:

```powershell
python scripts/windows/aas_release_manager.py check `
  --manifest "artifacts/releases/manifest-0.2.0.json" `
  --current-version "0.1.0" `
  --channel stable `
  --asset-id windows-x64 `
  --public-key-ring "artifacts/releases/release_public_key_ring.json" `
  --key-id "aas-release-key-1" `
  --require-signature
```

Stage update payload:

```powershell
python scripts/windows/aas_release_manager.py stage `
  --manifest "artifacts/releases/manifest-0.2.0.json" `
  --asset-id windows-x64 `
  --install-root "C:\Program Files\AAS Hub" `
  --staging-root "artifacts/updates" `
  --public-key-ring "artifacts/releases/release_public_key_ring.json" `
  --key-id "aas-release-key-1" `
  --require-signature
```

Apply latest staged update atomically on restart:

```powershell
python scripts/windows/aas_release_manager.py apply-latest `
  --staging-root "artifacts/updates" `
  --start-command "C:\Program Files\AAS Hub\AAS Hub.exe" `
  --health-url "http://127.0.0.1:8000/health" `
  --health-timeout 90
```

Register startup + update scheduled tasks:

```powershell
powershell -File scripts/windows/register_aas_orchestrator_startup_task.ps1 -RunNow
powershell -File scripts/windows/register_aas_update_task.ps1 `
  -Manifest "https://releases.example.com/aas/manifest-stable.json"
```

## Next implementation steps

1. Add trust-root rotation policy for release public keys (keyring + expiry).
2. Add channel pinning policy (`stable` default) and staged rollout percentages.
3. Expose update state in tray/dashboard (`available`, `staged`, `applied`, `rollback`).
4. Add release artifact notarization/signature verification at installer boundary.
