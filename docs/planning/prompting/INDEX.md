# Prompting System Index (Phase X)

Use this directory to quickly locate standardized prompting assets.

## Start here

1. `docs/planning/PLANNING_AND_PROMPTING_PROTOCOL.md`
2. `docs/planning/prompting/OPERATOR_QUICKSTART.md`
3. `docs/planning/prompting/PROMPT_PACKET_SCHEMA_V1.json`
4. `docs/planning/prompting/PHASE_X_GEMINI_SINGLE_ENTRYPOINT.md`
5. `docs/planning/prompting/GEMINI_NEXT_ORDER_LIVE_BATCH.md`
6. `docs/planning/prompting/GEMINI_NEXT_ORDER_UNBLOCK.md`
7. `docs/planning/prompting/GEMINI_ORDER_START_WATCHDOG.md`
8. `docs/planning/prompting/GEMINI_ORDER_RUNTIME_ONLY_WATCHDOG.md`
9. `docs/planning/prompting/GEMINI_ORDER_INSTRUCTIONS_ONLY.md`
10. `docs/planning/prompting/GEMINI_ORDER_CONTINUOUS_BUILD.md`
11. `docs/planning/prompting/GEMINI_ORDER_RESEARCH_FEED_LOOP.md`
12. `docs/planning/prompting/GEMINI_ORDER_ON_DEMAND_CONTINUOUS_EXECUTION.md`
13. `docs/planning/prompting/GEMINI_ORDER_NO_TIME_GATING.md`

## Templates

- `docs/planning/prompting/TEMPLATE_IMPLEMENTATION_PROMPT.md`
- `docs/planning/prompting/TEMPLATE_ORCHESTRATOR_PROMPT.md`
- `docs/planning/prompting/TEMPLATE_VERIFIER_PROMPT.md`

## Research bridge

- `docs/planning/prompting/research/RESEARCH_TO_QUEUE_PROTOCOL.md`
- `docs/planning/prompting/research/APPROVED_RESEARCH_ITEMS.jsonl`
- `docs/planning/prompting/research/AUTOPILOT_POPULATION_PROTOCOL.md`

## Live batch loop

- `docs/planning/prompting/LIVE_BATCH_LOOP_PROTOCOL.md`
- `docs/planning/prompting/queue/WORK_ORDER_QUEUE_V1.json`
- `docs/planning/prompting/queue/WORK_ORDER_STATUS_V1.json`
- `docs/planning/prompting/queue/SESSION_LOG.md`
- `docs/planning/prompting/queue/WORK_ITEM_TEMPLATE_V1.json`

## Tools

- `scripts/prompting/build_prompt_packet.py`: Prompt packet builder.
- `scripts/prompting/run_packet.ps1`: Operator helper script for building and running.
- `scripts/prompting/refill_queue.py`: Auto-refill pending queue from backlog pool.
- `scripts/prompting/queue_item_helper.py`: Safe queue item add/update/list helper.
- `scripts/prompting/validate_live_queue.py`: Queue/status schema validator.
- `scripts/prompting/watchdog_loop.py`: Constant-progress watchdog loop.
- `scripts/prompting/start_watchdog.ps1`: Start watchdog in background.
- `scripts/prompting/status_watchdog.ps1`: Check watchdog status.
- `scripts/prompting/stop_watchdog.ps1`: Stop background watchdog.
- `scripts/prompting/build_research_candidates.py`: Build candidate work items from research outputs.
- `scripts/prompting/ingest_approved_research.py`: Ingest approved research items into queue.
- `scripts/prompting/autopopulate_queue.py`: Auto-populate queue from Guild + research + Omni map.
- `scripts/prompting/sync_back_to_guild.py`: Publish queue completion deltas to Guild intake artifacts.

## Run artifact convention

Store generated packet outputs under:

- `docs/planning/prompting/packs/YYYY-MM-DD/`

Expected files per run:

1. `context_pack.json`
2. `gemini_prompt.md`
3. `operator_card.md`
4. `verification_report.md`
