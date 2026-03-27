# Gemini Implementation Prompt: pkt-phasex-sample-0001

Objective: Implement a small queue helper improvement
Lane: A
Token Budget: 1800

## Authority Order

- docs/planning/PLANNING_AND_PROMPTING_PROTOCOL.md
- docs/planning/prompting/INDEX.md

## File Scope

- scripts/prompting/**
- docs/planning/prompting/**

## Constraints

- fail closed
- bounded scope
- no secret leakage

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

## Output Contract

- checkpoint_id
- changed_files
- gate_status
- risk_level
- decision
- next_batch_plan

Start now.
