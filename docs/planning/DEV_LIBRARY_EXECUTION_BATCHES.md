# Dev Library Execution Batches

Snapshot date: 2026-02-13
Scope: `AaroneousAutomationSuite`, `alexa-skills-kit-sdk-for-java`, `chatterbox`

## Execution Log

- 2026-02-12: Batch 7 foundation shipped (`11441fc3`) via `scripts/workspace/dev_library_tick.sh`.
- 2026-02-12: Batch 0.1 started (line-ending policy + scoped audit command).
- 2026-02-12: Batch 1 guardrail started (markdown link checker + tick integration).
- 2026-02-12: Batch 8 cycle command started (`scripts/workspace/run_batch_cycle.sh`).
- 2026-02-12: Push visibility added (`scripts/workspace/push_status.sh` + tick flag).
- 2026-02-12: Push orchestration command added (`scripts/workspace/push_all.sh`).
- 2026-02-12: Batch 1 roadmap pathing fix applied in `docs/ROADMAP.md`.
- 2026-02-12: Tick recommendation now auto-prioritizes Batch 0 when CRLF/mixed files remain.
- 2026-02-12: Batch 0 scoped normalization completed for `tests/` (92 LF conversions).
- 2026-02-12: Tick line-ending signal now ignores windows-only file types for Batch 0 recommendation.
- 2026-02-12: Tick fallback now reports `None` when all current gates are green.
- 2026-02-12: Push scripts improved with fallback comparison base + auth preflight dry-run.
- 2026-02-12: Batch 0 scoped line-ending audit now clean (no mixed files in scoped paths).
- 2026-02-12: Line-ending audit corrected to distinguish pure CRLF from true mixed files.
- 2026-02-12: Added `scripts/workspace/auth_preflight.sh` and cycle auth preflight reporting.
- 2026-02-13: Push scripts updated to source GitHub token from `.env` files and use authenticated URL rewrite for push commands.
- 2026-02-13: `scripts/workspace/push_all.sh` verified successful for `AaroneousAutomationSuite` with `.env` token auth.
- 2026-02-13: Line-ending audit now reports policy-allowed CRLF separately for Windows-native file types.
- 2026-02-13: Created writable forks for `chatterbox` and `alexa-skills-kit-sdk-for-java` under `Aarogaming`.
- 2026-02-13: Added push-remote routing support in push scripts (`branch.pushRemote`/`remote.pushDefault`).
- 2026-02-13: Cross-repo push cadence now green (`ahead: 0`, `behind: 0` against configured push remotes).
- 2026-02-13: Opened upstream PRs: `resemble-ai/chatterbox#459` and `alexa/alexa-skills-kit-sdk-for-java#341`.
- 2026-02-13: Added `scripts/workspace/alexa_java21_validate.sh` and verified full Java 21 package+test pass (`03:31`, log saved under `artifacts/workspace/`).
- 2026-02-13: Added `scripts/workspace/pr_status.sh` and optional `--pr-status` integration in `scripts/workspace/run_batch_cycle.sh`.
- 2026-02-13: Fresh cycle snapshot reports `suggested_next_batch: None (all current gates green; push pending)`.
- 2026-02-13: Added next-agent transition brief at `docs/planning/NEXT_AGENT_HANDOFF.md`.

## Current Verified State

- `AaroneousAutomationSuite`
  - Branch: `tools/opencode-autopilot`
  - Architecture boundary gate passes:
    - `python3 scripts/check_architecture_boundaries.py --fail-on-new`
  - Strict comm validation slice passes:
    - `python3 -m pytest -q tests/test_envelope_contracts_validate.py tests/test_comm_inbound_validation.py tests/test_comm_outbound_validation.py tests/test_comm_strict_smoke_edges.py`
  - Batch cycle with `--attempt-push` is operational and authenticated via `.env` token source.
  - Push status: clean (`ahead: 0`, `behind: 0`) on `origin/tools/opencode-autopilot`.

- `chatterbox`
  - Branch: `master`
  - Packaging modernization slice rebased and pushed to `fork/master` (`a29d61f`).
  - Upstream and push routing are aligned to `fork/master`; `origin` is retained as upstream-source remote.
  - Upstream PR is open: `resemble-ai/chatterbox#459` from `Aarogaming:master`.
  - Current PR check signal: only `Cleanup artifacts` failing; build/test checks are not failing.

- `alexa-skills-kit-sdk-for-java`
  - Branch: `appmod/java-upgrade-20260123071312`
  - Java 21 migration slice pushed to `fork/appmod/java-upgrade-20260123071312` (`f733096` head).
  - Push routing is configured to `fork`; tracking now resolves cleanly in push status.
  - Upstream PR is open: `alexa/alexa-skills-kit-sdk-for-java#341`.
  - Current PR check signal: only `Cleanup artifacts` failing; code checks are green/neutral.
  - Full Java 21 validation now passes on this host using `scripts/workspace/alexa_java21_validate.sh`:
    - `mvn -B -DskipTests package`
    - full `mvn -B test` with required Java 21 opens flags for legacy PowerMock/CGLIB tests.

## Batch Queue

### Batch 0 - AAS Worktree Stabilization (First)
Goal: remove non-semantic churn so subsequent commits are auditable.

Actions:
1. Add `.gitattributes` with explicit LF policy for code and docs.
2. Audit CRLF hotspots with `scripts/workspace/line_ending_audit.sh`.
3. Normalize only selected paths first (`docs/planning`, `core/comm`, `scripts/workspace`) to avoid large blast radius.
4. Keep path-scoped status checks to avoid tool overload.

Validation:
- `git status --short -uno -- docs/planning core/comm scripts/workspace`
- `scripts/workspace/line_ending_audit.sh . docs/planning core/comm scripts/workspace tests`
- `python3 scripts/check_architecture_boundaries.py --fail-on-new`
- strict comm pytest slice above

Commit:
- `chore(repo): stabilize line endings for planning/comm/workspace slices`

### Batch 1 - AAS Roadmap/Pathing Consistency
Goal: close documentation path gaps and outdated references.

Actions:
1. Fix broken relative link in `docs/ROADMAP.md`:
   - `docs/DEVLIBRARY_EVALUATION_SPEC.md` -> `DEVLIBRARY_EVALUATION_SPEC.md`
2. Remove stale `MASTER_ROADMAP.md` "this file" references inside `docs/ROADMAP.md`.
3. Keep `docs/planning/IMPLEMENTATION_STATUS.md` aligned with shipped providers.

Validation:
- `python3 scripts/workspace/check_markdown_links.py --repo-root . --roots docs/ROADMAP.md docs/README.md docs/planning/README.md --fail-on-missing`
- `python3 -m pytest -q tests/test_envelope_contracts_validate.py`

Commit:
- `docs(roadmap): fix local links and source references`

### Batch 2 - AAS Planned vs Implemented Comm Network
Goal: move planned scaffold/research conventions into runnable providers.

Actions:
1. Implement provider stubs for research/scaffold topics in one location (plugin or control-plane service).
2. Wire topic handling through existing normalized envelope path.
3. Add contract-backed tests for topic routing and schema conformance.

Validation:
- targeted pytest for new provider + envelope tests
- existing strict comm test slice

Commit:
- `feat(comm): add runtime providers for research/scaffold topic flow`

### Batch 3 - AAS Legacy Compatibility Exit Plan
Goal: reduce permanent legacy shims to explicit deprecation windows.

Actions:
1. Inventory all `legacy_*` compatibility paths in `core/` and `plugins/`.
2. Mark each as keep, migrate, or remove with target release.
3. Add metric output in health endpoint: legacy path usage counters.

Validation:
- unit tests for compatibility counters
- smoke test existing legacy routes still function during window

Commit:
- `refactor(compat): instrument and phase down legacy compatibility paths`

### Batch 4 - Chatterbox Packaging Standardization
Goal: make release metadata and docs standards-compliant.

Actions:
1. Confirm `a29d61f` packaging changes against upstream branch head.
2. Track upstream CI + review state on `resemble-ai/chatterbox#459`.
3. Resolve upstream feedback on packaging metadata/workflow checks.

Validation:
- `python -m build --sdist --wheel`
- workflow dry run syntax check

Commit:
- `build(pyproject): restore readme metadata and modernize license field`

### Batch 5 - Chatterbox Performance/Quality Sweep
Goal: turn known TODO/FIXME hotspots into tracked work packets.

Actions:
1. Create focused issues/work packets from high-impact TODO/FIXME in TTS generation path.
2. Start with tokenizer and generation loops that impact latency.
3. Add benchmark script and baseline metrics for CPU/GPU generation.

Validation:
- benchmark script with repeatable sample prompts
- import and smoke tests for `tts.py`, `mtl_tts.py`, `tts_turbo.py`

Commit:
- `perf(tts): baseline benchmarks and prioritize generation hotpaths`

### Batch 6 - Alexa Java 21 Migration Completion
Goal: complete migration branch without accidental file loss.

Actions:
1. Track upstream CI + review state on `alexa/alexa-skills-kit-sdk-for-java#341`.
2. Complete dependency refresh strategy (not only selected modules).
3. Keep Java 21 compatibility pinned with test-stack opens for legacy PowerMock/CGLIB coverage.

Validation:
- `mvn -B -DskipTests package` (or module-scoped equivalent)
- full `mvn -B test` in Java 21 environment

Commit:
- `build(java21): complete migration and restore required docs/legal files`

### Batch 7 - Cross-Repo Validation Orchestration
Goal: one command to produce pass/fail snapshot and next batch candidates.

Actions:
1. Use `scripts/workspace/dev_library_tick.sh` to report branch/status/test gate readiness.
2. Add a simple "ready-to-commit" score per repo.
3. Run per cycle before starting implementation and before commit.

Validation:
- script output is stable and path-scoped
- no expensive full-tree status command needed

Commit:
- `chore(workspace): add dev library tick health command`

### Batch 8 - Push Cadence
Goal: reliable incremental pushes with minimal operator prompts.

Actions:
1. Run exactly one batch at a time.
2. Validate only the batch's touched surfaces.
3. Commit and push immediately after a green gate.
4. Run `scripts/workspace/run_batch_cycle.sh` to produce a timestamped report and next-batch recommendation.
5. Use `scripts/workspace/run_batch_cycle.sh --attempt-push` after validation when credentials are available.

### Batch 9 - Cross-Repo Writable Remote Pathing
Goal: eliminate 403 push blockers while keeping upstream repos as fetch source of truth.

Actions:
1. Add writable fork remotes for `chatterbox` and `alexa-skills-kit-sdk-for-java`.
2. Configure branch-level `pushRemote` (or repo default) to writable remotes while retaining `origin` for fetch/rebase.
3. Validate `scripts/workspace/push_all.sh` and `scripts/workspace/push_status.sh` against updated remote topology.

Validation:
- `git -C chatterbox remote -v`
- `git -C alexa-skills-kit-sdk-for-java remote -v`
- `scripts/workspace/push_all.sh ..`
- `scripts/workspace/push_status.sh ..`

Commit:
- `chore(workspace): document writable push remotes for cross-repo cadence`

### Batch 10 - Upstream PR Telemetry
Goal: keep cross-repo PR/CI state visible in every cycle with no manual dashboard checks.

Actions:
1. Run `scripts/workspace/pr_status.sh` to report open PR, head SHA, and check health for tracked repos.
2. Include PR status output in cycle logs via `scripts/workspace/run_batch_cycle.sh --pr-status`.
3. Use PR health output to select follow-up batches (review fixes vs feature work).

Validation:
- `scripts/workspace/pr_status.sh ..`
- `scripts/workspace/run_batch_cycle.sh .. --pr-status`

Commit:
- `chore(workspace): add cross-repo pr telemetry command [batch:10]`

Commit message format:
- `<type>(<area>): <batch objective> [batch:<id>]`

Recommended cadence:
1. Run `scripts/workspace/run_batch_cycle.sh .. --pr-status` at the start and end of each work slice.
2. If `suggested_next_batch` is not `None`, execute that batch first; otherwise prioritize review/CI follow-up from Batch 10.
3. Keep each commit small and path-scoped.
