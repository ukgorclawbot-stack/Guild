# OpenCode Autopilot (Repo-Local Runner)

This folder contains a small, repo-local "autopilot" runner that can execute
multi-hour refactor sessions in safe, test-gated batches.

## What It Does

- Re-reads a durable objective every loop: `.opencode/OBJECTIVE.md`
- Captures repo state (`git status/diff/log`)
- Asks an LLM for a small unified diff patch + commit message
- Applies the patch (`git apply`)
- Runs acceptance gates
- Commits + pushes to the current branch
- Writes a checkpoint report under `.opencode/`

## Setup

Set environment variables:

- `OPENAI_API_KEY` (required)
- `OPENCODE_AUTOPILOT_REVIEW` (optional, default: `1`) enables an extra drift review pass
- `OPENCODE_AUTOPILOT_MODEL` (optional, default: `gpt-5.3-codex`)
- `OPENAI_BASE_URL` (optional)

Optional overrides:

- `OPENCODE_AUTOPILOT_BASE_URL` (overrides `OPENAI_BASE_URL`)
- `OPENCODE_AUTOPILOT_API_KEY` (overrides `OPENAI_API_KEY`)
- `OPENCODE_AUTOPILOT_LLM_TOKEN` (alias of `OPENCODE_AUTOPILOT_API_KEY`)

Local Agent Host integration:

- If `OPENCODE_AUTOPILOT_BASE_URL`/`OPENAI_BASE_URL` points to `http://127.0.0.1:8031` (or `AAS_LOCAL_AGENT_PORT`),
  the runner will automatically prefer `AAS_LOCAL_AGENT_TOKEN` as the bearer token.

## Execution Backend (Local Agent Host)

By default, the runner executes git/tests locally.

To execute git/tests through Local Agent Host instead (useful for remote control), set:

- `OPENCODE_AUTOPILOT_EXEC_MODE=local_agent`
- `OPENCODE_AUTOPILOT_EXEC_BASE_URL=http://127.0.0.1:8031` (or your tunnel URL)
- `OPENCODE_AUTOPILOT_EXEC_TOKEN=$env:AAS_LOCAL_AGENT_TOKEN` (or set `AAS_LOCAL_AGENT_TOKEN`)

Important:
- Local Agent Host runs shell commands in its own working directory. Start it from
  the repo root (or set its allowed roots to include the repo) so `git` commands
  and `.opencode/*` file access work.

Notes:
- If `OPENAI_API_KEY` is not present in the process environment, the runner will
  attempt to load it from a repo-local `.env` or `.env.local`.
- Create `.opencode/STOP` to request a clean stop between iterations.

## Run

```powershell
python tools/opencode_autopilot/autopilot.py --state .opencode/autopilot_state.template.json --time-budget-min 60
```

## Idle-Based Scheduling (Local Machine)

For unattended, idle-triggered runs on Windows:

```powershell
".venv/Scripts/python" scripts/idle_autopilot.py --state .opencode/states/refactor_web_server.state.json --time-budget-min 120 --idle-seconds 600
```

This will:
- Wait until no user input has occurred for `--idle-seconds`
- Optionally check CPU/RAM usage (if `psutil` is installed)
- Start autopilot, and request a clean stop if you become active again

## Guild-Driven Idle Scheduling (Claim Tasks)

If you want autopilot to claim work from the consolidated Guild task board
(`guild/ACTIVE_TASKS.md`) and only run when the machine is idle (Windows), use:

```powershell
".venv/Scripts/python" scripts/guild_idle_scheduler.py --idle-seconds 600 --time-budget-min 60 --iterations 2
```

Notes:
- By default, it claims Medium/Low queued tasks with dependencies satisfied.
- It runs autopilot in a dedicated git worktree per slot (default: `worktrees/autopilot-slot-<slot>`),
  so the task-board edit in your main worktree does not cause autopilot to pause.
- The scheduler writes generated per-task objective/state under `.opencode/runs/` (gitignored).

Completion signaling:
- When autopilot believes the task is complete, it should create a file at:
  `artifacts/guild/<TASK_ID>/DONE.md` (gitignored).
- On a successful run, the scheduler will mark the task `Done` in `guild/ACTIVE_TASKS.md` if that marker exists.

Useful flags:
- `--slot 2` to run a second parallel scheduler slot
- `--slot-status` to show what the slot is currently working on
- `--reset-slot` to clear a stuck slot state (does not edit the board)
- `--dry-run` to show what would be claimed/resumed
- `--claim-only` to claim + prepare worktree/branch/state without running autopilot
- `--force` to bypass idle/CPU/memory gating (for testing)

For the current web refactor loop:

```powershell
python tools/opencode_autopilot/autopilot.py --state .opencode/states/refactor_web_server.state.json --time-budget-min 120
```

## Run Via `tools/opencode_adapter` (Contract-Driven)

If you already use the OpenCode adapter contract pipeline, you can invoke autopilot
as an explicit agent chain step.

Example (PowerShell):

```powershell
".venv/Scripts/python" tools/opencode_adapter/opencode_adapter.py --generate-template CommandBatch artifacts/autopilot_contract.json
# Edit artifacts/autopilot_contract.json and add:
#   "autopilot": {
#     "state": ".opencode/states/refactor_web_server.state.json",
#     "time_budget_min": 120,
#     "iterations": 999,
#     "OPENCODE_AUTOPILOT_REVIEW": 1
#   }
".venv/Scripts/python" tools/opencode_adapter/opencode_adapter.py artifacts/autopilot_contract.json --agent-chain autopilot
```

Notes:
- The adapter loads optional plugins; use the repo `.venv` for best results.

## OpenCode Fork Integration

If you're using an AAS fork of the upstream OpenCode CLI, you can expose autopilot
as a first-class command:

```bash
opencode autopilot --state .opencode/states/refactor_web_server.state.json --time-budget-min 120
```

This is implemented as a thin wrapper that runs the repo-local Python runner.

Notes:
- Create a working branch first; do not run on `master`.
- The runner writes `autopilot_state.json` and `PAUSED.md` (ignored by git).
