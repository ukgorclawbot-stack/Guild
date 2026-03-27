# Gemini Next Order - Live Batch Mode

Use this file as the immediate next instruction for a waiting Gemini session.

## Order

You are now in live-batch execution mode. Do not end the session when queue is empty.

Read and obey:

1. `docs/planning/prompting/PHASE_X_GEMINI_SINGLE_ENTRYPOINT.md`
2. `docs/planning/prompting/LIVE_BATCH_LOOP_PROTOCOL.md`
3. `docs/planning/prompting/queue/WORK_ORDER_QUEUE_V1.json`
4. `docs/planning/prompting/queue/WORK_ORDER_STATUS_V1.json`

Execution requirements:

1. Start with `tpl-omni-0BC9E6`.
2. Process at most `max_batches_per_cycle` items per cycle.
3. After completing the work, DO NOT edit JSON files manually. Instead, run these helper scripts:
   - `python scripts/prompting/queue_item_helper.py set-state --work-id tpl-omni-0BC9E6 --state done`
   - `python scripts/prompting/heartbeat_queue.py --once --note "Completed tpl-omni-0BC9E6"`
4. DO NOT write your own PowerShell scripts to update the status JSON. The external watchdog automatically manages `idle_waiting` and polling.
5. Only terminate on explicit shutdown work item.

Fail-closed behavior:

- If scope/contract/quality/drift/token gates fail, mark work item `blocked` (using the queue_item_helper.py script), set `decision: safety_stop` in your response, and include root cause + minimal fix plan.

TOOL ERROR PREVENTION:

1. DO NOT use the `enter_plan_mode` tool. These are strictly scoped micro-batch tasks; autonomous plan mode is disabled.
2. For the `replace` tool, `old_string` must be the EXACT literal text including whitespace. Always read the file first to grab the exact string.
3. If `run_shell_command` is "denied by policy", DO NOT use it; rely on external validation or assume success if code logic is sound.
4. DO NOT hallucinate tools. You are restricted strictly to explicitly declared tools. `get_internal_docs` is AVAILABLE. Do NOT attempt to call `cli_help`, `list_files`, or any other unknown tool. Use `list_directory` to see folder contents.

Required checkpoint output (PRINT this in your final message, DO NOT try to write it to the status JSON):

1. `checkpoint_id`
2. `changed_files`
3. `gate_status`
4. `risk_level`
5. `decision`
6. `next_batch_plan`
