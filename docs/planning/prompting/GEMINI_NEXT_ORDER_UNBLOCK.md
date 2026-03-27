# Gemini Next Order - Unblock and Continue

You are in live-batch mode. Unblock blocked work and continue queue processing.

## Read first

1. `docs/planning/prompting/PHASE_X_GEMINI_SINGLE_ENTRYPOINT.md`
2. `docs/planning/prompting/LIVE_BATCH_LOOP_PROTOCOL.md`
3. `docs/planning/prompting/queue/WORK_ORDER_QUEUE_V1.json`
4. `docs/planning/prompting/queue/WORK_ORDER_STATUS_V1.json`
5. `docs/planning/prompting/queue/SESSION_LOG.md`

## Immediate objectives

1. Unblock `wpk-phasex-003` by implementing `scripts/prompting/verify_prompt_ops.py`.
2. Unblock validation flow causing `validate_index_paths` failures by correcting paths/scopes used in queue validations.
3. Re-run one queue cycle and update queue/status/log artifacts.

## Required behavior

1. Keep changes scoped to `scripts/prompting/**` and `docs/planning/prompting/**` unless strictly required.
2. Mark previously blocked items as `pending` before retry if fix is implemented.
3. Process at most `max_batches_per_cycle` items.
4. If still blocked, mark item `blocked` with explicit root cause in status notes.
5. Do not terminate session; return to idle waiting when queue is empty.

## Checkpoint output

Return exactly:

1. `checkpoint_id`
2. `changed_files`
3. `gate_status`
4. `risk_level`
5. `decision`
6. `next_batch_plan`
