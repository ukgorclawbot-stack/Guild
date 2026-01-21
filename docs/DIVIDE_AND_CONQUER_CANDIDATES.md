# Divide-and-Conquer Candidates

This note captures additional areas that look similar to the `game_automation` split: multi-responsibility modules that would benefit from capability slicing.

## Plugin candidates
- `plugins/ai_assistant/`
  - Split: model adapters vs tool orchestration vs prompt/policy packs.
- `plugins/dev_studio/`
  - Split: audits vs code generation vs UI/editor wiring.
- `plugins/home_assistant/`
  - Split: API transport vs automation recipes vs device models.

## Core candidates
- `core/task_manager.py`
  - Split: task persistence vs scheduling/queue vs artifact/report emission.
- `core/workspace_manager.py`
  - Split: workspace hygiene vs build/export workflows vs diagnostics.
- `core/health_manager.py`
  - Split: probe collection vs aggregation vs report serialization.

## Tooling candidates
- `tools/opencode_adapter/`
  - Split: agent discovery vs contract validation vs routing.
- `scripts/aas_orchestrator.py`
  - Split: preflight checks vs runtime routing vs hub launch.
