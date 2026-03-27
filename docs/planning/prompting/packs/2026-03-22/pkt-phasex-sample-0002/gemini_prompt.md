# Gemini Implementation Prompt: pkt-phasex-sample-0002

Objective: Continue queue helper implementation with delta-only context
Lane: C
Token Budget: 1200

## Delta Summary (Continuation from pkt-phasex-sample-0001)

Prior cycle added queue helper and schema validation; continue with watchdog hardening.

## Authority Order

- docs/planning/PLANNING_AND_PROMPTING_PROTOCOL.md
- docs/planning/prompting/LIVE_BATCH_LOOP_PROTOCOL.md

## File Scope

- scripts/prompting/**
- docs/planning/prompting/**

## Constraints

- fail closed
- delta-only continuation
- no out-of-scope edits

## Execution Loop (Mandatory)

1. Plan (small batch)
2. Pre-mortem
3. Implement
4. Verify gates
5. Self-critique
6. Independent audit
7. Continue or `safety_stop`

## Validation Commands

- `python scripts/prompting/validate_live_queue.py`
- `python scripts/prompting/verify_prompt_ops.py`

## Output Contract

- checkpoint_id
- changed_files
- gate_status
- risk_level
- decision
- next_batch_plan

Start now.
