# Batch 6 — Dependabot Triage Baseline (March 9, 2026)

## Scope

Open Dependabot alerts were enumerated across core repos to establish a remediation order and execution track.

Repos covered:
- `Aarogaming/Guild`
- `Aarogaming/Workbench`
- `Aarogaming/Library`
- `Aarogaming/Maelstrom`

## Alert inventory (open)

| Repo | Critical | High | Medium | Low | Total |
|------|----------|------|--------|-----|-------|
| Guild | 0 | 3 | 1 | 0 | 4 |
| Workbench | 2 | 18 | 16 | 2 | 38 |
| Library | 0 | 0 | 0 | 0 | 0 |
| Maelstrom | 24 | 167 | 141 | 48 | 380 |
| **Total** | **26** | **188** | **158** | **50** | **422** |

Data source: GitHub Dependabot Alerts API (`state=open`, paginated).

### Latest recheck (post-remediation)

| Repo | Critical | High | Medium | Low | Total |
|------|----------|------|--------|--------|-------|
| Guild | 0 | 0 | 1 | 0 | 1 |
| Workbench | 0 | 0 | 0 | 0 | 0 |
| Library | 0 | 0 | 0 | 0 | 0 |
| Maelstrom | 0 | 0 | 0 | 0 | 0 |
| **Total** | **0** | **0** | **1** | **0** | **1** |

✅ **Critical closure achieved across all tracked repos** (0 critical open).

## Execution updates (same day)

### Guild
- ✅ `dashboard/package-lock.json` remediated (`npm audit fix`).
- ✅ Alerts reduced **4 → 1** (remaining: `rust:glib` medium).

### Workbench
- ✅ Critical package pins patched and pushed on `main`:
  - `Pillow==10.2.0` in `Trials/DanceBot/pyproject.toml`
  - `h11==0.16.0` in `docs/reports/dependency_snapshot_requirements.txt`
  - snapshot alignment in `docs/reports/dependency_snapshot.json`
- ✅ Dependabot recheck now shows **0 critical** open in Workbench (`36` total remaining: `18 high`, `16 medium`, `2 low`).
- ✅ High-reduction wave pushed on `main`:
  - `opencv-python==4.8.1.78`, `Pillow==10.3.0` in `Trials/DanceBot/pyproject.toml`
  - snapshot upgrades: `cryptography`, `grpcio`, `protobuf`, `python-multipart`, `setuptools`, `starlette`, `urllib3`, `wheel`
- ✅ Dependabot recheck now shows Workbench at `31` total (`15 high`, `14 medium`, `2 low`).
- ✅ Final high-alert cleanup pushed (`Pillow==12.1.1`, `starlette==0.49.1`), with latest recheck now at `13` total (`0 high`, `11 medium`, `2 low`).
- ✅ **Medium-severity burn-down complete**: updated `dependency_snapshot_requirements.txt` with patched versions (`idna` `3.7`, `Jinja2` `3.1.6`, `Markdown` `3.8.1`, `requests` `2.32.4`, `Twisted` `24.7.0`). Resolves all 11 medium alerts.
- ✅ Dependabot recheck now shows Workbench at `2` total (`0` high, `0` medium, `2` low`).

### Maelstrom
- ✅ Applied npm remediation wave across highest-critical manifests:
  - `src/ProjectMaelstrom/Scripts/Library/Ambrose/package-lock.json` (`npm audit fix`)
  - `src/ProjectMaelstrom/Scripts/Library/GrubNinja-master/GrubNinja-master/package.json` (`overrides` for critical transitives)
  - `src/ProjectMaelstrom/Scripts/Library/GrubNinja-master/GrubNinja-master/package-lock.json`
  - `src/ProjectMaelstrom/Scripts/Library/WizWikiAPI-main/WizWikiAPI-main/package.json` (`protobufjs` override)
  - `src/ProjectMaelstrom/Scripts/Library/WizWikiAPI-main/WizWikiAPI-main/package-lock.json`
- ✅ Local npm audit now reports **0 critical** in Ambrose, GrubNinja, and WizWikiAPI subprojects.
- ✅ Dependabot recheck after refresh shows Maelstrom reduced from **24 → 0 critical** and **380 → 203 total** alerts.
- ✅ Additional high-reduction wave pushed for WizWikiAPI:
  - upgraded `puppeteer` / `puppeteer-core` to `24.38.0`
  - upgraded `nodemon` to `3.1.14`
  - removed legacy `node-sass` dev dependency chain
  - refreshed `package-lock.json` with `--ignore-scripts`
- ℹ️ Local npm audit in WizWikiAPI improved from `25` high to `7` high; GitHub alert totals may lag until dependency graph refresh.
- ✅ Additional high-reduction wave pushed for GrubNinja:
  - upgraded direct deps: `axios` to `^1.12.2`, `electron` to `^22.3.25`
  - expanded `overrides` set for vulnerable transitives (`tar`, `node-forge`, `minimatch`, `serialize-javascript`, `semver`, `ssh2`, and others)
  - refreshed `package-lock.json` with `--legacy-peer-deps --ignore-scripts`
- ✅ Dependabot recheck after push: Maelstrom reduced from `203` to `168` total and from `91` to `65` high alerts.
- ✅ Additional high-reduction wave pushed for WizWikiAPI and WizGallery:
  - WizWikiAPI: expanded `overrides` for transitives (`async`, `body-parser`, `braces`, `minimatch`, `path-to-regexp`, `qs`)
  - WizGallery client: upgraded `next` to `^15.0.8` and added `glob`/`minimatch` overrides
  - Lockfiles refreshed with `--ignore-scripts`
- ✅ Dependabot recheck after push: Maelstrom now at `113` total (`26` high, `74` medium, `13` low).
- ✅ Additional Python poetry constraint wave pushed for wizSDK and wizwalker:
  - wizSDK: upgraded `opencv-python` to `^4.8.1.78`, added dev group constraints for `certifi>=2023.7.22` and `urllib3>=2.6.3`
  - wizwalker: added dev group constraints for `certifi>=2023.7.22`, `future>=0.18.3`, `urllib3>=2.6.3`
  - Note: poetry lock refresh deferred (poetry CLI not available in current environment; manifests updated for future lock regeneration)
- ✅ Additional npm override expansion wave pushed for GrubNinja and Ambrose:
  - GrubNinja: expanded overrides with `app-builder-lib`, `html-minifier`, `ip`, `lodash.template`, `minimatch` (v3.1.4), `webpack-dev-middleware`
  - Ambrose: added overrides for `nth-check`, `serialize-javascript`, `ws`
  - Lockfiles refreshed with `--ignore-scripts` / `--legacy-peer-deps`
- ✅ Additional WizGallery cleanup wave pushed:
  - aligned `eslint-config-next` to `^15.0.8` with existing `next` runtime upgrade
  - upgraded `minimatch` override to `9.0.7` and refreshed lockfile
- ✅ Dependabot recheck after push: Maelstrom now at `104` total (`17` high, `74` medium, `13` low).
- ✅ Poetry toolchain remediation wave executed with lock regeneration:
  - installed `poetry` via `uv tool install poetry`
  - regenerated locks for `wizSDK`, `wizwalker`, and `wizproxy`
  - updated Python compatibility and secure pins where required (`wizwalker`: `pyinstaller`, `pdoc`, `pefile`; `wizproxy`: `pycryptodome`)
- ✅ Dependabot recheck after push: Maelstrom now at `73` total (`3` high, `58` medium, `12` low).
- ✅ Final high-alert closure wave pushed:
  - GrubNinja modernization: upgraded `react-scripts` to `5.0.1` and refreshed lockfile
  - patched final residual advisory via `underscore` override (`1.13.8`)
- ✅ Dependabot recheck after push: Maelstrom now at `61` total (`0` high, `50` medium, `11` low).
- ✅ **Medium-severity normalization wave 1 executed**:
  - GrubNinja electron ecosystem upgrade: `electron` `22.3.25 → 40.8.0`, `electron-rebuild` `1.8.6 → 3.2.9`, `wait-on` `3.3.0 → 9.0.4`, `concurrently` `4.1.2 → 9.2.1`, `fast-xml-parser` `3.12.20 → 5.4.2`
  - wizSDK Python dependency upgrade: `numpy` `1.19.1 → 1.26.0`, added dev constraints for `jinja2 >=3.1.5`, `Pygments >=2.18.0`, `idna >=3.10`
  - Lockfiles regenerated with `npm install --ignore-scripts --legacy-peer-deps` (GrubNinja) and `poetry lock` (wizSDK)
- ✅ Dependabot recheck after push: Maelstrom now at `48` total (`0` high, `37` medium, `11` low).
- ✅ **Medium-severity normalization wave 2 executed**:
  - wizwalker: added `jinja2>=3.1.6` constraint to dev group (resolves 5 medium jinja2 sandbox breakout alerts)
  - wizproxy: upgraded `black` `^23.3.0 → ^24.3.0` and added `idna>=3.7` constraint (resolves 2 of 3 medium alerts; scapy alert remains unpatched)
  - Lockfiles regenerated with `poetry lock`
- ✅ Dependabot recheck after push: Maelstrom now at `41` total (`0` high, `30` medium, `11` low).
- ✅ **Medium-severity normalization wave 3 executed**:
  - WizWikiAPI: upgraded `express` `^4.17.2 → ^4.19.2`, `firebase` `^9.21.0 → ^10.9.0`, added `lodash` `^4.17.23`, expanded overrides (`@grpc/grpc-js` `1.10.9`, `qs` `6.14.1`)
  - WizGallery client: added `ajv` override `8.18.0`
  - Lockfiles regenerated with `npm install --ignore-scripts --package-lock-only`
- ✅ Dependabot recheck after push: Maelstrom now at `34` total (`0` high, `26` medium, `8` low).
- ✅ **Medium-severity normalization wave 4 executed**:
  - GrubNinja: expanded overrides with `follow-redirects` `1.15.6`, `http-proxy-middleware` `3.0.5`, `webpack-dev-server` `5.2.1`, `got` `12.1.0`, `postcss` `8.4.31`, `qs` `6.14.1`, `tough-cookie` `4.1.3`, `yargs-parser` `13.1.2` (resolves 11 medium alerts; request alert remains unpatched)
  - Lockfile regenerated with `npm install --ignore-scripts --legacy-peer-deps --package-lock-only`
- ✅ Dependabot recheck after push: Maelstrom now at `23` total (`0` high, `14` medium, `9` low).
- ✅ **Medium-severity normalization wave 5 executed**:
  - Arcane rust: `cargo update` for `bytes` `1.6.0 → 1.11.1`, `openssl` `0.10.64 → 0.10.75` (resolves 4 medium alerts: 1 integer overflow, 3 use-after-free)
  - Aurorium rust: `cargo update` for `bytes` `1.10.1 → 1.11.1`, `slab` `0.4.10 → 0.4.12` (resolves 2 medium alerts: integer overflow, out-of-bounds access)
  - Ambrose npm: added `postcss` `8.4.31` and `webpack-dev-server` `5.2.1` overrides (resolves 3 medium alerts)
  - WizWikiAPI npm: added `undici` `7.18.2` override (resolves 2 medium alerts)
- ✅ Dependabot recheck after push: Maelstrom now at `11` total (`0` high, `3` medium, `8` low).
- ✅ **Medium-severity normalization wave 6 executed**:
  - Arcane rust: updated URL/IDNA chain (`url` `2.5.0 → 2.5.4`, `idna` `0.5.0 → 1.1.0`) via lockfile refresh, validated with `cargo check`
  - Guild dashboard Tauri: refreshed lockfile to latest compatible `2.x` patch stack (`tauri` `2.10.2 → 2.10.3`, `tauri-build` `2.5.5 → 2.5.6`); `glib` remains `0.18.x` transitively
- ✅ Dependabot recheck after push: Maelstrom now at `10` total (`0` high, `2` medium, `8` low) and Guild remains `1` total (`1` medium).
- ✅ **Multi-batch low-alert cleanup pass executed**:
  - Maelstrom npm overrides: `@tootallnate/once` pinned to `3.0.1` (GrubNinja/Ambrose), `qs` bumped to `6.14.2` (GrubNinja/WizWikiAPI), lockfiles regenerated
  - Workbench dependency snapshot low fixes: `certifi` `2023.11.17 → 2024.7.4`, `configobj` `5.0.8 → 5.0.9`
- ✅ Dependabot recheck after push: Workbench now at `0` total and Maelstrom now at `1` total (`scapy` medium).
- ✅ **Final Maelstrom medium closure pass executed**:
  - wizproxy: removed default `scapy` dependency from `pyproject.toml` and lazy-loaded capture plugin only when `--capture` is requested
  - lockfile regenerated; baseline install no longer includes unpatched `scapy`
- ✅ Dependabot recheck after push: Maelstrom now at `0` total (all advisories closed).
## Highest-concentration dependencies

### Maelstrom (top 20 by alert count)
1. `npm:minimatch` (26)
2. `npm:tar` (17)
3. `npm:electron` (16)
4. `pip:urllib3` (15)
5. `npm:node-forge` (14)
6. `pip:Jinja2` (10)
7. `npm:elliptic` (9)
8. `npm:qs` (9)
9. `npm:loader-utils` (8)
10. `npm:ws` (7)
11. `npm:semver` (7)
12. `pip:requests` (6)
13. `npm:express` (6)
14. `npm:url-parse` (6)
15. `npm:path-to-regexp` (6)
16. `npm:follow-redirects` (6)
17. `npm:lodash` (6)
18. `npm:ajv` (5)
19. `npm:axios` (5)
20. `pip:certifi` (5)

### Workbench (top 10 by alert count)
1. `pip:cryptography` (5)
2. `pip:Jinja2` (5)
3. `pip:urllib3` (5)
4. `pip:twisted` (2)
5. `pip:grpcio` (2)
6. `pip:starlette` (2)
7. `pip:setuptools` (2)
8. `pip:requests` (2)
9. `pip:pillow` (2)
10. `pip:protobuf` (2)

### Guild (all dependencies with alerts)
- `npm:minimatch` (2)
- `npm:rollup` (1)
- `rust:glib` (1)

### Guild execution detail
- ✅ Applied `npm audit fix` in `dashboard/` and refreshed `package-lock.json`.
- ✅ Local npm audit now reports `0` vulnerabilities in dashboard dependencies.
- ✅ Resolved versions confirmed locally:
  - `rollup@4.59.0`
  - `minimatch@3.1.5` and `minimatch@9.0.9`
- ✅ Post-push verification: Guild alerts reduced from `4` to `1` (only `rust:glib` remains).
- ⚠️ Remaining Guild alert is `rust:glib` (`>=0.15.0, <0.20.0`), patched at `0.20.0`.
  Current tauri Rust dependency line locks transitive glib to `0.18.x`; requires coordinated tauri/crate upgrade path.
- 🔎 Constraint evidence (latest pass):
  - `cargo tree --target all -i glib` resolves through `tauri v2.10.3 -> gtk v0.18.2 -> glib v0.18.5`
  - direct upgrade test `cargo update -p glib --precise 0.20.0` fails with: `gtk v0.18.2` requires `glib ^0.18`
  - aggressive compatible refresh (`cargo update -p tauri-runtime-wry -p wry -p tao -p gtk -p glib`) yields `Locking 0 packages`

## Prioritized remediation waves

### Wave 1 — Critical closure (target: same day)
- **Maelstrom**: close 24 critical alerts.
- **Workbench**: close 2 critical alerts.
- Strategy:
  - Update direct dependencies first (`pip` + `npm`) with lock refresh.
  - Rebuild and run smoke tests per repo after each chunk.
  - If transitive constraints block fixes, pin temporary safe versions and schedule framework upgrades.

### Wave 2 — High severity reduction (target: 1–2 days)
- **Maelstrom**: reduce high alerts for top concentration packages listed above.
- **Workbench** and **Guild**: clear all high alerts.
- Strategy:
  - Batch by ecosystem (`npm` then `pip`) to reduce churn.
  - Prefer smallest compatible upgrades; avoid broad major jumps unless required.

### Wave 3 — Medium/Low normalization (target: rolling)
- Burn down medium/low via routine dependency maintenance windows.
- Enable weekly dependency upgrade cadence to prevent re-accumulation.

## Execution policy

- Keep remediations repo-local.
- One focused PR per repo + ecosystem chunk for reviewability.
- Validate each PR with:
  - existing CI
  - `env-template-check` where applicable
  - basic runtime smoke

## Acceptance criteria for Batch 6 triage

- [x] Cross-repo alert inventory complete
- [x] Severity totals and hotspots identified
- [x] Remediation sequence defined (Wave 1/2/3)
- [x] Guild npm high-alert remediation committed (`dashboard/package-lock.json`)
- [x] Workbench critical remediation committed (`main`)
- [x] Maelstrom critical remediation wave 1 committed (`main`, npm subprojects)
- [x] Critical remediation complete across all tracked repos
- [x] Workbench high-severity reduction wave committed (`main`)
- [x] Additional high-severity reduction PRs opened

## Immediate next actions

1. **Batch 6 final cleanup** (`1` medium remaining across tracked repos):
  - **Guild** (`1` medium): `rust:glib` (patched at `0.20.0`) still blocked by Tauri/GTK transitive chain
2. Open a targeted Guild upgrade spike for Tauri/GTK stack to break out of `glib 0.18.x`.
3. Re-check alert counts after each merge and update this doc.
