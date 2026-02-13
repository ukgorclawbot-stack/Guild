# AAS Control Plane Alignment

Date: 2026-02-13
Status: Active baseline

## Purpose
This document makes the default operating model explicit:

- AAS is the control plane and integration hub for the Dev Library.
- Sub-repos own feature-plane implementation and heavy domain logic.
- Cross-repo collaboration must be protocol-driven, bounded, and backwards-compatible.

Use this with:

- `docs/AAS_WSL_STABILIZATION_RUNBOOK.md`
- `docs/ARCHITECTURE_CHARTER.md`

## Repo Identity And Scope
The repo name `AaroneousAutomationSuite` implies orchestration, not monolithic feature ownership.

AAS should own:

- Runtime orchestration and lifecycle (`scripts/aas_orchestrator.py`, `hub.py`)
- Capability routing and policy (`core/capability_router.py`, `core/plugin_runtime.py`)
- Contract definitions and schema validation (`contracts/`)
- Cross-repo coordination workflows and handoff artifacts (`.aas/alignment/`, `docs/`)
- Shared operational safeguards (resource profiles, scoped search, health checks)

AAS should not become the default home for:

- Large repo-specific business logic
- Repo-specific generated assets or bulky data
- Tooling that only one sub-repo uses and does not need global orchestration

## Ownership Matrix (Default)
1. AAS root: Control plane, contracts, orchestration, policy, integration APIs.
2. `Maelstrom`: Game automation implementation and repo-alignment helpers specific to that domain.
3. `AndroidApp`: Android client/runtime concerns and device-facing implementation.
4. `Library`: Shared model/provider catalog and reusable capability inventory.
5. `Merlin`, `MyFortress`, `Workbench`: Their own product/runtime code, with AAS-integrated contracts only.

If a feature only serves one repo and does not require global policy, keep it in that repo.
If a feature defines platform-wide control behavior, keep it in AAS.

## Delegation Rules
Create or move to a sub-repo when at least one is true:

- The feature has repo-local release cadence and frequent churn.
- The feature introduces heavy indexing/search footprint not needed globally.
- The feature requires runtime/dependency isolation from AAS hub concerns.

Keep in AAS when at least one is true:

- It is a control-plane capability used by multiple repos.
- It defines versioned contracts or compatibility policy.
- It governs security, health, orchestration, or routing behavior globally.

## Inter-Repo Agent Protocol (IDE + CLI Agents)
Every agent operation should follow this sequence:

1. Declare target scope before work:
- `repo`: exact repo path
- `roots`: explicit allowed roots (no parent traversal)
- `task_id`: stable ID

2. Use contract-first changes for cross-repo impact:
- Update/add contract schema first under `contracts/` (or per-repo contract namespace).
- Keep old contract versions active until all known consumers migrate.

3. Record handoff metadata in-repo:
- Primary handoff: `.aas/alignment/HANDOFF_*.md`
- Checklist template: `.aas/alignment/CROSS_REPO_CHANGE_CHECKLIST.md`
- Include exact command, timestamp, logs, and known-good checks.

4. Verify compatibility before merge:
- Producer tests pass.
- Consumer compatibility checks pass.
- No breaking rename/removal without version bump.

### Suggested Operation Envelope (for docs/logs)
Use this structure in PR notes, handoffs, or automation logs:

```json
{
  "operation_id": "op-20260213-001",
  "task_id": "AAS-XXXX",
  "repo": "AaroneousAutomationSuite",
  "roots": [
    "C:\\Dev library\\AaroneousAutomationSuite",
    "C:\\Dev library\\AaroneousAutomationSuite\\Maelstrom"
  ],
  "contract_refs": ["aas-comm-envelope.v1"],
  "compatibility_mode": "backward_compatible",
  "artifacts": ["logs/..."],
  "status": "completed"
}
```

## Low-CPU Search And Indexing Policy
Goal: eliminate broad `rg.exe` bursts while preserving useful discovery.

Required defaults:

- Keep search/index roots explicit and small.
- Prefer indexed/scoped search over root-wide recursive scans.
- Keep `.ignore`, `.rgignore`, and IDE search/watch excludes aligned.

Approved patterns:

```bash
# Scoped search in one area
rg -n "CapabilityRouter" core scripts docs

# Scoped file listing
rg --files core plugins scripts docs

# Bounded recency-aware navigation
find . -maxdepth 3 -type f -name "*.md"
```

Disallowed patterns (except emergency diagnostics):

- `rg` from broad parent paths like `/mnt/c`.
- Unbounded recursive scans across all submodules.
- High-concurrency multi-root scans without explicit depth and excludes.

## Synchronization Model
1. Sub-repo commits first for repo-local changes.
2. AAS commit second, updating orchestration/docs/contract references and submodule pointers.
3. Push sub-repo first, then push AAS.
4. Handoff doc updated last with exact commit SHAs and verification commands.

## Immediate Gaps To Close
1. Consolidate canonical docs to reduce fragmentation:
- This file
- `docs/AAS_WSL_STABILIZATION_RUNBOOK.md`
- `docs/ARCHITECTURE_CHARTER.md`

2. Define one compatibility gate command per repo and document it in each repo root.

3. Require `.aas/alignment/CROSS_REPO_CHANGE_CHECKLIST.md` (copied per task) for integration PRs.

## Future-Proofing Standards
- Version contracts, do not silently mutate semantics.
- Keep deprecation windows explicit with dates and migration paths.
- Prefer additive fields and optional capabilities over renames/removals.
- Keep orchestration policy deterministic and observable through logs.

## Compatibility Gate Matrix (v0)
Minimum gate means the command that must pass before synchronized cross-repo merge.

| Repo | Minimum Gate Command | Owner | Review Cadence | Status |
|---|---|---|---|---|
| `AaroneousAutomationSuite` | `python scripts/aas_cli.py health` | AAS platform maintainers | Per release + quarterly audit | Defined |
| `AaroneousAutomationSuite` (WSL stabilization path) | `powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\Dev library\AaroneousAutomationSuite\scripts\run_headless_safe.ps1" -ExecuteBootstrap` | AAS platform maintainers | Per release + quarterly audit | Defined |
| `Maelstrom` | `bash scripts/run_repo_alignment_bottom_up.sh --repos-file docs/repo-alignment/repos.example.txt --dry-run` | Maelstrom maintainers | Per release + quarterly audit | Defined |
| `AndroidApp` | `./scripts/ci.sh qa` | AndroidApp maintainers | Per release + quarterly audit | Defined (`AndroidApp/docs/README.md`, Android CI) |
| `Library` | `python scripts/check_secret_hygiene.py --all && python scripts/validate_index_paths.py --index INDEX.md && python scripts/validate_resource_catalog.py && python scripts/validate_agent_interop_contract.py && python -m compileall -q plugins scripts` | Library maintainers | Per release + quarterly audit | Defined (Library CI) |
| `Merlin` | `python scripts/check_secret_hygiene.py --all && python -m mypy && python -m pytest` | Merlin maintainers | Per release + quarterly audit | Defined baseline (`Merlin/docs/AGENT_TRANSITION.md`) |
| `MyFortress` | `make check` | MyFortress maintainers | Per release + quarterly audit | Defined (`MyFortress/Makefile`) |
| `Workbench` | `python scripts/check_secret_hygiene.py --all && python -m compileall -q Assets plugins Tools` | Workbench maintainers | Per release + quarterly audit | Defined (Workbench CI) |

## Gate Governance
Update a matrix row immediately when any of the following happens:

1. Gate command renamed, moved, or removed.
2. CI workflow changes the enforced quality gate sequence.
3. Repo ownership changes (team handoff or maintainer reassignment).
4. Release cadence or risk profile requires tighter/looser review cadence.

Governance rules:

- Owner listed in the matrix is accountable for keeping the command runnable.
- Cross-repo PRs must reference the exact gate command(s) executed.
- If a gate is temporarily waived, add a dated note in the PR and restore within one release cycle.
- Quarterly audit should verify command validity against repo CI and docs.

## Sub-Repo Entry Map (Snapshot: 2026-02-13)
Use these local entry points for governance/index discovery in each sub-repo:

| Repo | Local Governance/Index Entry | Pinned Submodule SHA |
|---|---|---|
| `AndroidApp` | `README.md`, `docs/README.md`, `docs/README_INDEX_POINTER.md`, `docs/GATE_GOVERNANCE_POINTER.md` | `1c71029f9374524b030580657ad82222aa18e0a9` |
| `Library` | `README.md`, `INDEX.md`, `docs/README.md`, `docs/GATE_GOVERNANCE_POINTER.md` | `92b8faaec5c82cc6cfc538ff89688c04e3885d95` |
| `Maelstrom` | `docs/repo-alignment/README.md` | `b48008fca939792bf9591d063c972f0996f35cf0` |
| `Merlin` | `README.md`, `docs/protocols/README.md`, `docs/GATE_GOVERNANCE_POINTER.md` | `50547c33d841d66cc048269df7a490db0eeae480` |
| `MyFortress` | `README.md`, `docs/README.md`, `docs/GATE_GOVERNANCE_POINTER.md` | `a9c0d93706d2b1b478b7b9b3a9d518414d4b004e` |
| `Workbench` | `README.md`, `docs/README.md`, `docs/GATE_GOVERNANCE_POINTER.md` | `9f360a4ed49a3d6ed1878acc74e3cd989188f4ad` |

Refresh command:

```bash
./scripts/print_subrepo_snapshot.sh
git ls-tree HEAD AndroidApp Library Maelstrom Merlin MyFortress Workbench
```
