# Research Note: tpl-omni-FB3F52
## Objective: Credentialing pipeline for internal capability mastery

### Concept
To manage the complexity of AAS, we need a way to track which human (or AI) has "mastered" a specific capability. This "Credentialing Pipeline" uses task success rates and peer/agent reviews to issue cryptographic credentials (stored in `merlin_users.json` or similar) that unlock high-privilege tasks.

### Implementation Ideas
1. **Automated Skill Assessment**: After N successful tasks in Lane A, the agent is granted "Contract Designer Level 1" status.
2. **Credential Issuance**: Using Merlin's provenance layer to sign a "Mastery Token".
3. **Privilege Gating**: High-risk tasks (e.g., core kernel edits) require a specific Mastery level.

### Next Steps
- Define skill schemas in `contracts/schema/skills/`.
- Update `run_queue_cycle.py` to check for required credentials.
