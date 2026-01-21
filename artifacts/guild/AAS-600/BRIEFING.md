# Quest Briefing: AAS-600

## Temporal Workflow Orchestrator Integration

**Assignee**: Unassigned
**Status**: Prepared
**Timestamp**: 2026-01-18 02:15 UTC

## Objective
Introduce a durable workflow engine to orchestrate multi-step missions across Merlin, Maelstrom, and MyFortress using versioned workflow contracts.

## Scope
- Capabilities: workflow.execute.v1, workflow.status.v1, workflow.signal.v1
- Contracts: workflow-request.v1, workflow-status.v1, workflow-signal.v1
- Plugin: `plugins/workflow_orchestrator`

## MVP Slice
Run Remote Access Planner as a workflow (audit -> plan -> task creation) with retry and status tracking.

## Milestones
- M1: Define workflow contracts and plugin skeleton.
- M2: Implement Temporal worker + core workflow execution bridge.
- M3: Expose workflow status in dashboard and hub API.

## Risks / Dependencies
- Infra complexity and worker versioning.
- Schema drift between workflow inputs/outputs.

## Notes
- Ensure new contracts are versioned and registered in `contracts/contracts.json`.
