# Gemini Implementation Prompt: pkt-sample-test-001

Objective: Verify the prompt pack builder works as intended with a full schema-valid payload.
Lane: Lane A
Token Budget: 4096

## Authority Order

- docs/planning/OMNIDIRECTIONAL_VECTORED_BRANCHING_ROADMAP_UNIFIED_INDEX_2026.md
- docs/planning/PLANNING_AND_PROMPTING_PROTOCOL.md

## File Scope

- scripts/prompting/build_prompt_packet.py

## Constraints

- Fail closed on schema errors
- No secrets leaked

## Execution Loop (Mandatory)

1. Plan (small batch)
2. Pre-mortem
3. Implement
4. Verify gates
5. Self-critique
6. Independent audit
7. Continue or `safety_stop`

## Validation Commands

- `python scripts/prompting/build_prompt_packet.py --help`

## Output Contract

- context_pack.json
- gemini_prompt.md
- operator_card.md
- verification_report.md

Start now.
