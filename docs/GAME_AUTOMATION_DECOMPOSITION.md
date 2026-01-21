# Game Automation Capability Decomposition

This note captures a planned refactor of `plugins/game_automation` into smaller, reusable capabilities. The goal is to make game automation features composable so other workflows can reuse the pieces without pulling in the full trainer stack.

## Proposed capability slices
- **Input Control**: low-level key/mouse/interaction primitives with rate limiting
- **Perception**: screenshot capture + element detection + state parsing
- **State Models**: canonical game/minigame state objects and normalization
- **Action Planning**: decision logic, timing windows, and scoring heuristics
- **Trainers**: minigame-specific trainers (dance, fishing, gardening, etc.)
- **Adapters**: Maelstrom/Wizard IPC transport + platform-specific hooks

## Current layout (baseline)
- `plugin.py`: IPC handlers + trainer orchestration
- `wizard_adapter.py`: Maelstrom IPC bridge and commands
- `locomotion.py`: movement + key handling helpers
- `minigames/`: trainer implementations and base classes

## Proposed module map
- `game_automation/adapters/`
  - `wizard.py`: Maelstrom IPC bridge and game command transport
- `game_automation/control/`
  - `locomotion.py`: movement + routes
  - `input.py`: key/mouse primitives + rate limiting
- `game_automation/state/`
  - `models.py`: canonical state objects
  - `parsers.py`: normalization helpers (dance state parsing, etc.)
- `game_automation/trainers/`
  - `base.py`: trainer lifecycle + scoring
  - `dance.py`, `fishing.py`, `gardening.py`
- `game_automation/orchestration/`
  - `ipc.py`: command registration
  - `registry.py`: trainer discovery + lifecycle

## Phased execution plan
1) **Carve interfaces**: define trainer + adapter interfaces and move parsing helpers into `state/`.
2) **Move adapters/control**: extract `wizard_adapter.py` and `locomotion.py` into `adapters/` and `control/`.
3) **Split trainers**: move `minigames/` into `trainers/`, keep a thin compatibility layer in `minigames/`.
4) **Orchestration layer**: move IPC handlers + registry into `orchestration/`, keep `plugin.py` as facade.
5) **Capability export**: update `aas-plugin.json` once modules stabilize (optional).

## Compatibility strategy
- Keep existing IPC command names (`game.*`) stable.
- Keep `plugins/game_automation/plugin.py` as a thin wrapper that forwards to new modules.
- Provide import shims in `minigames/` that re-export from `trainers/`.

## Follow-on candidates (after this refactor)
- `plugins/ai_assistant/`: split model adapters vs orchestration/tools
- `plugins/home_assistant/`: split API adapter vs automation recipes
- `plugins/dev_studio/`: split audits vs codegen vs UI
- `core/task_manager`: split storage vs scheduling vs execution

## Why it helps
- Improves reuse of perception and input layers across non-game workflows
- Lets trainers be swapped without reworking adapters or state models
- Makes integration testing granular and faster

## Follow-up
- Audit `plugins/game_automation` for natural module boundaries
- Identify shared utilities that should live in `core/` or `sdk/`
- Log candidates for other large plugins that could be decomposed similarly
