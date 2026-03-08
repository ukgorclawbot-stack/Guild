# Macro Roadmap (Kernel/Plugin + Universal Network + Hive/Swarm/Mesh)

This roadmap describes the end-state architecture and the phased path to get there.
It is intentionally macro-level.

## Current Snapshot (as of 2026-02-06)

Operational constraint:
- Repo has extremely large worktree noise (tens of thousands of status entries).
- Priority is Phase 0 hygiene to restore velocity and prevent tool overload.

Phase 0 progress:
- `.gitignore` updated to ignore-by-default for `artifacts/**` with a small allowlist.
- `.vscode/**` is ignored and untracked.
- Large generated `docs/strategies/synth_*/` outputs are ignored.
- Remaining work is mainly committing the hygiene changes and resolving any
  unrelated outstanding staged deletions/renames in a controlled way.

## Phases

### Phase 0 - Repo Hygiene and Worktree Stability

Objective:
- Make diffs auditable and reduce tool overload.
- Define and enforce "source-of-truth" vs "generated" directories.

Deliverables:
- `.gitignore` aligns to P0.1 and P0.2.
- Generated directories are untracked from git index.
- Artifacts are ignored by default, with allowlist exceptions.

Acceptance:
- `git status` becomes manageable (human readable; no truncation loops).

Implementation note:
- Prefer count summaries and path-scoped checks (example):
  - `git status --porcelain=v1 -- docs/planning`
  - `git diff --cached --name-only -- artifacts`

### Phase 1 - Kernel/Plugin Execution Boundaries

Objective:
- Make kernel/plugin dependency direction irreversible.

Deliverables:
- Runtime-only execution policy supported and used for enforcement.
- Static boundary firewall in CI.

Acceptance:
- Kernel never imports plugins.
- Plugins never import other plugins.

### Phase 2 - Universal Comm Network (Contracts + Normalization + Validation)

Objective:
- One envelope language across all transports.

Deliverables:
- Envelope schemas in `contracts/schema/`.
- Normalization at all ingress points.
- Strict validation mode (inbound/outbound) + CI coverage.

Acceptance:
- Hops preserve identity: `message_id`, `trace_id`, `kind`, `topic`, `emitted_utc`.

### Phase 3 - Hive Reliability Runtime

Objective:
- Hives behave as fault domains with coherent redundancy.

Deliverables:
- Durable outbox + NATS fast path.
- Delivery-aware replay for `require_ack` (acked cursor).
- Acked outbox pruning + receiver dedupe persistence.

**Implementation Note**:
- Core infrastructure components completed as part of this phase
- **Autonomous Reliability System** (AR-3.5 through AR-3.7) implements detection, remediation, and orchestration capabilities on top of this foundation
- See [ROADMAP_RELIABILITY_TRACK_2026-03-06.md](../../ROADMAP_RELIABILITY_TRACK_2026-03-06.md) and [PHASE_CROSSWALK_2026-03-06.md](../../PHASE_CROSSWALK_2026-03-06.md) for detailed AR implementation

Acceptance:
- Restart scenarios are safe and test-covered.
- **AR Success Criteria Met**: MTTD -60%, MTTR -70%, 98%+ automation success

### Phase 3.5 - Memory Substrate (Contextual + Shared)

Objective:
- Introduce a contextual/shared memory layer with versioned contracts.

Deliverables:
- Memory payload schemas + examples.
- Tier 1 (hive) durable memory provider.

Acceptance:
- Memory writes can be made durable (outbox-backed).
- Router can locate a memory provider (local -> swarm -> mesh).

### Phase 4 - Mesh (Discovery Overlay)

Objective:
- Make "who can do what" a first-class service.

Deliverables:
- Capability advertisement contract.
- Mesh directory that aggregates advertisements.
- Router uses mesh hints (best-effort).

Acceptance:
- System correctness does not depend on mesh availability.

### Phase 5 - Swarm (Membership + Failover)

Objective:
- Make redundancy decisions explicit and deterministic.

Deliverables:
- Membership heartbeats + liveness TTL.
- Primary/secondary selection rules.
- Router integrates failover policy.

Acceptance:
- Failover behavior is deterministic and observable.

### Phase 6 - Submodules Become True Hives

Objective:
- Treat submodules as nodes/hives integrated via contracts, not imports.

Deliverables:
- Connectors/adapters speak universal envelope over transports.
- Submodule runtime interaction does not require source import.

Acceptance:
- Kernel can run without submodule internals present.

## Work Style

To prevent tool overload:
- Use small batches.
- Always scope status/diff commands to a path.
- Prefer count summaries to full listings.
