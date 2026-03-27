# AAS Non-Destructive Cleaning & Recovery Plan

## 1. Submodule Stabilization
**Target**: `Library` submodule
**Current Status**: On branch `chore/ci-triage-close-schedule` with uncommitted changes and untracked files.
**Action**:
- Review uncommitted changes in `Library`.
- If changes are auto-generated reports (e.g., `COMPONENT_LIFECYCLE_WEEKLY_REPORT.md`), commit them to the chore branch or stash them.
- If the chore is complete, merge to `main` (or create a PR) and switch back to `main`.
- **Goal**: Ensure all submodules are on a clean `main` branch or a tracked feature branch.

## 2. Plugin Audit & Organization
**Target**: `plugins/` directory
**Findings**:
- Mixed state: Some plugins are fully implemented (`home_assistant`, `n8n`), while others are bare templates (`rustdesk`, `sunshine`, `plane`).
**Action**:
- Run an audit script to classify plugins as "Implemented", "Template/Scaffold", or "Broken".
- Create a `PLUGINS_STATUS.md` to track the state of each plugin.
- **Do not delete** template plugins; instead, mark them as "Pending Implementation" in the status doc.

## 3. Critical TODOs & Security
**Target**: `docs/DEPLOYMENT_READY.md` and code comments
**Findings**:
- Critical security TODOs found (Airflow password, credential rotation, HTTPS).
- Numerous code-level TODOs.
**Action**:
- Extract critical security TODOs into a `SECURITY_TASKS.md` or add to the top of `ACTIVE_TASKS.md` with high priority.
- Use existing scripts (e.g., `scripts/auto_batch.py`) to generate a fresh report of code-level TODOs.

## 4. Task List Consolidation
**Target**: `ACTIVE_TASKS.md`, `docs/TODO.md`, `docs/maelstrom/TODO.md`
**Findings**:
- Multiple sources of truth for tasks.
**Action**:
- Designate `guild/ACTIVE_TASKS.md` as the single source of truth for high-level tasks.
- Link other TODO lists to this master list or migrate items.

## 5. Loose Ends Recovery
**Target**: Interrupted work
**Findings**:
- `Library` submodule work seems interrupted.
- Game Learning Integration (`docs/GAME_LEARNING_INTEGRATION.md`) has a clear roadmap but implementation status is unclear.
**Action**:
- Pick up the `Library` chore task.
- Verify the status of Game Learning phases against the codebase.

## Execution Steps
1.  **Analyze Library Changes**: `cd Library && git status && git diff`
2.  **Audit Plugins**: Create a simple script to check for "TEMPLATE_TODO" in plugin files.
3.  **Consolidate Tasks**: Create `SECURITY_TASKS.md` and update `ACTIVE_TASKS.md`.
