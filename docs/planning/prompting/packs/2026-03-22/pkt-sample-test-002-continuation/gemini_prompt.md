# Gemini Implementation Prompt: pkt-sample-test-002-continuation

Objective: Verify continuation packet support in the builder.
Lane: Lane A
Token Budget: 2048

## Delta Summary (Continuation from pkt-sample-test-001)

In the previous packet (pkt-sample-test-001), we successfully generated the first set of prompt files.

## Authority Order

- docs/planning/OMNIDIRECTIONAL_VECTORED_BRANCHING_ROADMAP_UNIFIED_INDEX_2026.md

## File Scope

- scripts/prompting/build_prompt_packet.py

## Constraints

- Preserve continuation context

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

- continuation_verification.md

Start now.
