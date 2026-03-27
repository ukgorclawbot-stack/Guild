# Live Batch Loop Protocol (Gemini Session Persistence)

Status: Active draft
Owner: Phase X Prompt Ops

## Purpose

Keep a single Gemini session productive for longer by running queued work in batches, publishing status artifacts, and entering a wait loop when no tasks remain.

## Core idea

1. Gemini processes work from a local queue file.
2. Gemini writes progress to a status file after each batch.
3. When queue is empty, Gemini stays in wait mode and polls for new tasks.

## Standard files

- Queue: `docs/planning/prompting/queue/WORK_ORDER_QUEUE_V1.json`
- Status: `docs/planning/prompting/queue/WORK_ORDER_STATUS_V1.json`
- Session log: `docs/planning/prompting/queue/SESSION_LOG.md`

## Batch rules

1. Process `max_batches_per_cycle` from queue.
2. For each batch, run plan -> implement -> verify -> report.
3. Mark each item state as `done`, `blocked`, or `deferred`.
4. Stop immediately on fail-closed gate violations.

## Wait mode rules

When queue has no `pending` items:

1. Write status heartbeat to `WORK_ORDER_STATUS_V1.json`.
2. Append short heartbeat line to `SESSION_LOG.md`.
3. Enter wait loop for `poll_interval_sec`.
4. Re-read queue and resume automatically when new `pending` items appear.

## Safety and governance

1. Respect packet `file_scope` and authority order.
2. Never run uncontrolled open-ended edits.
3. Fail closed on schema, validation, or scope errors.
4. Keep outputs concise and deterministic.
