# Quest Briefing: AAS-603

## Langfuse LLM Telemetry Integration

**Assignee**: Unassigned
**Status**: Prepared
**Timestamp**: 2026-01-18 02:15 UTC

## Objective
Instrument assistant flows with trace events for prompt/version observability and evaluation.

## Scope
- Capabilities: assistant.telemetry.emit.v1
- Contracts: assistant-trace.v1
- Plugin: `plugins/llm_telemetry`

## MVP Slice
Emit Merlin chat traces (model, tools, latency) to a Langfuse-compatible collector.

## Milestones
- M1: Trace contract and telemetry plugin scaffolding.
- M2: Merlin + ai_assistant instrumentation.
- M3: Dashboard reports for runs and errors.

## Risks / Dependencies
- Telemetry volume and retention policies.
- Sensitive data exposure.

## Notes
- Ensure new contracts are versioned and registered in `contracts/contracts.json`.
